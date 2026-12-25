import importlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_REQUIRED_PACKAGES = {
    "cv2": "opencv-python>=4.8.0",
    "numpy": "numpy>=2.0.0",
    "pygame": "pygame>=2.5.0",
}


def _reexec_with_python(python_exe: Path) -> None:
    """Re-launch the current script using ``python_exe``."""
    os.environ["_MIKU_ASCII_REEXEC"] = "1"
    cmd = [str(python_exe), *sys.argv]
    if sys.platform == "win32":
        raise SystemExit(subprocess.call(cmd))
    os.execv(str(python_exe), cmd)


def _install_packages(python_exe: Path, specs, requirements_file: Path) -> bool:
    """Ensure pip is available on ``python_exe`` and install missing dependencies."""
    has_pip = (
        subprocess.run(
            [str(python_exe), "-m", "pip", "--version"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        ).returncode
        == 0
    )
    if not has_pip:
        subprocess.run(
            [str(python_exe), "-m", "ensurepip", "--upgrade"],
            check=False,
        )

    if len(specs) == len(_REQUIRED_PACKAGES) and requirements_file.is_file():
        install_args = ["-r", str(requirements_file)]
    else:
        install_args = specs

    res = subprocess.run([str(python_exe), "-m", "pip", "install", *install_args], check=False)
    return res.returncode == 0


def ensure_runtime():
    """Verify required packages and auto-install them into .venv (or active venv) if missing."""
    missing = [pkg for pkg in _REQUIRED_PACKAGES if importlib.util.find_spec(pkg) is None]
    if not missing:
        return

    project_dir = Path(__file__).resolve().parent
    venv_dir = project_dir / ".venv"
    venv_python = (
        venv_dir / "Scripts" / "python.exe"
        if sys.platform == "win32"
        else venv_dir / "bin" / "python"
    )
    can_reexec = bool(sys.argv and Path(sys.argv[0]).is_file())
    already_in_venv_python = (
        venv_python.is_file()
        and os.path.abspath(sys.executable) == os.path.abspath(str(venv_python))
    )

    if (
        venv_python.is_file()
        and not already_in_venv_python
        and os.environ.get("_MIKU_ASCII_REEXEC") != "1"
        and can_reexec
    ):
        _reexec_with_python(venv_python)

    specs = [_REQUIRED_PACKAGES[pkg] for pkg in missing]
    requirements_file = project_dir / "requirements.txt"
    in_any_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)

    print(f"Missing dependencies ({', '.join(missing)}). Installing automatically...")

    if in_any_venv:
        target_python = Path(sys.executable)
    elif not venv_python.is_file():
        print(f"Creating virtual environment at {venv_dir}...")
        venv_res = subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=False)
        if venv_res.returncode == 0 and venv_python.is_file():
            target_python = venv_python
        else:
            target_python = Path(sys.executable)
    else:
        target_python = venv_python

    if _install_packages(target_python, specs, requirements_file):
        if os.path.abspath(str(target_python)) != os.path.abspath(sys.executable):
            if can_reexec:
                _reexec_with_python(target_python)
        importlib.invalidate_caches()
        still_missing = [pkg for pkg in _REQUIRED_PACKAGES if importlib.util.find_spec(pkg) is None]
        if not still_missing:
            return

    raise SystemExit(
        f"Could not automatically install missing dependencies: {', '.join(missing)}. "
        "Please check your internet connection or Python/pip setup and try again."
    )


def resolve_video_path(video_path: str) -> str:
    """Resolve a video path from CWD first, falling back to the project directory."""
    candidate = Path(video_path)
    if candidate.exists():
        return str(candidate)
    project_candidate = Path(__file__).resolve().parent / video_path
    if project_candidate.exists():
        return str(project_candidate)
    return video_path


