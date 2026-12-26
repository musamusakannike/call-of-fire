"""Pooled visual juice: particles, tracers, shell casings, decals, explosions, damage numbers."""

from __future__ import annotations

from dataclasses import dataclass


class Particle:
    __slots__ = (
        "alive", "x", "y", "vx", "vy", "life", "max_life",
        "size", "color", "drag", "kind", "angle", "v_angle",
    )

    def __init__(self) -> None:
        self.alive = False
        self.x = 0.0
        self.y = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.life = 0.0
        self.max_life = 0.3
        self.size = 4.0
        self.color = (255, 200, 100)
        self.drag = 4.0
        self.kind = "spark"  # spark, smoke, shell, blood, explosion
        self.angle = 0.0
        self.v_angle = 0.0

    def reset(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        life: float,
        size: float,
        color: tuple[int, int, int],
        drag: float = 4.5,
        kind: str = "spark",
        angle: float = 0.0,
        v_angle: float = 0.0,
    ) -> None:
        self.alive = True
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = max(0.01, life)
        self.size = size
        self.color = color
        self.drag = drag
        self.kind = kind
        self.angle = angle
        self.v_angle = v_angle


@dataclass
class Tracer:
    x1: float
    y1: float
    x2: float
    y2: float
    color: tuple[int, int, int]
    life: float = 0.065
    max_life: float = 0.065
    width: int = 2


@dataclass
class Decal:
    kind: str  # scorch, blood, shell, crater
    x: float
    y: float
    angle: float = 0.0
    radius: float = 16.0
    color: tuple[int, int, int] = (40, 40, 40)


@dataclass
class FloatingNumber:
    x: float
    y: float
    vy: float
    text: str
    color: tuple[int, int, int]
    life: float = 0.65
    max_life: float = 0.65
