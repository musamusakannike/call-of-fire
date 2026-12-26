"""Interactive world props: destructible cover, explosive barrels, doors, switches, pickups, traps."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Prop:
    prop_id: str
    kind: str  # crate, barrel, door, switch, trap, turret_pad
    x: float
    y: float
    w: float = 54.0
    h: float = 54.0
    hp: float = 80.0
    max_hp: float = 80.0
    alive: bool = True
    solid: bool = True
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
