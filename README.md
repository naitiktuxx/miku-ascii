# miku-ascii

**Turn any video into living text art — in classic black & white or full color.**

Drop a video into the folder, launch the app, and watch it come alive as animated ASCII characters right on your screen, complete with sound and smooth controls.

<p align="center">
  <img src="assets/preview.jpg" width="85%" alt="miku-ascii player preview" />
</p>

---

## What It Does

- **Two Ways to Watch** — Enjoy crisp black-and-white text art or vibrant full-color playback that keeps your video's original colors.
- **Visual Video Menu** — Opens a clean picker showing thumbnails, video length, and file size for every video in your folder.
- **Auto-Fit & Resize** — Automatically trims black borders, fits your screen, and adjusts smoothly whenever you resize the window.
- **Built-in Sound & Brightness** — Plays audio in sync with your video and lets you pause, mute, or brighten dark scenes anytime.
- **Works Effortlessly** — Works on Mac, Windows, and Linux. Once set up, it automatically finds everything it needs whenever you open it.

---

## How to Get Started

You only need **Python 3** installed on your computer.

### 1. Download
```bash
git clone https://github.com/naitiktuxx/miku-ascii.git
cd miku-ascii
```

### 2. Open & Watch
```bash
# Black & white mode
python3 miku_ascii.py

# Full-color mode
python3 miku_ascii_color.py
```

On the very first run, the app automatically installs anything it needs and starts right away.

Want to open a specific video directly? Just add its name:
```bash
python3 miku_ascii.py eye.mp4
```

> **Good to know:**
> - No manual setup needed — just run either script and missing packages are installed automatically.
> - Sound works automatically on Mac. On Windows or Linux, install `ffmpeg` if you'd like audio (without it, videos still play smoothly without sound).

---

## Controls

### In the Video Menu
- **Up / Down** (or **W / S**) — Move through videos
- **1–9** — Jump straight to a video
- **Enter** or **Click** — Start playing
- **R** — Refresh the list if you added a new video
- **Esc** — Close the app

### While Watching
- **Space** — Pause or play
- **M** — Mute or unmute sound
- **Up / Down** — Make the video brighter or darker
- **R** — Reset brightness, sound, and window size
- **Esc** or **B** — Go back to the video menu
