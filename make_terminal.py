"""Render the animated GitHub profile banners with Pillow."""

import random
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageColor, ImageDraw, ImageFont


# Configuration
ROOT = Path(__file__).resolve().parent
FONT_PATH = ROOT / "fonts" / "JetBrainsMono.ttf"
OPENING_PATH = ROOT / "terminal.gif"
FOOTER_PATH = ROOT / "terminal-footer.gif"
MAX_FILE_SIZE = 3_000_000
WIDTH = 900
OPENING_HEIGHT = 403
OPENING_BODY_SIZE = 37
OPENING_FIRST_BASELINE = 93
OPENING_LINE_HEIGHT = 39
FOOTER_HEIGHT = 234
WINDOW_INSET = 12
WINDOW_RADIUS = 23
TITLE_BAR_HEIGHT = 48
TEXT_LEFT = 38
FIRST_BASELINE = 108
LINE_HEIGHT = 44
BODY_SIZE = 40
TITLE_SIZE = 24
FONT_WEIGHT = 500
OUTPUT_INDENT = 2

CANVAS = "#090c10"
BACKGROUND = "#0f1419"
TITLE_BAR = "#192128"
BORDER = "#303a43"
MUTED = "#adb8c3"
TEXT = "#f0e8d8"
PINK = "#f093c0"
ORANGE = "#f0945c"
YELLOW = "#f4c766"
BLUE = "#99c2f5"
GREEN = "#9cc466"

TITLE = "amanda@github"
PROMPT = "$ "
OPENING_SESSION = (
    ("whoami", (("Amanda Baker", PINK),)),
    (
        "less -FX about.txt",
        (
            ("Georgia State grad", TEXT),
            ("Software engineer at QuantumMed", TEXT),
            ("I build personal projects.", TEXT),
        ),
    ),
    ("ls interests/", (("researching, building, exploring...", BLUE),)),
)
THANK_YOU = "Thank you for visiting"
FOOTER_SESSION = (
    (f'echo "{THANK_YOU}"', ((THANK_YOU, GREEN),)),
    ("exit", ()),
)

# GIF delays are in milliseconds and use multiples of 10.
RANDOM_SEED = 24
KEY_DELAY_RANGE = (40, 100)
FIRST_PROMPT_MS = 900
NEXT_PROMPT_MS = 650
CURSOR_BLINK_MS = 450
COMMAND_PAUSE_MS = 470
OUTPUT_LINE_MS = 410
FINAL_HOLD_MS = 4000
LOOP = 0


def load_font(size):
    font = ImageFont.truetype(str(FONT_PATH), size)
    font.set_variation_by_axes([FONT_WEIGHT])
    return font


