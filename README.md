# miku-asci

<p align="center">
  <b>Real-time Monochrome &amp; Full-Colour ASCII Video Player</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.x-00E5FF?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/OpenCV-Video%20Processing-7B68EE?style=for-the-badge" alt="OpenCV" />
  <img src="https://img.shields.io/badge/Pygame-ASCII%20Rendering-FF9F43?style=for-the-badge" alt="Pygame" />
  <img src="https://img.shields.io/badge/NumPy-Frame%20Math-4DABCF?style=for-the-badge" alt="NumPy" />
</p>

---

**miku-asci** turns local videos into smooth, real-time ASCII animations in a resizable Pygame window—supporting both crisp monochrome luminance rendering and original RGB per-character colour playback, complete with an interactive thumbnail picker and synchronized audio.

## Features

- **Monochrome & Colour Modes** — Run high-contrast grayscale ASCII (`miku_asci.py`) or full RGB per-glyph colour ASCII (`miku_asci_color.py`).
- **Interactive Video Picker** — Automatically discovers `.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`, and `.m4v` files in the workspace and renders cropped frame thumbnails with resolution, duration, and file size.
- **Smart Letterbox Cropping** — Samples frames ahead of playback to automatically trim black bars and maximize usable ASCII canvas area.
- **Responsive Window Resizing** — Dynamically recalculates font size and grid dimensions on resize while preserving the video's aspect ratio.
- **Synchronized Audio Playback** — Extracts audio via `afconvert` (macOS) or `ffmpeg` and keeps playback synced with pause, mute, and seamless looping.
- **Live Brightness Control** — Adjust brightness on the fly (`-100` to `+150`) to bring out detail in dark scenes.
- **Auto Virtualenv Detection** — Automatically re-launches using the local `.venv` interpreter if dependencies aren't installed globally.

## Project Structure

```text
miku-asci/
├── miku_asci.py       # Monochrome ASCII player entry point (140 cols)
├── miku_asci_color.py # Full-colour RGB ASCII player entry point (110 cols)
├── screen_utils.py    # Video picker UI, cropping, audio sync, and ASCII renderer
├── eye.mp4            # Included sample video
└── requirements.txt   # Python dependencies
```

## Getting Started

### Prerequisites

- Python 3.9+
- Optional (for audio playback): `ffmpeg` (or built-in `afconvert` on macOS)

### Installation

```bash
git clone https://github.com/naitiktuxx/miku-asci.git
cd miku-asci

python3 -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Usage

Launch the interactive video selection menu:

```bash
# Monochrome ASCII mode
python miku_asci.py

# Full-colour RGB ASCII mode
python miku_asci_color.py
```

Or pass a video file directly from the command line:

```bash
python miku_asci.py eye.mp4
python miku_asci_color.py path/to/your-video.mp4
```

### Cross-Platform Dependency Handling

Before loading the player, `ensure_runtime()` in `screen_utils.py` checks your environment automatically:

- **Package Check (`cv2`, `numpy`, `pygame`)**: Uses `importlib.util.find_spec` to verify all required packages in the active Python interpreter.
- **Auto `.venv` Switch**: If any package is missing in the current interpreter, it checks for a local `.venv` (`.venv\Scripts\python.exe` on **Windows**, `.venv/bin/python` on **macOS / Linux**) and automatically re-launches the script inside it—so you don't have to activate `.venv` every time before running.
- **Missing Setup Prompt**: If `.venv` hasn't been created or packages are still missing, it exits cleanly with the exact `pip install -r requirements.txt` command to run.
- **Audio Fallback**: Probes `afconvert` (built into macOS) and `ffmpeg` (macOS / Linux / Windows) for audio extraction. If neither is installed, video playback still runs smoothly without audio.

## Controls

### Video Selection Menu

| Key / Input | Action |
| --- | --- |
| `Up` / `Down` or `W` / `S` | Navigate video list |
| `1`–`9` | Jump to item 1–9 |
| `Home` / `End` | Jump to first / last video |
| `Enter` / Left Click | Play selected video |
| Mouse Wheel | Scroll list |
| `R` | Refresh video list |
| `Esc` | Quit |

### Video Playback

| Key | Action |
| --- | --- |
| `Space` | Pause / Resume video & audio |
| `M` | Mute / Unmute audio |
| `Up` / `Down` | Increase / Decrease brightness |
| `R` | Reset brightness, unpause, unmute, and restore window size |
| `Esc` or `B` | Return to video selection menu |

## Customization

Edit the configuration constants at the top of `miku_asci.py` or `miku_asci_color.py` to tune density, font, or character ramp:

```python
BASE_TITLE = "miku-asci"
TARGET_COLS = 110
FONT_NAME = "Courier New"
FONT_SIZE = 9
ASCII_CHARS = " .:-=+*#%@"
```
