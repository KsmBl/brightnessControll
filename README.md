# ☀️ brightnessControll ✨

> *a kawaii little brightness & night mode controller for your wayland linux desktop (´｡• ᵕ •｡`) ♡*

---

## ✨ features (≧◡≦)

- 🌸 **frameless window** with smooth rounded corners and catppuccin mocha dark theme
- ☀️ **brightness dial** — drag the glowy head, scroll, or use arrow keys to adjust your screen brightness
- 🌙 **night mode dial** — warm up your display from 6500 K (cool daylight) all the way down to 2700 K (cozy candlelight uwu)
- 🖥️ **display info panel** — shows your connector, resolution, backlight type, gpu, and current color temperature
- ⚡ **no external tools needed** — night mode works natively via the wayland gamma protocol (zwlr_gamma_control_v1), no gammastep or redshift required!! (˶ᵔ ᵕ ᵔ˶)

---

## 🌷 screenshots

> *(coming soon nya~)*

---

## 💾 requirements

```
Python 3.11+
PyQt6 >= 6.4.0
brightnessctl   (for writing backlight values)
```

install deps:

```bash
pip install PyQt6
sudo pacman -S brightnessctl   # arch/manjaro
# or: sudo apt install brightnessctl
```

> 🌙 night mode works out of the box on any **wlroots-based wayland compositor** (sway, hyprland, river, etc.)  
> it also falls back to `gammastep`, `redshift`, or `wlsunset` if you have those installed (˵ •̀ ᴗ - ˵) ✧

---

## 🚀 running (⁀ᗢ⁀)

```bash
git clone https://github.com/yourname/brightnessControll
cd brightnessControll
python main.py
```

---

## 🎮 controls

| action | how |
|---|---|
| change brightness / night mode | drag the ✨ glowy arc head |
| fine-tune | scroll wheel on the dial |
| keyboard | arrow keys while dial is focused |

---

## 🗂️ project structure

```
brightnessControll/
├── main.py                          # entry point (˘ω˘)
└── brightness_control/
    ├── theme.py                     # catppuccin mocha palette 🎨
    ├── config.py                    # persistent json config
    ├── display_source.py            # reads backlight + screen info
    ├── wayland_gamma.py             # native zwlr gamma protocol ✨
    ├── dial_widget.py               # custom circular dial (QPainter)
    └── main_window.py               # frameless window + layout
```

---

## 🌸 how night mode works (nerd corner uwu)

instead of calling an external tool, `wayland_gamma.py` speaks the **`zwlr_gamma_control_v1`** wayland protocol directly over a unix socket — no dependencies needed! (≧▽≦)

it keeps the socket connection **alive** for the entire session because wlroots resets the gamma the moment the client disconnects. the color temperature uses the **tanner helland algorithm** to convert kelvin values into rgb multipliers that get uploaded as a 1024-point gamma ramp to every connected output.

---

## 🍬 style notes

the ui is inspired by the design of [batteryMonitor](./batteryMonitor/) in this same repo — frameless windows, custom `QPainter` widgets, and the gorgeous **catppuccin mocha** color palette. no qt designer, no ui files, pure python (´• ω •`) ♡

---

## 📜 license

do whatever you want with it, just be kind  (´｡• ᵕ •｡`) ♡

---

*made with ♡ and too much screen time*
