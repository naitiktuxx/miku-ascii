from screen_utils import run_ascii_app

BASE_TITLE = "miku-asci Color"
TARGET_COLS = 110
FONT_NAME = "Courier New"
FONT_SIZE = 9
ASCII_CHARS = " .:-=+*#%@"

if __name__ == "__main__":
    run_ascii_app(
        base_title=BASE_TITLE,
        target_cols=TARGET_COLS,
        font_name=FONT_NAME,
        font_size=FONT_SIZE,
        ascii_chars=ASCII_CHARS,
        color_mode=True,
    )
