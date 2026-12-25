from screen_utils import run_ascii_app

BASE_TITLE = "miku-ascii"
TARGET_COLS = 140
FONT_NAME = "Courier New"
FONT_SIZE = 10
ASCII_CHARS = " .:-=+*#%@"

if __name__ == "__main__":
    run_ascii_app(
        base_title=BASE_TITLE,
        target_cols=TARGET_COLS,
        font_name=FONT_NAME,
        font_size=FONT_SIZE,
        ascii_chars=ASCII_CHARS,
        color_mode=False,
    )
