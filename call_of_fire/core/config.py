"""Global constants, palettes, and configuration defaults for CALL OF FIRE."""

from __future__ import annotations

GAME_TITLE = "CALL OF FIRE"
APP_ID = "CallOfFire"
SAVE_VERSION = 1

FIXED_DT = 1.0 / 60.0
MAX_FRAME_DT = 0.05
TILE_SIZE = 64

DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
MIN_WIDTH = 1280
MIN_HEIGHT = 720

# Color-blind-safe Okabe-Ito inspired team colors + distinct shapes
TEAM_STYLES = {
    0: {"name": "ALPHA", "color": (56, 182, 255), "shape": "circle"},     # Sky blue
    1: {"name": "BRAVO", "color": (255, 145, 56), "shape": "diamond"},    # Orange
    2: {"name": "CHARLIE", "color": (0, 200, 150), "shape": "triangle"},  # Teal-green
    3: {"name": "DELTA", "color": (220, 110, 210), "shape": "square"},    # Magenta
    99: {"name": "HOSTILE", "color": (235, 70, 75), "shape": "diamond"},  # Red
}

DIFFICULTIES = ("Easy", "Normal", "Hard", "Nightmare")

# UI Theme Palette (Dark Tactical Sci-Fi)
UI_BG = (14, 18, 26)
UI_PANEL = (22, 29, 42)
UI_PANEL_ALT = (30, 40, 58)
UI_BORDER = (62, 86, 118)
UI_ACCENT = (255, 138, 42)       # Fire orange
UI_ACCENT_BRIGHT = (255, 186, 73)
UI_CYAN = (56, 200, 245)
UI_DANGER = (235, 68, 76)
UI_SUCCESS = (62, 214, 140)
UI_TEXT = (236, 242, 248)
UI_TEXT_DIM = (150, 166, 188)

DEFAULT_SETTINGS = {
    "master_volume": 0.8,
    "music_volume": 0.6,
    "sfx_volume": 0.85,
    "fullscreen": False,
    "resolution": [1280, 720],
    "difficulty": "Normal",
    "screen_shake": 1.0,
    "hit_flashes": True,
    "damage_numbers": True,
    "reduced_motion": False,
    "text_scale": 1.0,
    "colorblind_markers": True,
    "split_screen_2p": False,
    "aim_assist_kb": True,
}
