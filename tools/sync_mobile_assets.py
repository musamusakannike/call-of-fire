#!/usr/bin/env python3
"""Sync verified Kenney sprites, mobile-controls UI, fonts, icons, and JSON data into mobile/."""

from __future__ import annotations

from pathlib import Path
import shutil
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MOBILE = ROOT / "mobile"
M_ASSETS = MOBILE / "assets"

CHAR_SETS = {
    "soldier": ("Soldier 1", "soldier1"),
    "hitman": ("Hitman 1", "hitman1"),
    "man_blue": ("Man Blue", "manBlue"),
    "man_brown": ("Man Brown", "manBrown"),
    "man_old": ("Man Old", "manOld"),
    "robot": ("Robot 1", "robot1"),
    "survivor": ("Survivor 1", "survivor1"),
    "woman_green": ("Woman Green", "womanGreen"),
    "zombie": ("Zombie 1", "zoimbie1"),
}

TILES = {
    "floor_grass": "tile_01.png",
    "floor_grass_alt": "tile_02.png",
    "floor_grass_3": "tile_03.png",
    "floor_grass_4": "tile_04.png",
    "floor_dirt": "tile_05.png",
    "floor_dirt_alt": "tile_06.png",
    "floor_concrete": "tile_07.png",
    "floor_slate": "tile_09.png",
    "floor_checker": "tile_10.png",
    "floor_checker_alt": "tile_11.png",
    "floor_lab": "tile_12.png",
    "floor_terracotta": "tile_13.png",
    "floor_terracotta_alt": "tile_14.png",
    "floor_water": "tile_19.png",
    "floor_road": "tile_32.png",
    "floor_road_alt": "tile_39.png",
    "floor_wood": "tile_42.png",
    "floor_wood_alt": "tile_43.png",
    "floor_wood_3": "tile_44.png",
    "rug_orange": "tile_344.png",
    "rug_green": "tile_347.png",
    "window_v": "tile_435.png",
    "window_h": "tile_436.png",
    "crate": "tile_129.png",
    "crate_small": "tile_130.png",
    "barrel_explosive": "tile_198.png",
    "barrel_metal": "tile_317.png",
    "door_energy_h": "tile_436.png",
    "door_energy_v": "tile_435.png",
    "scorch": "tile_320.png",
    "bush": "tile_183.png",
    "bush_small": "tile_235.png",
    "plant": "tile_134.png",
    "rock": "tile_237.png",
    "debris_brick": "tile_289.png",
    "debris_wood": "tile_266.png",
    "debris_glass": "tile_264.png",
    "sofa_green": "tile_448.png",
    "sofa_dark": "tile_502.png",
    "chair_green": "tile_450.png",
    "chair_blue": "tile_451.png",
    "chair_orange": "tile_477.png",
    "table_wood": "tile_454.png",
    "table_round": "tile_506.png",
    "table_desk": "tile_483.png",
    "table_cloth": "tile_511.png",
    "kitchen_counter": "tile_321.png",
    "kitchen_sink": "tile_323.png",
    "kitchen_stove": "tile_324.png",
    "switch_off": "tile_317.png",
    "switch_on": "tile_316.png",
}


def copy_file(src: Path, dst: Path) -> None:
    if not src.exists():
        raise FileNotFoundError(f"Missing source asset: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def main() -> None:
    # 1. Data files (weapons, upgrades, all 17 levels)
    data_dst = M_ASSETS / "data"
    if data_dst.exists():
        shutil.rmtree(data_dst)
    shutil.copytree(ROOT / "data", data_dst)

    # 2. Top-down character sprites
    tds = ROOT / "assets" / "kenney" / "top-down-shooter" / "PNG"
    for key, (folder, prefix) in CHAR_SETS.items():
        for pose in ("gun", "hold", "machine", "reload", "silencer", "stand"):
            copy_file(tds / folder / f"{prefix}_{pose}.png", M_ASSETS / "sprites" / f"{key}_{pose}.png")

    # 3. Tiles & furniture sprites
    for key, fname in TILES.items():
        copy_file(tds / "Tiles" / fname, M_ASSETS / "tiles" / f"{key}.png")

    # 4. Muzzle flash & crosshair
    copy_file(
        ROOT / "assets" / "kenney" / "particle-pack" / "PNG (Transparent)" / "Rotated" / "muzzle_01_rotated.png",
        M_ASSETS / "sprites" / "muzzle.png",
    )
    copy_file(
        ROOT / "assets" / "kenney" / "crosshair-pack" / "PNG" / "Outline" / "crosshair-042.png",
        M_ASSETS / "controls" / "crosshair.png",
    )

    # 5. Kenney Mobile Controls (touch joysticks, buttons, icons, highlights)
    mc = ROOT / "assets" / "kenney" / "mobile-controls" / "Sprites"
    style_a = mc / "Style A" / "Large (2×)"
    hi_a = mc / "Highlights A" / "Large (2×)"
    icons = mc / "Icons" / "Large (2×)"

    for fname in (
        "joystick_circle_pad_a.png",
        "joystick_circle_pad_b.png",
        "joystick_circle_nub_a.png",
        "joystick_circle_nub_b.png",
        "button_circle.png",
        "button_hexagon.png",
        "button_square_wide.png",
    ):
        copy_file(style_a / fname, M_ASSETS / "controls" / fname)

    for fname in (
        "button_circle_highlight.png",
        "button_hexagon_highlight.png",
        "joystick_circle_pad_highlight.png",
    ):
        copy_file(hi_a / fname, M_ASSETS / "controls" / fname)

    for fname in (
        "icon_crosshair.png",
        "icon_fire.png",
        "icon_burst.png",
        "icon_arrow_rotate.png",
        "icon_jump.png",
        "icon_pause.png",
        "icon_cog.png",
        "icon_hand.png",
        "icon_arrow.png",
        "icon_play.png",
    ):
        copy_file(icons / fname, M_ASSETS / "controls" / fname)

    copy_file(
        ROOT / "assets" / "kenney" / "game-icons-expansion" / "PNG" / "White" / "2x" / "fightFist.png",
        M_ASSETS / "controls" / "icon_melee.png",
    )

    # 6. Kenney Fonts
    fonts_dir = ROOT / "assets" / "kenney" / "kenney-fonts" / "Fonts"
    copy_file(fonts_dir / "Kenney Future.ttf", M_ASSETS / "fonts" / "KenneyFuture.ttf")
    copy_file(fonts_dir / "Kenney Future Narrow.ttf", M_ASSETS / "fonts" / "KenneyFutureNarrow.ttf")

    # 7. Android launcher icons across all mipmap densities
    icon_src = ROOT / "assets" / "icon" / "call_of_fire.png"
    res_dir = MOBILE / "android" / "app" / "src" / "main" / "res"
    if icon_src.exists() and res_dir.exists():
        base_img = Image.open(icon_src).convert("RGBA")
        for density, px in (
            ("mipmap-mdpi", 48),
            ("mipmap-hdpi", 72),
            ("mipmap-xhdpi", 96),
            ("mipmap-xxhdpi", 144),
            ("mipmap-xxxhdpi", 192),
        ):
            d_dir = res_dir / density
            d_dir.mkdir(parents=True, exist_ok=True)
            base_img.resize((px, px), Image.Resampling.LANCZOS).save(d_dir / "ic_launcher.png")

    print("Synced all mobile assets, Kenney mobile-controls, fonts, data, and Android launcher icons.")


if __name__ == "__main__":
    main()
