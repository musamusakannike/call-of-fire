"""Interactive world props: destructible cover, shiftable furniture, barrels, doors, switches, pickups, traps."""

from __future__ import annotations

from dataclasses import dataclass

# Default metadata per prop kind: (tile_key, w, h, hp, solid, pushable, mass, destructible)
PROP_DEFAULTS: dict[str, tuple[str, float, float, float, bool, bool, float, bool]] = {
    "crate": ("crate", 52.0, 52.0, 90.0, True, True, 1.3, True),
    "crate_small": ("crate_small", 42.0, 42.0, 65.0, True, True, 0.85, True),
    "barrel": ("barrel_explosive", 46.0, 46.0, 45.0, True, True, 1.15, True),
    "barrel_metal": ("barrel_metal", 46.0, 46.0, 120.0, True, True, 1.5, True),
    "table": ("table_wood", 62.0, 56.0, 100.0, True, True, 1.4, True),
    "table_round": ("table_round", 54.0, 54.0, 90.0, True, True, 1.2, True),
    "table_cloth": ("table_cloth", 62.0, 56.0, 90.0, True, True, 1.3, True),
    "desk": ("table_desk", 62.0, 56.0, 110.0, True, True, 1.6, True),
    "sofa": ("sofa_green", 64.0, 50.0, 130.0, True, True, 1.9, True),
    "sofa_dark": ("sofa_dark", 64.0, 50.0, 130.0, True, True, 1.9, True),
    "chair": ("chair_green", 44.0, 44.0, 55.0, True, True, 0.7, True),
    "chair_blue": ("chair_blue", 44.0, 44.0, 55.0, True, True, 0.7, True),
    "chair_orange": ("chair_orange", 44.0, 44.0, 55.0, True, True, 0.7, True),
    "plant": ("plant", 44.0, 44.0, 40.0, True, True, 0.65, True),
    "kitchen_counter": ("kitchen_counter", 60.0, 58.0, 9999.0, True, False, 10.0, False),
    "kitchen_sink": ("kitchen_sink", 60.0, 58.0, 9999.0, True, False, 10.0, False),
    "kitchen_stove": ("kitchen_stove", 60.0, 58.0, 9999.0, True, False, 10.0, False),
    "bush": ("bush", 62.0, 62.0, 9999.0, False, False, 10.0, False),
    "bush_small": ("bush_small", 46.0, 46.0, 9999.0, False, False, 10.0, False),
    "rock": ("rock", 48.0, 48.0, 9999.0, True, False, 10.0, False),
    "door": ("door_energy_h", 58.0, 58.0, 9999.0, True, False, 10.0, False),
    "switch": ("switch_off", 42.0, 42.0, 9999.0, False, False, 10.0, False),
    "trap": ("trap", 44.0, 44.0, 9999.0, False, False, 10.0, False),
}


@dataclass
class Prop:
    prop_id: str
    kind: str
    x: float
    y: float
    w: float = 54.0
    h: float = 54.0
    hp: float = 80.0
    max_hp: float = 80.0
    alive: bool = True
    solid: bool = True
    pushable: bool = False
    mass: float = 1.0
    destructible: bool = True
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    tile_key: str = "crate"
    is_open: bool = False
    locked_by: str = ""        # switch_id that unlocks/opens this door
    target_id: str = ""        # for switch: door_id it controls
    orientation: str = "h"     # h or v for doors
    hit_flash: float = 0.0
    cooldown: float = 0.0      # for traps
    pressed: bool = False      # for echo/player pressure switches


@dataclass
class Pickup:
    kind: str  # medkit, ammo, grenade, overclock, weapon_smg, weapon_shotgun, weapon_rifle, weapon_rocket
    x: float
    y: float
    value: float = 35.0
    alive: bool = True
    bob_phase: float = 0.0


@dataclass
class EscortVIP:
    x: float
    y: float
    hp: float = 220.0
    max_hp: float = 220.0
    radius: float = 18.0
    speed: float = 145.0
    waypoints: list[tuple[float, float]] | None = None
    wp_index: int = 0
    alive: bool = True
    reached_goal: bool = False
    hit_flash: float = 0.0
