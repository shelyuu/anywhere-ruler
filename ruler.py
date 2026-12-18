"""Anywhere Ruler: an on-screen ruler sized from the monitor's real physical size (EDID). Windows, stdlib only.

    python ruler.py              run the ruler (drag it to another monitor and it re-calibrates)
    python ruler.py --mm 527x296 override physical screen size in mm (if your EDID lies)
    python ruler.py --info       print detected specs of the primary monitor
    python ruler.py --test       self-check
"""
import ctypes
import ctypes.wintypes as wt
import itertools
import sys
import tkinter as tk
import winreg
from tkinter import ttk

user32 = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor: pixels must be physical pixels
except OSError:
    pass  # already set

user32.MonitorFromWindow.restype = user32.MonitorFromPoint.restype = wt.HANDLE
user32.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
user32.MonitorFromPoint.argtypes = [wt.POINT, wt.DWORD]
user32.GetAncestor.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.GetMonitorInfoW.argtypes = [wt.HANDLE, ctypes.c_void_p]
ctypes.windll.shcore.GetDpiForMonitor.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.POINTER(wt.UINT), ctypes.POINTER(wt.UINT)]


class MONITORINFOEX(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT),
                ("dwFlags", wt.DWORD), ("szDevice", wt.WCHAR * 32)]


class DISPLAY_DEVICE(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("DeviceName", wt.WCHAR * 32), ("DeviceString", wt.WCHAR * 128),
                ("StateFlags", wt.DWORD), ("DeviceID", wt.WCHAR * 128), ("DeviceKey", wt.WCHAR * 128)]


def parse_edid(e):
    """EDID bytes -> (width_mm, height_mm, name) or None."""
    if len(e) < 128 or e[:8] != b"\0\xff\xff\xff\xff\xff\xff\0":
        return None
    w = h = 0
    if e[54] | e[55]:  # first detailed timing descriptor: mm precision
        w, h = e[66] | (e[68] >> 4) << 8, e[67] | (e[68] & 15) << 8
    if not (w and h):
        w, h = e[21] * 10, e[22] * 10  # cm fallback; 0 on projectors
    name = next((e[o + 5:o + 18].split(b"\n")[0].decode("ascii", "replace").strip()
                 for o in (54, 72, 90, 108) if e[o:o + 4] == b"\0\0\0\xfc"), "")
    return (w, h, name) if w and h else None


def read_edid(device):
    """EDID bytes for a display device name like \\\\.\\DISPLAY1, from the registry."""
    dd = DISPLAY_DEVICE()
    dd.cb = ctypes.sizeof(dd)
    if not user32.EnumDisplayDevicesW(device, 0, ctypes.byref(dd), 0):
        return None
    p = dd.DeviceID.split("\\")  # MONITOR\<hwid>\{class-guid}\<instance>
    if len(p) < 4:
        return None
    driver = (p[2] + "\\" + p[3]).lower()
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\DISPLAY" + "\\" + p[1]) as k:
            for i in itertools.count():
                try:
                    with winreg.OpenKey(k, winreg.EnumKey(k, i)) as ik:
                        if winreg.QueryValueEx(ik, "Driver")[0].lower() == driver:
                            with winreg.OpenKey(ik, "Device Parameters") as pk:
                                return bytes(winreg.QueryValueEx(pk, "EDID")[0])
                except FileNotFoundError:
                    continue  # instance without Driver/EDID
    except OSError:
        return None  # end of instances (or no key)


_edid_cache = {}


def specs_for(hmon, override=None):
    mi = MONITORINFOEX()
    mi.cbSize = ctypes.sizeof(mi)
    user32.GetMonitorInfoW(hmon, ctypes.byref(mi))
    r = mi.rcMonitor
    wpx, hpx = r.right - r.left, r.bottom - r.top
    if mi.szDevice not in _edid_cache:
        e = read_edid(mi.szDevice)
        _edid_cache[mi.szDevice] = parse_edid(e) if e else None
    edid = _edid_cache[mi.szDevice]
    if override:
        wmm, hmm, name, src = *override, edid[2] if edid else "", "--mm override"
    elif edid:
        wmm, hmm, name = edid
        src = "EDID"
    else:  # no EDID (VM, some docks): assume Windows' DPI is physical. Wrong for scaled/virtual displays.
        dx, dy = wt.UINT(), wt.UINT()
        ctypes.windll.shcore.GetDpiForMonitor(hmon, 0, ctypes.byref(dx), ctypes.byref(dy))
        wmm, hmm, name, src = wpx * 25.4 / dx.value, hpx * 25.4 / dy.value, "", "ESTIMATED from Windows DPI"
    return dict(device=mi.szDevice, x=r.left, y=r.top, wpx=wpx, hpx=hpx, wmm=wmm, hmm=hmm,
                name=name or "Unknown monitor", src=src)


# unit -> (pixels per labelled step given px/mm, ticks per step, label multiplier)
UNITS = {"cm": (lambda p: 10 * p, 10, 1), "mm": (lambda p: 10 * p, 10, 10),
         "inch": (lambda p: 25.4 * p, 16, 1), "px": (lambda p: 100, 10, 100)}
# mode -> (top/left unit, bottom/right unit or None)
MODES = {"cm + inch": ("cm", "inch"), "cm": ("cm", None), "mm": ("mm", None),
         "inch": ("inch", None), "px": ("px", None)}