class VideoAudioPlayer:
    """Extracts and controls audio playback for a video using pygame.mixer."""

    def __init__(self, video_path: str):
        self.available = False
        self.muted = False
        self.paused = False
        self._wav_path = None
        self._load_audio(video_path)

    def _extract_wav(self, video_path: str) -> bool:
        fd, wav_path = tempfile.mkstemp(prefix="miku_ascii_", suffix=".wav")
        os.close(fd)
        self._wav_path = wav_path

        commands = []
        if shutil.which("afconvert"):
            commands.append([
                "afconvert", video_path, wav_path, "-d", "LEI16@44100", "-c", "2", "-f", "WAVE"
            ])
        if shutil.which("ffmpeg"):
            commands.append([
                "ffmpeg", "-y", "-i", video_path, "-vn",
                "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2", wav_path,
            ])

        for cmd in commands:
            try:
                res = subprocess.run(
                    cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False
                )
                if res.returncode == 0 and os.path.exists(wav_path) and os.path.getsize(wav_path) > 44:
                    return True
            except OSError:
                continue

        self._remove_temp_wav()
        return False

    def _load_audio(self, video_path: str):
        if not self._extract_wav(video_path):
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(self._wav_path)
            pygame.mixer.music.set_volume(1.0)
            self.available = True
        except pygame.error:
            self.available = False
            self._remove_temp_wav()

    def play(self):
        if self.available:
            pygame.mixer.music.play()
            pygame.mixer.music.set_volume(0.0 if self.muted else 1.0)

    def set_muted(self, muted: bool) -> bool:
        self.muted = muted
        if self.available:
            pygame.mixer.music.set_volume(0.0 if self.muted else 1.0)
        return self.muted

    def toggle_mute(self) -> bool:
        return self.set_muted(not self.muted)

    def set_paused(self, paused: bool):
        self.paused = paused
        if not self.available:
            return
        if paused:
            pygame.mixer.music.pause()
        else:
            pygame.mixer.music.unpause()

    def _remove_temp_wav(self):
        if self._wav_path and os.path.exists(self._wav_path):
            try:
                os.unlink(self._wav_path)
            except OSError:
                pass
        self._wav_path = None

    def cleanup(self):
        if self.available:
            try:
                pygame.mixer.music.stop()
                if hasattr(pygame.mixer.music, "unload"):
                    pygame.mixer.music.unload()
            except pygame.error:
                pass
            self.available = False
        self._remove_temp_wav()


def format_window_title(base_title: str, paused: bool, muted: bool, brightness: int = 0) -> str:
    """Build a window caption reflecting pause, mute, brightness, and controls."""
    flags = []
    if paused:
        flags.append("PAUSED")
    if muted:
        flags.append("MUTED")
    flags.append(f"Bright: {brightness:+d}")
    hint = "Space: Pause | M: Mute | Up/Down: Bright | R: Reset | Esc: Menu"
    return f"{base_title} [{' | '.join(flags)}] ({hint})"


def apply_brightness(image, brightness: int):
    """Shift pixel brightness so dark pixels gain visibility/color, clamped to [0, 255]."""
    if brightness == 0:
        return image
    return np.clip(image.astype(np.int16) + brightness, 0, 255).astype(np.uint8)


VIDEO_EXTENSIONS = (".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v")


def discover_videos(directory=None) -> list:
    """Return sorted video file paths from the project directory (and CWD if different)."""
    search_dirs = [Path(directory).resolve()] if directory else [Path(__file__).resolve().parent]
    if directory is None:
        cwd = Path.cwd().resolve()
        if cwd not in search_dirs:
            search_dirs.append(cwd)

    seen = set()
    videos = []
    for folder in search_dirs:
        if not folder.is_dir():
            continue
        for entry in folder.iterdir():
            if entry.is_file() and entry.suffix.lower() in VIDEO_EXTENSIONS:
                resolved = entry.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    videos.append(entry)

    videos.sort(key=lambda p: (p.name.lower(), p.name))
    return videos


def _format_file_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{num_bytes} B"


def _truncate_text(font, text: str, max_width: int) -> str:
    if font.size(text)[0] <= max_width:
        return text
    ellipsis = "..."
    trimmed = text
    while len(trimmed) > 1 and font.size(trimmed + ellipsis)[0] > max_width:
        trimmed = trimmed[:-1]
    return trimmed + ellipsis


