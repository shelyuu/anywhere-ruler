# Anywhere Ruler

## Introduction

I got tired of digging out a physical ruler, or guessing sizes by eye, every time I needed to measure something, so I made a ruler that lives on the screen itself, knows how big the screen is, and helps me do the measuring in centimetres, millimetres or inches, wherever I already am :) 

**Try it now: https://shelyuu.com/anywhere-ruler/**

![Anywhere Ruler showing cm and inch rulers with the unit and color picker](docs/screenshot.png)

There are two versions:

| Version | File | Knows your screen size by | Platform |
|---|---|---|---|
| Web | `index.html` | you calibrating it once (credit card or diagonal) | any modern browser |
| Desktop | `ruler.py` | reading it automatically from the monitor (EDID) | Windows |

## Web version (`index.html`)

### Run it

Open **https://shelyuu.com/anywhere-ruler/**, or open `index.html` from this repo in a browser. It's one file, with no install and no build step.

To put it online, upload the file to any static host (GitHub Pages, Cloudflare Pages, Netlify).

### 1. Calibrate (once per screen)

Browsers can't read your monitor's physical size, so tell it once. Click **Calibrate** and pick one:

- **Credit card (most accurate):** hold any bank or ID card flat against the screen and drag the slider until the on-screen box is exactly the card's size.
- **Screen diagonal:** type your screen size in inches (for example `15.6`) and click **Use diagonal**.

Until you calibrate, a red "Not calibrated" pill is shown and it assumes 96 px per inch, which is usually wrong.

Your calibration is saved in the browser, and survives browser zoom. **Reset** in the dialog clears it.

### 2. Pick units

Use the **Units** buttons in the card:

| Option | Shows |
|---|---|
| cm + inch | cm on the top and left edges, inch on the bottom and right edges |
| cm | centimetres, with mm ticks |
| mm | millimetres, labelled every 10 |
| inch | inches, with 1/16 ticks |
| px | CSS pixels, labelled every 100 |

### 3. Pick a color

Choose a swatch under **Color**: Sand, Ocean, Mint, Rose or Midnight (dark). Your choice is saved.

### Web version limits

- The calibration is stored per screen resolution, so two monitors with the same resolution share one.
- The page can't tell which monitor it is on. If you move it to a monitor with a different resolution, calibrate again there.
- `px` means CSS pixels, not device pixels.

## Desktop version (`ruler.py`)

Windows only. Needs Python 3 with Tkinter (included in the standard installer). No other packages.

```powershell
python ruler.py
```

A ruler window opens across your monitor's full width, always on top. The monitor's real size is read from its EDID data, so there is no calibration step.

- **Resize** the window and the ruler redraws.
- **Drag it to another monitor** and it re-calibrates to that monitor's size.
- The middle of the window shows the monitor name, resolution, size in mm, diagonal, PPI and where the size came from.
- The dropdown in the middle switches between cm + inch, cm, mm, inch and px.

### Options

```powershell
python ruler.py --mm 527x296   # force the screen size in mm if your EDID is wrong
python ruler.py --info         # print the detected specs of the primary monitor and exit
python ruler.py --test         # run the self-check
```

### Desktop version limits

- If a monitor has no EDID (some virtual machines and docks), it falls back to Windows' DPI and the window says "ESTIMATED". Use `--mm` to fix it.
- Some monitors report no name in their EDID and show as "Unknown monitor". The size is still correct.

## Check it's accurate

Hold a real ruler or a credit card (85.6 mm wide) against the screen and compare. If it's off, recalibrate (web) or use `--mm` (desktop).