def info_text(s, mode="cm + inch"):
    diag = (s["wmm"] ** 2 + s["hmm"] ** 2) ** .5 / 25.4
    near, far = MODES[mode]
    return (f'{s["name"]}  ({s["device"]})\n{s["wpx"]}x{s["hpx"]} px  |  {s["wmm"]:.0f}x{s["hmm"]:.0f} mm  |  '
            f'{diag:.1f}"  |  {s["wpx"] / s["wmm"] * 25.4:.0f} PPI\nsize source: {s["src"]}\n'
            + (f'top/left = {near}, bottom/right = {far}' if far else f'unit = {near}'))


def tick_frac(i, divs):
    """Tick length (0..1) for the i-th subdivision of a unit split into `divs`."""
    if i % divs == 0:
        return 1
    if divs == 16:  # inch: halves, quarters, eighths, sixteenths
        return .75 if i % 8 == 0 else .55 if i % 4 == 0 else .4 if i % 2 == 0 else .28
    return .65 if i % 5 == 0 else .4  # cm: mm ticks, longer at 5


def axis(c, W, H, horizontal, far, ppu, divs, mult=1):
    """Draw ticks along one edge. ppu = pixels per labelled step, divs = ticks per step."""
    for i in range(int((W if horizontal else H) * divs / ppu) + 1):
        p, L = i * ppu / divs, 26 * tick_frac(i, divs)
        e = (H if horizontal else W) if far else 0  # edge coordinate
        e2 = e - L if far else e + L
        if horizontal:
            c.create_line(p, e, p, e2, fill="#222", tags="r")
        else:
            c.create_line(e, p, e2, p, fill="#222", tags="r")
        if i and i % divs == 0:
            t, off = str(i // divs * mult), (-32 if far else 32)
            if horizontal:
                c.create_text(p, e + off, text=t, anchor="s" if far else "n", font=("Segoe UI", 9), fill="#222", tags="r")
            else:
                c.create_text(e + off, p, text=t, anchor="e" if far else "w", font=("Segoe UI", 9), fill="#222", tags="r")


class Ruler:
    def __init__(self, override):
        self.override, self.key = override, None
        self.root = tk.Tk()
        self.root.title("Anywhere Ruler")
        self.root.attributes("-topmost", True)
        self.c = tk.Canvas(self.root, bg="#f5e9b8", highlightthickness=0)
        self.c.pack(fill="both", expand=True)
        self.mode = tk.StringVar(value="cm + inch")
        cb = ttk.Combobox(self.c, textvariable=self.mode, values=list(MODES), state="readonly", width=12)
        cb.bind("<<ComboboxSelected>>", lambda e: (self.c.focus_set(), self.redraw()))
        self.cb = self.c.create_window(0, 0, window=cb)
        s = specs_for(user32.MonitorFromPoint(wt.POINT(0, 0), 1), override)  # primary
        self.root.geometry(f'{s["wpx"]}x260+{s["x"]}+{s["y"] + 80}')
        self.root.bind("<Configure>", lambda e: self.root.after_idle(self.redraw))

    def redraw(self):
        c, W, H = self.c, self.c.winfo_width(), self.c.winfo_height()
        top = user32.GetAncestor(self.root.winfo_id(), 2)  # GA_ROOT
        s = specs_for(user32.MonitorFromWindow(top, 2), self.override)  # nearest monitor
        mode = self.mode.get()
        key = (W, H, s["device"], s["wmm"], s["hmm"], mode)
        if key == self.key:
            return
        self.key = key
        c.delete("r")
        pxx, pxy = s["wpx"] / s["wmm"], s["hpx"] / s["hmm"]  # px per mm
        for far, unit in enumerate(MODES[mode]):
            if unit:
                ppu, divs, mult = UNITS[unit]
                axis(c, W, H, True, bool(far), ppu(pxx), divs, mult)
                axis(c, W, H, False, bool(far), ppu(pxy), divs, mult)
        c.coords(self.cb, W / 2, H / 2 - 50)
        c.create_text(W / 2, H / 2 + 15, text=info_text(s, mode), font=("Segoe UI", 11), fill="#222", justify="center", tags="r")


def main():
    a = sys.argv[1:]
    if "--test" in a:
        return selftest()
    ov = None
    if "--mm" in a:
        ov = tuple(float(v) for v in a[a.index("--mm") + 1].lower().split("x"))
    if "--info" in a:
        return print(info_text(specs_for(user32.MonitorFromPoint(wt.POINT(0, 0), 1), ov)))
    Ruler(ov).root.mainloop()


def selftest():
    e = bytearray(128)
    e[:8] = b"\0\xff\xff\xff\xff\xff\xff\0"
    e[21], e[22] = 53, 30  # cm fallback
    assert parse_edid(bytes(e)) == (530, 300, ""), parse_edid(bytes(e))
    e[54] = 1  # DTD present: 527 x 296 mm
    e[66], e[67], e[68] = 527 & 255, 296 & 255, (527 >> 8) << 4 | 296 >> 8
    e[72:77] = b"\0\0\0\xfc\0"
    e[77:90] = b"TESTMON\n      "
    assert parse_edid(bytes(e)) == (527, 296, "TESTMON"), parse_edid(bytes(e))
    assert parse_edid(b"junk") is None
    assert [tick_frac(i, 16) for i in (16, 8, 4, 2, 1)] == [1, .75, .55, .4, .28]
    print("ok")


if __name__ == "__main__":
    main()
