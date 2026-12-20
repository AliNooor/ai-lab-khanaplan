"""Draws the app icon, a bowl with steam: python scripts/make_icons.py (needs Pillow)."""
from pathlib import Path

from PIL import Image, ImageDraw

BIG = 1024


def main() -> None:
    icon = Image.new("RGB", (BIG, BIG), "#0a5fe0")
    draw = ImageDraw.Draw(icon)
    draw.pieslice((242, 280, 782, 780), 0, 180, fill="white")                       # bowl
    draw.rounded_rectangle((212, 500, 812, 556), 28, fill="white")                  # rim
    draw.rounded_rectangle((412, 752, 612, 800), 24, fill="white")                  # foot
    for x, top in ((392, 300), (512, 250), (632, 300)):                             # steam
        draw.rounded_rectangle((x - 21, top, x + 21, 440), 21, fill="#a9c8fa")
    folder = Path(__file__).resolve().parent.parent / "public" / "icons"
    for size in (192, 512):
        icon.resize((size, size), Image.LANCZOS).save(folder / f"icon-{size}.png", optimize=True)


if __name__ == "__main__":
    main()
