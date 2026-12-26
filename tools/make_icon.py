#!/usr/bin/env python3
"""Generate multi-platform application icons (.png, .ico, .icns) for CALL OF FIRE."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "icon"


def build_icon() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    size = 512
    img = Image.new("RGBA", (size, size), (14, 18, 26, 255))
    draw = ImageDraw.Draw(img)

    # Outer tactical shield border
    draw.rounded_rectangle((20, 20, size - 20, size - 20), radius=88, fill=(22, 29, 42, 255), outline=(255, 138, 42, 255), width=18)
    # Crosshair rings
    cx, cy = size // 2, size // 2
    draw.ellipse((cx - 148, cy - 148, cx + 148, cy + 148), outline=(56, 200, 245, 255), width=14)
    draw.ellipse((cx - 72, cy - 72, cx + 72, cy + 72), outline=(255, 186, 73, 255), width=10)
    # Crosshair ticks
    for x1, y1, x2, y2 in [
        (cx, 64, cx, 152), (cx, size - 152, cx, size - 64),
        (64, cy, 152, cy), (size - 152, cy, size - 64, cy),
    ]:
        draw.line((x1, y1, x2, y2), fill=(255, 138, 42, 255), width=16)

    # Composite Kenney Soldier sprite in the center
    soldier_path = ROOT / "assets" / "kenney" / "top-down-shooter" / "PNG" / "Soldier 1" / "soldier1_machine.png"
    if soldier_path.exists():
        spr = Image.open(soldier_path).convert("RGBA")
        spr = spr.resize((220, 180), Image.Resampling.LANCZOS).rotate(35, expand=True)
        img.alpha_composite(spr, (cx - spr.width // 2, cy - spr.height // 2))

    png_path = OUT_DIR / "call_of_fire.png"
    ico_path = OUT_DIR / "call_of_fire.ico"
    icns_path = OUT_DIR / "call_of_fire.icns"

    img.save(png_path)
    img.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    img.save(icns_path, format="ICNS")
    print(f"Generated icons in {OUT_DIR.relative_to(ROOT)}: .png, .ico, .icns")


if __name__ == "__main__":
    build_icon()
