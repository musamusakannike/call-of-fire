"""Pooled Projectile and Grenade entities."""

from __future__ import annotations

from dataclasses import dataclass
import math


class Projectile:
    """Reusable bullet or rocket projectile managed by ObjectPool."""

    __slots__ = (
        "alive",
        "x",
        "y",
        "prev_x",
        "prev_y",
        "vx",
        "vy",
        "damage",
        "knockback",
        "owner_id",
        "team",
        "color",
        "explosive",
        "blast_radius",
        "remaining_dist",
        "radius",
    )

    def __init__(self) -> None:
        self.alive = False
        self.x = 0.0
        self.y = 0.0
        self.prev_x = 0.0
        self.prev_y = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.damage = 10.0
        self.knockback = 50.0
        self.owner_id = ""
        self.team = 0
        self.color = (255, 220, 120)
        self.explosive = False
        self.blast_radius = 0.0
        self.remaining_dist = 0.0
        self.radius = 4.0

    def reset(
        self,
        x: float,
        y: float,
        angle_rad: float,
        speed: float,
        damage: float,
        knockback: float,
        owner_id: str,
        team: int,
        color: tuple[int, int, int],
        max_range: float,
        explosive: bool = False,
        blast_radius: float = 0.0,
    ) -> None:
        self.alive = True
        self.x = x
        self.y = y
        self.prev_x = x
        self.prev_y = y
        self.vx = math.cos(angle_rad) * speed
        self.vy = math.sin(angle_rad) * speed
        self.damage = damage
        self.knockback = knockback
        self.owner_id = owner_id
        self.team = team
        self.color = color
        self.explosive = explosive
        self.blast_radius = blast_radius
        self.remaining_dist = max_range
        self.radius = 6.5 if explosive else 3.5


@dataclass
class Grenade:
    x: float
    y: float
    vx: float
    vy: float
    owner_id: str
    team: int
    fuse: float = 1.35
    blast_radius: float = 145.0
    damage: float = 120.0
    alive: bool = True