def draw_terminal(height):
    image = Image.new("RGB", (WIDTH, height), CANVAS)
    draw = ImageDraw.Draw(image)
    left, top = WINDOW_INSET, WINDOW_INSET
    right, bottom = WIDTH - WINDOW_INSET - 1, height - WINDOW_INSET - 1
    title_bottom = top + TITLE_BAR_HEIGHT
    window = (left, top, right, bottom)
    draw.rounded_rectangle(window, WINDOW_RADIUS, fill=TITLE_BAR)
    draw.rectangle((left, title_bottom, right, bottom - WINDOW_RADIUS), fill=BACKGROUND)
    draw.rounded_rectangle(
        (left, bottom - 2 * WINDOW_RADIUS, right, bottom),
        WINDOW_RADIUS,
        fill=BACKGROUND,
    )
    draw.rounded_rectangle(window, WINDOW_RADIUS, outline=BORDER, width=2)
    draw.line((left + 2, title_bottom, right - 2, title_bottom), fill=BORDER)
    title_y = top + TITLE_BAR_HEIGHT // 2
    for x, color in zip((38, 60, 82), (PINK, ORANGE, YELLOW)):
        draw.ellipse((x - 6, title_y - 6, x + 6, title_y + 6), fill=color)
    draw.text((WIDTH // 2, title_y), TITLE, fill=MUTED, font=load_font(TITLE_SIZE), anchor="mm")
    return image


def make_palette():
    # Keep exact theme colors plus edge shades for antialiased text.
    colors = [ImageColor.getrgb(color) for color in (CANVAS, BACKGROUND, TITLE_BAR, BORDER, ORANGE)]
    for background, foregrounds in (
        (BACKGROUND, (TEXT, PINK, BLUE, GREEN, YELLOW, ORANGE)),
        (TITLE_BAR, (MUTED,)),
    ):
        dark = ImageColor.getrgb(background)
        for foreground in foregrounds:
            light = ImageColor.getrgb(foreground)
            for step in range(1, 33):
                colors.append(tuple(round(a + (b - a) * step / 32) for a, b in zip(dark, light)))
    palette = Image.new("P", (1, 1))
    palette.putpalette([component for color in dict.fromkeys(colors) for component in color])
    return palette


def render_frame(base, font, palette, transcript, active_command, cursor, first_baseline, line_height):
    cell_width = font.getlength("M")
    max_columns = int((base.width - 2 * TEXT_LEFT) // cell_width)
    max_rows = 1 + (base.height - WINDOW_INSET - 20 - first_baseline) // line_height
    lines = []

    entries = transcript
    if active_command is not None:
        entries = [*transcript, (PROMPT + active_command, TEXT, True)]
    for text, color, is_command in entries:
        indent = 0 if is_command else OUTPUT_INDENT
        columns = max_columns - indent - int(is_command)
        for start in range(0, max(1, len(text)), columns):
            lines.append((text[start : start + columns], color, indent, is_command and start == 0))

    frame = base.copy()
    draw = ImageDraw.Draw(frame)
    for row, (text, color, indent, has_prompt) in enumerate(lines[-max_rows:]):
        x = TEXT_LEFT + indent * cell_width
        baseline = first_baseline + row * line_height
        if has_prompt:
            draw.text((x, baseline), PROMPT, fill=GREEN, font=font, anchor="ls")
            draw.text(
                (x + len(PROMPT) * cell_width, baseline),
                text[len(PROMPT) :],
                fill=color,
                font=font,
                anchor="ls",
            )
        else:
            draw.text((x, baseline), text, fill=color, font=font, anchor="ls")

    if cursor:
        text = lines[-1][0]
        x = round(TEXT_LEFT + len(text) * cell_width)
        draw.rectangle((x + 2, baseline - 29, x + round(cell_width) - 3, baseline + 5), fill=GREEN)
    return frame.quantize(palette=palette, dither=Image.Dither.NONE)


def make_terminal(
    session, height, output_path, *, body_size=BODY_SIZE,
    first_baseline=FIRST_BASELINE, line_height=LINE_HEIGHT,
):
    base = draw_terminal(height)
    font = load_font(body_size)
    palette = make_palette()
    rng = random.Random(RANDOM_SEED)
    transcript, frames, durations = [], [], []

    def add_frame(duration, active_command=None, cursor=False):
        frames.append(
            render_frame(
                base, font, palette, transcript, active_command, cursor, first_baseline, line_height
            )
        )
        durations.append(duration)

    for command_index, (command, outputs) in enumerate(session):
        remaining = FIRST_PROMPT_MS if command_index == 0 else NEXT_PROMPT_MS
        cursor = True
        while remaining:
            duration = min(remaining, CURSOR_BLINK_MS)
            add_frame(duration, active_command="", cursor=cursor)
            remaining -= duration
            cursor = not cursor

        for length in range(1, len(command) + 1):
            delay = rng.randrange(KEY_DELAY_RANGE[0], KEY_DELAY_RANGE[1] + 10, 10)
            add_frame(delay, active_command=command[:length], cursor=True)

        transcript.append((PROMPT + command, TEXT, True))
        is_last_command = command_index == len(session) - 1
        add_frame(FINAL_HOLD_MS if is_last_command and not outputs else COMMAND_PAUSE_MS)
        for output_index, (line, color) in enumerate(outputs):
            transcript.append((line, color, False))
            final_line = is_last_command and output_index == len(outputs) - 1
            add_frame(FINAL_HOLD_MS if final_line else OUTPUT_LINE_MS)

    with NamedTemporaryFile(dir=output_path.parent, suffix=".gif", delete=False) as output:
        temporary_path = Path(output.name)
    try:
        frames[0].save(
            temporary_path,
            save_all=True,
            append_images=frames[1:],
            duration=durations,
            palette=bytes(palette.getpalette()),
            disposal=1,
            loop=LOOP,
            optimize=False,
        )
        file_size = temporary_path.stat().st_size
        if file_size >= MAX_FILE_SIZE:
            raise ValueError(f"GIF is {file_size:,} bytes. Limit is {MAX_FILE_SIZE:,} bytes.")
        temporary_path.replace(output_path)
    finally:
        temporary_path.unlink(missing_ok=True)

    print(f"Wrote {output_path.name} ({file_size:,} bytes)")


if __name__ == "__main__":
    make_terminal(
        OPENING_SESSION,
        OPENING_HEIGHT,
        OPENING_PATH,
        body_size=OPENING_BODY_SIZE,
        first_baseline=OPENING_FIRST_BASELINE,
        line_height=OPENING_LINE_HEIGHT,
    )
    make_terminal(FOOTER_SESSION, FOOTER_HEIGHT, FOOTER_PATH)