def _format_duration(seconds: float) -> str:
    if seconds <= 0:
        return ""
    total = int(round(seconds))
    mins, secs = divmod(total, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def _build_video_preview(video_path: Path, thumb_size=(96, 54)):
    """Extract a representative cropped thumbnail surface and metadata string."""
    tw, th = thumb_size
    thumb = pygame.Surface((tw, th))
    thumb.fill((18, 22, 30))

    try:
        size_str = _format_file_size(video_path.stat().st_size)
    except OSError:
        size_str = ""

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        cap.release()
        return thumb, size_str

    try:
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        meta_parts = [p for p in (size_str,) if p]
        if width > 0 and height > 0:
            meta_parts.append(f"{width}x{height}")
        if fps > 0 and total_frames > 0:
            dur = _format_duration(total_frames / fps)
            if dur:
                meta_parts.append(dur)

        sample_indices = [0]
        if total_frames > 4:
            sample_indices = [
                max(0, total_frames // 5),
                max(0, total_frames // 2),
                max(0, total_frames // 10),
                0,
            ]

        chosen_frame = None
        for idx in sample_indices:
            if idx > 0:
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            if chosen_frame is None:
                chosen_frame = frame
            if frame.mean() > 10.0:
                chosen_frame = frame
                break

        if chosen_frame is not None:
            mask = chosen_frame.max(axis=2) > 12
            if mask.any():
                rows = np.where(mask.any(axis=1))[0]
                cols = np.where(mask.any(axis=0))[0]
                y0, y1 = int(rows[0]), int(rows[-1]) + 1
                x0, x1 = int(cols[0]), int(cols[-1]) + 1
                if (x1 - x0) >= 16 and (y1 - y0) >= 16:
                    chosen_frame = chosen_frame[y0:y1, x0:x1]

            fh, fw = chosen_frame.shape[:2]
            if fw > 0 and fh > 0:
                scale = min(tw / fw, th / fh)
                nw = max(1, int(round(fw * scale)))
                nh = max(1, int(round(fh * scale)))
                resized = cv2.resize(chosen_frame, (nw, nh), interpolation=cv2.INTER_AREA)
                rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
                frame_surf = pygame.image.frombuffer(rgb.tobytes(), (nw, nh), "RGB").copy()
                thumb.blit(frame_surf, ((tw - nw) // 2, (th - nh) // 2))

        return thumb, "  |  ".join(meta_parts)
    finally:
        cap.release()


def _draw_top_loading_bar(screen, progress: float, status_text: str = None):
    """Draw a mobile-browser-style left-to-right loading bar along the top edge."""
    if screen is None:
        return
    win_w, win_h = screen.get_size()
    progress = max(0.0, min(1.0, float(progress)))

    bar_h = 4
    track_color = (24, 30, 42)
    fill_color = (0, 229, 255)
    tip_color = (190, 250, 255)
    glow_color = (0, 115, 138)

    pygame.draw.rect(screen, track_color, pygame.Rect(0, 0, win_w, bar_h))
    fill_w = int(round(win_w * progress))
    if fill_w > 0:
        pygame.draw.rect(screen, fill_color, pygame.Rect(0, 0, fill_w, bar_h))
        tip_w = min(28, fill_w)
        pygame.draw.rect(screen, tip_color, pygame.Rect(fill_w - tip_w, 0, tip_w, bar_h))
        pygame.draw.line(screen, glow_color, (0, bar_h), (fill_w - 1, bar_h))

    if status_text is not None:
        footer_rect = pygame.Rect(0, max(0, win_h - 42), win_w, 42)
        pygame.draw.rect(screen, (13, 16, 23), footer_rect)
        status_font = pygame.font.SysFont("Helvetica", 13, bold=True)
        pct = int(round(progress * 100))
        label = _truncate_text(status_font, f"{status_text} ({pct}%)", max(120, win_w - 56))
        screen.blit(status_font.render(label, True, fill_color), (28, win_h - 34))

    pygame.display.flip()
    pygame.event.pump()


def select_video_menu(base_title: str, directory=None):
    """Show an interactive Pygame menu with video thumbnails, or return None on quit."""
    win_w, win_h = 780, 560
    screen = pygame.display.set_mode((win_w, win_h), pygame.RESIZABLE)
    pygame.display.set_caption(f"{base_title} - Select Video")

    title_font = pygame.font.SysFont("Helvetica", 26, bold=True)
    sub_font = pygame.font.SysFont("Helvetica", 13)
    item_font = pygame.font.SysFont("Menlo", 16, bold=True)
    hint_font = pygame.font.SysFont("Helvetica", 13)

    videos = discover_videos(directory)
    preview_cache = {}
    selected = 0
    scroll = 0
    clock = pygame.time.Clock()
    needs_preload_bar = bool(videos)

    thumb_size = (96, 54)
    row_h = 70

    bg_color = (13, 16, 23)
    panel_color = (21, 26, 36)
    row_hover_color = (28, 38, 54)
    row_selected_color = (20, 52, 72)
    accent_color = (0, 229, 255)
    text_color = (240, 245, 255)
    muted_color = (145, 160, 180)
    border_color = (42, 52, 70)

    while True:
        win_w, win_h = screen.get_size()
        list_top = 108
        list_bottom = max(list_top + 80, win_h - 54)
        list_rect = pygame.Rect(28, list_top, max(240, win_w - 56), list_bottom - list_top)
        visible_rows = max(1, (list_rect.height - 16) // row_h)

        if videos:
            selected = max(0, min(selected, len(videos) - 1))
            if selected < scroll:
                scroll = selected
            elif selected >= scroll + visible_rows:
                scroll = selected - visible_rows + 1
            max_scroll = max(0, len(videos) - visible_rows)
            scroll = max(0, min(scroll, max_scroll))
        else:
            selected = 0
            scroll = 0

        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None

            if event.type == pygame.VIDEORESIZE:
                screen = pygame.display.set_mode((max(460, event.w), max(360, event.h)), pygame.RESIZABLE)

            elif event.type == pygame.MOUSEWHEEL and videos:
                scroll = max(0, min(max(0, len(videos) - visible_rows), scroll - event.y))

            elif event.type == pygame.MOUSEMOTION and videos:
                if list_rect.collidepoint(event.pos):
                    rel_y = event.pos[1] - (list_rect.y + 8)
                    idx = scroll + rel_y // row_h
                    if 0 <= rel_y and idx < len(videos):
                        selected = idx

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and videos:
                if list_rect.collidepoint(event.pos):
                    rel_y = event.pos[1] - (list_rect.y + 8)
                    idx = scroll + rel_y // row_h
                    if 0 <= rel_y and idx < len(videos):
                        return str(videos[idx])

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
                if event.key == pygame.K_r:
                    videos = discover_videos(directory)
                    preview_cache.clear()
                    selected = 0
                    scroll = 0
                    needs_preload_bar = bool(videos)
                elif videos:
                    if event.key in (pygame.K_UP, pygame.K_w):
                        selected = (selected - 1) % len(videos)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        selected = (selected + 1) % len(videos)
                    elif event.key == pygame.K_HOME:
                        selected = 0
                    elif event.key == pygame.K_END:
                        selected = len(videos) - 1
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        return str(videos[selected])
                    elif pygame.K_1 <= event.key <= pygame.K_9:
                        idx = event.key - pygame.K_1
                        if idx < len(videos):
                            selected = idx

        screen.fill(bg_color)

        header_surf = title_font.render(base_title, True, accent_color)
        screen.blit(header_surf, (28, 22))

        folder_label = str(Path(directory).resolve() if directory else Path(__file__).resolve().parent)
        count_label = f"{len(videos)} video{'s' if len(videos) != 1 else ''} in {_truncate_text(sub_font, folder_label, max(120, win_w - 220))}"
        sub_surf = sub_font.render(count_label, True, muted_color)
        screen.blit(sub_surf, (28, 56))

        prompt_surf = sub_font.render("Choose a video to play:", True, text_color)
        screen.blit(prompt_surf, (28, 82))

        pygame.draw.rect(screen, panel_color, list_rect, border_radius=10)
        pygame.draw.rect(screen, border_color, list_rect, width=1, border_radius=10)

        if not videos:
            empty_msg = "No videos found (.mp4, .mov, .avi, .mkv, .webm, .m4v)."
            empty_hint = "Add a video file to this folder and press R to refresh."
            screen.blit(item_font.render(empty_msg, True, text_color), (list_rect.x + 20, list_rect.y + 28))
            screen.blit(sub_font.render(empty_hint, True, muted_color), (list_rect.x + 20, list_rect.y + 58))
        else:
            end_idx = min(len(videos), scroll + visible_rows)
            missing_keys = [
                videos[i]
                for i in range(scroll, end_idx)
                if str(videos[i].resolve()) not in preview_cache
            ]
            total_missing = len(missing_keys)
            loaded_missing = 0

            for i in range(scroll, end_idx):
                row_idx = i - scroll
                row_rect = pygame.Rect(
                    list_rect.x + 8,
                    list_rect.y + 8 + row_idx * row_h,
                    list_rect.width - 16,
                    row_h - 6,
                )
                is_selected = i == selected
                is_hovered = row_rect.collidepoint(mouse_pos)

                if is_selected:
                    pygame.draw.rect(screen, row_selected_color, row_rect, border_radius=8)
                    pygame.draw.rect(screen, accent_color, row_rect, width=1, border_radius=8)
                elif is_hovered:
                    pygame.draw.rect(screen, row_hover_color, row_rect, border_radius=8)

                video_path = videos[i]
                cache_key = str(video_path.resolve())
                if cache_key not in preview_cache:
                    if needs_preload_bar and total_missing > 0:
                        _draw_top_loading_bar(
                            screen,
                            max(0.08, loaded_missing / total_missing),
                            f"Loading previews ({loaded_missing + 1}/{total_missing})...",
                        )
                    preview_cache[cache_key] = _build_video_preview(video_path, thumb_size)
                    loaded_missing += 1
                thumb_surf, meta_str = preview_cache[cache_key]

                thumb_x = row_rect.x + 10
                thumb_y = row_rect.y + (row_rect.height - thumb_size[1]) // 2
                screen.blit(thumb_surf, (thumb_x, thumb_y))
                thumb_border = accent_color if is_selected else border_color
                pygame.draw.rect(
                    screen,
                    thumb_border,
                    pygame.Rect(thumb_x, thumb_y, thumb_size[0], thumb_size[1]),
                    width=1,
                )

                text_x = thumb_x + thumb_size[0] + 16
                max_text_w = max(80, row_rect.right - text_x - 14)
                prefix = "> " if is_selected else ""
                label = _truncate_text(item_font, f"{prefix}{i + 1}. {video_path.name}", max_text_w)
                name_surf = item_font.render(label, True, text_color if is_selected else (215, 225, 240))
                meta_surf = sub_font.render(
                    _truncate_text(sub_font, meta_str, max_text_w),
                    True,
                    accent_color if is_selected else muted_color,
                )

                screen.blit(name_surf, (text_x, row_rect.y + 11))
                screen.blit(meta_surf, (text_x, row_rect.y + 37))

            if len(videos) > visible_rows:
                scroll_info = sub_font.render(
                    f"{scroll + 1}-{end_idx} / {len(videos)}", True, muted_color
                )
                screen.blit(scroll_info, (list_rect.right - scroll_info.get_width(), 82))

        footer = "[Up/Down] Navigate   [1-9] Jump   [Enter/Click] Play   [R] Refresh   [Esc] Quit"
        footer_surf = hint_font.render(footer, True, muted_color)
        screen.blit(footer_surf, (28, win_h - 34))

        if needs_preload_bar:
            needs_preload_bar = False
            _draw_top_loading_bar(screen, 1.0)
            pygame.time.delay(50)
            pygame.draw.rect(screen, bg_color, pygame.Rect(0, 0, win_w, 6))

        pygame.display.flip()
        clock.tick(30)


ensure_runtime()

import cv2
import numpy as np
import pygame


def detect_content_crop(cap, threshold: int = 12, sample_count: int = 24, progress_cb=None):
    """Detect non-black content bounds across sampled frames to trim letterbox bars.

    Returns ``(x0, y0, x1, y1)`` slice coordinates and rewinds ``cap`` to frame 0.
    """
    orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    if orig_w <= 0 or orig_h <= 0 or total_frames <= 0:
        return 0, 0, max(1, orig_w), max(1, orig_h)

    x0, y0 = orig_w, orig_h
    x1, y1 = 0, 0

    indices = np.linspace(0, max(0, total_frames - 1), min(sample_count, total_frames), dtype=int)
    total_steps = max(1, len(indices))
    for step, idx in enumerate(indices):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
        ret, frame = cap.read()
        if progress_cb is not None:
            progress_cb((step + 1) / total_steps)
        if not ret:
            continue

        mask = frame.max(axis=2) > threshold
        if not mask.any():
            continue

        rows = np.where(mask.any(axis=1))[0]
        cols = np.where(mask.any(axis=0))[0]
        y0 = min(y0, int(rows[0]))
        y1 = max(y1, int(rows[-1]) + 1)
        x0 = min(x0, int(cols[0]))
        x1 = max(x1, int(cols[-1]) + 1)

    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    if x1 <= x0 or y1 <= y0:
        return 0, 0, orig_w, orig_h

    pad = 2
    x0 = max(0, x0 - pad)
    y0 = max(0, y0 - pad)
    x1 = min(orig_w, x1 + pad)
    y1 = min(orig_h, y1 + pad)

    if (x1 - x0) < 16 or (y1 - y0) < 16:
        return 0, 0, orig_w, orig_h

    return x0, y0, x1, y1


def fit_ascii_grid_to_bounds(
    frame_width: int,
    frame_height: int,
    max_w: int,
    max_h: int,
    target_cols: int,
    font_name: str,
    min_font_size: int = 5,
    max_font_size: int = 48,
):
    """Pick font and grid dimensions that fill ``(max_w, max_h)`` while keeping aspect ratio."""
    if frame_width <= 0 or frame_height <= 0:
        raise ValueError("Frame dimensions must be positive.")

    max_w = max(1, int(max_w))
    max_h = max(1, int(max_h))

    font = None
    cell_w = 1
    cell_h = 1

    for size in range(max_font_size, min_font_size - 1, -1):
        font = pygame.font.SysFont(font_name, size, bold=True)
        cell_w = max(1, font.size("A")[0])
        cell_h = max(1, font.get_linesize())

        cols = target_cols
        rows = max(1, int(cols * frame_height / frame_width * cell_w / cell_h))

        if cols * cell_w <= max_w and rows * cell_h <= max_h:
            return font, cell_w, cell_h, cols, rows

    if font is None:
        font = pygame.font.SysFont(font_name, min_font_size, bold=True)
        cell_w = max(1, font.size("A")[0])
        cell_h = max(1, font.get_linesize())

    max_cols_by_w = max(1, max_w // cell_w)
    max_rows_by_h = max(1, max_h // cell_h)
    cols_by_h = max(1, int(max_rows_by_h * frame_width / frame_height * cell_h / cell_w))

    cols = min(target_cols, max_cols_by_w, cols_by_h)
    rows = min(max_rows_by_h, max(1, int(cols * frame_height / frame_width * cell_w / cell_h)))

    return font, cell_w, cell_h, cols, rows


def fit_ascii_grid_to_screen(
    frame_width: int,
    frame_height: int,
    target_cols: int,
    font_name: str,
    base_font_size: int,
    min_font_size: int = 5,
    max_screen_ratio: float = 0.85,
):
    """Compute initial font and grid dimensions that fit within the user's screen."""
    display_info = pygame.display.Info()
    screen_w = display_info.current_w if display_info.current_w > 0 else 1280
    screen_h = display_info.current_h if display_info.current_h > 0 else 720

    max_win_w = max(1, int(screen_w * max_screen_ratio))
    max_win_h = max(1, int(screen_h * max_screen_ratio))

    return fit_ascii_grid_to_bounds(
        frame_width,
        frame_height,
        max_win_w,
        max_win_h,
        target_cols,
        font_name,
        min_font_size=min_font_size,
        max_font_size=base_font_size,
    )


def _prepare_ascii_video(
    video_path: str,
    target_cols: int,
    font_name: str,
    font_size: int,
    ascii_chars: str,
    color_mode: bool = False,
    progress_cb=None,
):
    """Open video, detect crop, extract audio, and build ASCII grid before playback."""
    def report(value: float):
        if progress_cb is not None:
            progress_cb(value)

    report(0.08)
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"Error: Cannot open video: {video_path}")
        return None

    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0:
        fps = 30

    report(0.15)
    crop_bounds = detect_content_crop(
        cap,
        progress_cb=(lambda frac: report(0.15 + frac * 0.48)) if progress_cb else None,
    )

    report(0.68)
    ret, frame = cap.read()
    if not ret:
        print(f"No frames found in: {video_path}")
        cap.release()
        return None

    crop_x0, crop_y0, crop_x1, crop_y1 = crop_bounds
    w = crop_x1 - crop_x0
    h = crop_y1 - crop_y0

    report(0.74)
    audio = VideoAudioPlayer(video_path)

    report(0.92)
    font, cell_w, cell_h, cols, rows = fit_ascii_grid_to_screen(
        w, h, target_cols, font_name, font_size
    )
    glyphs = (
        None
        if color_mode
        else {c: font.render(c, True, (255, 255, 255)) for c in ascii_chars if c != " "}
    )

    report(1.0)
    if progress_cb is not None:
        pygame.time.delay(60)

    return {
        "cap": cap,
        "frame": frame,
        "fps": fps,
        "crop_bounds": crop_bounds,
        "w": w,
        "h": h,
        "font": font,
        "cell_w": cell_w,
        "cell_h": cell_h,
        "cols": cols,
        "rows": rows,
        "glyphs": glyphs,
        "audio": audio,
    }


def play_ascii_video(
    video_path: str,
    base_title: str,
    target_cols: int,
    font_name: str,
    font_size: int,
    ascii_chars: str,
    color_mode: bool = False,
    progress_cb=None,
) -> str:
    """Play a video as ASCII art; returns 'menu' or 'quit'."""
    prepared = _prepare_ascii_video(
        video_path,
        target_cols=target_cols,
        font_name=font_name,
        font_size=font_size,
        ascii_chars=ascii_chars,
        color_mode=color_mode,
        progress_cb=progress_cb,
    )
    if prepared is None:
        return "menu"

    cap = prepared["cap"]
    frame = prepared["frame"]
    ret = True
    fps = prepared["fps"]
    crop_x0, crop_y0, crop_x1, crop_y1 = prepared["crop_bounds"]
    w, h = prepared["w"], prepared["h"]
    font = prepared["font"]
    cell_w, cell_h = prepared["cell_w"], prepared["cell_h"]
    cols, rows = prepared["cols"], prepared["rows"]
    glyphs = prepared["glyphs"]
    audio = prepared["audio"]

    init_win_w, init_win_h = cols * cell_w, rows * cell_h
    win_w, win_h = init_win_w, init_win_h
    screen = pygame.display.set_mode((win_w, win_h), pygame.RESIZABLE)

    default_brightness = 20
    paused = False
    muted = False
    brightness = default_brightness
    brightness_step = 10
    min_brightness, max_brightness = -100, 150
    video_title = f"{base_title} - {Path(video_path).name}"

    def refresh_caption():
        pygame.display.set_caption(format_window_title(video_title, paused, muted, brightness))

    refresh_caption()

    clock = pygame.time.Clock()
    max_index = len(ascii_chars) - 1
    action = "menu"

    audio.play()

    try:
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return "quit"

                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_b):
                        return "menu"
                    if event.key == pygame.K_m:
                        muted = audio.toggle_mute()
                        refresh_caption()
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                        audio.set_paused(paused)
                        refresh_caption()
                    elif event.key == pygame.K_UP:
                        brightness = min(max_brightness, brightness + brightness_step)
                        refresh_caption()
                    elif event.key == pygame.K_DOWN:
                        brightness = max(min_brightness, brightness - brightness_step)
                        refresh_caption()
                    elif event.key == pygame.K_r:
                        brightness = default_brightness
                        paused = False
                        audio.set_paused(False)
                        muted = audio.set_muted(False)
                        if pygame.display.get_surface().get_size() != (init_win_w, init_win_h):
                            pygame.display.set_mode((init_win_w, init_win_h), pygame.RESIZABLE)
                        refresh_caption()

            if not ret:
                break

            screen = pygame.display.get_surface()
            cur_w, cur_h = screen.get_size()
            if (cur_w, cur_h) != (win_w, win_h):
                win_w, win_h = cur_w, cur_h
                font, cell_w, cell_h, cols, rows = fit_ascii_grid_to_bounds(
                    w, h, win_w, win_h, target_cols, font_name
                )
                if not color_mode:
                    glyphs = {c: font.render(c, True, (255, 255, 255)) for c in ascii_chars if c != " "}

            offset_x = (win_w - cols * cell_w) // 2
            offset_y = (win_h - rows * cell_h) // 2
            cropped = frame[crop_y0:crop_y1, crop_x0:crop_x1]

            screen.fill((0, 0, 0))

            if color_mode:
                small = cv2.resize(cropped, (cols, rows), interpolation=cv2.INTER_AREA)
                small = apply_brightness(small, brightness)
                rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
                gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

                for y in range(rows):
                    for x in range(cols):
                        char = ascii_chars[int(gray[y, x] / 255 * max_index)]
                        if char != " ":
                            r, g, b = rgb[y, x]
                            text = font.render(char, True, (int(r), int(g), int(b)))
                            screen.blit(text, (offset_x + x * cell_w, offset_y + y * cell_h))
            else:
                gray = cv2.cvtColor(cropped, cv2.COLOR_BGR2GRAY)
                small = cv2.resize(gray, (cols, rows))
                small = cv2.normalize(small, None, 0, 255, cv2.NORM_MINMAX)
                small = apply_brightness(small, brightness)

                for y in range(rows):
                    for x in range(cols):
                        char = ascii_chars[int(small[y, x] / 255 * max_index)]
                        if char != " ":
                            screen.blit(glyphs[char], (offset_x + x * cell_w, offset_y + y * cell_h))

            pygame.display.flip()
            clock.tick(fps)

            if not paused:
                ret, frame = cap.read()
                if not ret:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = cap.read()
                    if not ret:
                        break
                    audio.play()
    finally:
        audio.cleanup()
        cap.release()

    return action


def run_ascii_app(
    base_title: str,
    target_cols: int,
    font_name: str,
    font_size: int,
    ascii_chars: str,
    color_mode: bool = False,
):
    """Launch the video selection menu (or play CLI arg) and run the ASCII player."""
    pygame.init()
    try:
        cli_video = resolve_video_path(sys.argv[1]) if len(sys.argv) > 1 else None
        while True:
            from_menu = cli_video is None
            video_path = cli_video or select_video_menu(base_title)
            cli_video = None
            if not video_path:
                break

            progress_cb = None
            if from_menu:
                menu_screen = pygame.display.get_surface()
                status_label = f"Loading {Path(video_path).name}..."
                progress_cb = lambda p: _draw_top_loading_bar(menu_screen, p, status_label)

            outcome = play_ascii_video(
                video_path,
                base_title=base_title,
                target_cols=target_cols,
                font_name=font_name,
                font_size=font_size,
                ascii_chars=ascii_chars,
                color_mode=color_mode,
                progress_cb=progress_cb,
            )
            if outcome == "quit":
                break
    finally:
        pygame.quit()
