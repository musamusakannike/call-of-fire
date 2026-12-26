"""PyInstaller-safe resource resolution and cached asset loader."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import sys
import pygame


def get_base_dir() -> Path:
    """Return bundle root under PyInstaller or repository root from source."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent.parent


def resource_path(*parts: str) -> Path:
    """Resolve a relative asset or data path in both source and packaged builds."""
    return get_base_dir().joinpath(*parts)


class AssetManager:
    """Loads, pre-converts, scales, and caches Kenney sprites, tiles, and fonts."""

    # Character sprite sets in assets/kenney/top-down-shooter/PNG/
    CHARACTER_SETS = {
        "soldier": ("Soldier 1", "soldier1"),
        "hitman": ("Hitman 1", "hitman1"),
        "man_blue": ("Man Blue", "manBlue"),
        "man_brown": ("Man Brown", "manBrown"),
        "man_old": ("Man Old", "manOld"),
        "robot": ("Robot 1", "robot1"),
        "survivor": ("Survivor 1", "survivor1"),
        "woman_green": ("Woman Green", "womanGreen"),
        "zombie": ("Zombie 1", "zoimbie1"),  # Kenney filename spelling
    }

    # Verified tile filenames in assets/kenney/top-down-shooter/PNG/Tiles/
    TILE_MAP = {
        # Outdoor terrain
        "floor_grass": "tile_01.png",
        "floor_grass_alt": "tile_02.png",
        "floor_grass_3": "tile_03.png",
        "floor_grass_4": "tile_04.png",
        "floor_dirt": "tile_05.png",
        "floor_dirt_alt": "tile_06.png",
        "floor_water": "tile_19.png",
        "floor_road": "tile_32.png",
        "floor_road_alt": "tile_39.png",
        # Indoor rooms
        "floor_concrete": "tile_07.png",
        "floor_concrete_alt": "tile_08.png",
        "floor_slate": "tile_09.png",
        "floor_checker": "tile_10.png",
        "floor_checker_alt": "tile_11.png",
        "floor_lab": "tile_12.png",
        "floor_terracotta": "tile_13.png",
        "floor_terracotta_alt": "tile_14.png",
        "floor_wood": "tile_42.png",
        "floor_wood_alt": "tile_43.png",
        "floor_wood_3": "tile_44.png",
        "floor_wood_light": "tile_96.png",
        "rug_orange": "tile_344.png",
        "rug_green": "tile_347.png",
        # Walls & windows
        "wall_steel": "tile_342.png",
        "wall_steel_alt": "tile_367.png",
        "wall_brick": "tile_171.png",
        "wall_bunker": "tile_180.png",
        "wall_pillar": "tile_368.png",
        "window_v": "tile_435.png",
        "window_h": "tile_436.png",
        # Cover, furniture & interactive props
        "crate": "tile_129.png",
        "crate_small": "tile_130.png",
        "crate_angled": "tile_156.png",
        "barrel_explosive": "tile_198.png",
        "barrel_metal": "tile_317.png",
        "door_h": "tile_468.png",
        "door_v": "tile_441.png",
        "door_energy_h": "tile_436.png",
        "door_energy_v": "tile_435.png",
        "scorch": "tile_320.png",
        "bush": "tile_183.png",
        "bush_autumn": "tile_185.png",
        "bush_small": "tile_235.png",
        "plant": "tile_134.png",
        "plant_small": "tile_210.png",
        "rock": "tile_237.png",
        "debris_brick": "tile_289.png",
        "debris_wood": "tile_266.png",
        "debris_glass": "tile_264.png",
        "sofa_green": "tile_448.png",
        "sofa_dark": "tile_502.png",
        "chair_green": "tile_450.png",
        "chair_blue": "tile_451.png",
        "chair_orange": "tile_477.png",
        "chair_dark": "tile_505.png",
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

    def __init__(self) -> None:
        self._images: dict[tuple[str, tuple[int, int] | None], pygame.Surface] = {}
        self._rot_cache: dict[tuple[int, int, int], pygame.Surface] = {}
        self._fonts: dict[tuple[str, int], pygame.font.Font] = {}
        self._max_rot_cache = 4096

    def load_image(
        self, rel_path: str, size: tuple[int, int] | None = None
    ) -> pygame.Surface:
        key = (rel_path, size)
        surf = self._images.get(key)
        if surf is not None:
            return surf

        full = resource_path(rel_path)
        if not full.exists():
            # Should never happen with verified paths; create bright error surface if missing
            s = pygame.Surface(size or (32, 32), pygame.SRCALPHA)
            s.fill((255, 0, 255, 255))
            self._images[key] = s
            return s

        loaded = pygame.image.load(str(full))
        if pygame.display.get_surface() is not None:
            loaded = loaded.convert_alpha()
        if size is not None and loaded.get_size() != size:
            loaded = pygame.transform.smoothscale(loaded, size)
        self._images[key] = loaded
        return loaded

    def get_tile(self, tile_key: str, size: int = 64) -> pygame.Surface:
        fname = self.TILE_MAP.get(tile_key, "tile_07.png")
        return self.load_image(
            f"assets/kenney/top-down-shooter/PNG/Tiles/{fname}", (size, size)
        )

    def get_tile_by_num(self, num: int, size: int = 64) -> pygame.Surface:
        fname = f"tile_{num:02d}.png" if num < 100 else f"tile_{num:03d}.png"
        return self.load_image(
            f"assets/kenney/top-down-shooter/PNG/Tiles/{fname}", (size, size)
        )

    def get_character(
        self, char_key: str, pose: str = "gun", scale: float = 1.0
    ) -> pygame.Surface:
        folder, prefix = self.CHARACTER_SETS.get(char_key, self.CHARACTER_SETS["soldier"])
        valid_poses = ("gun", "hold", "machine", "reload", "silencer", "stand")
        if pose not in valid_poses:
            pose = "gun"
        rel = f"assets/kenney/top-down-shooter/PNG/{folder}/{prefix}_{pose}.png"
        base = self.load_image(rel)
        if abs(scale - 1.0) > 0.01:
            w = max(8, int(base.get_width() * scale))
            h = max(8, int(base.get_height() * scale))
            return self.load_image(rel, (w, h))
        return base

    def get_rotated(
        self, surface: pygame.Surface, angle_deg: float, alpha: int = 255
    ) -> pygame.Surface:
        """Return a quantized (3-degree) cached rotated surface."""
        q_angle = int(round(angle_deg / 3.0) * 3) % 360
        q_alpha = max(0, min(255, (alpha // 16) * 16 if alpha < 255 else 255))
        key = (id(surface), q_angle, q_alpha)
        cached = self._rot_cache.get(key)
        if cached is not None:
            return cached
        if len(self._rot_cache) >= self._max_rot_cache:
            # Evict oldest quarter
            for k in list(self._rot_cache.keys())[: self._max_rot_cache // 4]:
                del self._rot_cache[k]
        rot = pygame.transform.rotate(surface, -q_angle)
        if q_alpha < 255:
            rot = rot.copy()
            rot.set_alpha(q_alpha)
        self._rot_cache[key] = rot
        return rot

    def get_crosshair(self, index: int = 42, size: int = 36) -> pygame.Surface:
        return self.load_image(
            f"assets/kenney/crosshair-pack/PNG/Outline/crosshair-{index:03d}.png",
            (size, size),
        )

    def get_muzzle(self, variant: int = 1, size: int = 44) -> pygame.Surface:
        idx = (variant % 5) + 1
        return self.load_image(
            f"assets/kenney/particle-pack/PNG (Transparent)/Rotated/muzzle_{idx:02d}_rotated.png",
            (size, size),
        )

    def get_explosion_frame(self, frame: int, size: int = 96) -> pygame.Surface:
        idx = max(0, min(8, frame))
        return self.load_image(
            f"assets/kenney/smoke-particles/PNG/Explosion/explosion{idx:02d}.png",
            (size, size),
        )

    def get_flash_frame(self, frame: int, size: int = 64) -> pygame.Surface:
        idx = max(0, min(8, frame))
        return self.load_image(
            f"assets/kenney/smoke-particles/PNG/Flash/flash{idx:02d}.png",
            (size, size),
        )

    def get_smoke_frame(self, frame: int, size: int = 48) -> pygame.Surface:
        idx = max(0, min(24, frame))
        return self.load_image(
            f"assets/kenney/smoke-particles/PNG/White puff/whitePuff{idx:02d}.png",
            (size, size),
        )

    def get_icon(self, name: str, size: int = 28) -> pygame.Surface:
        return self.load_image(
            f"assets/kenney/game-icons/PNG/White/1x/{name}.png",
            (size, size),
        )

    def get_font(self, size: int, style: str = "narrow") -> pygame.font.Font:
        size = max(10, int(size))
        key = (style, size)
        f = self._fonts.get(key)
        if f is not None:
            return f
        if style == "title":
            font_file = resource_path("assets/kenney/kenney-fonts/Fonts/Kenney Future.ttf")
        elif style == "mono":
            font_file = resource_path("assets/kenney/kenney-fonts/Fonts/Kenney Future Narrow.ttf")
        else:
            font_file = resource_path("assets/kenney/kenney-fonts/Fonts/Kenney Future Narrow.ttf")

        if font_file.exists():
            f = pygame.font.Font(str(font_file), size)
        else:
            f = pygame.font.SysFont("dejavusans", size)
        self._fonts[key] = f
        return f
