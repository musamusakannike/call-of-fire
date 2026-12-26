"""AI perception: vision cones, strict line-of-sight (no wall tracking), hearing, and memory."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any


@dataclass
class SoundEvent:
    x: float
    y: float
    radius: float
    team: int
    kind: str  # gunshot, footstep, explosion
    ttl: float = 0.6


def angle_diff_deg(a: float, b: float) -> float:
    return (b - a + 180.0) % 360.0 - 180.0


def can_see_target(
    observer: Any,
    target: Any,
    level_map: Any,
    vision_range: float,
    fov_deg: float,
    closed_door_rects: list | None = None,
) -> bool:
    """Return True iff target is within range, vision cone (or very close), and unobstructed LOS."""
    dx = target.x - observer.x
    dy = target.y - observer.y
    dist = math.hypot(dx, dy)
    if dist > vision_range:
        return False

    # Close-quarters peripheral awareness (< 90 px) still requires LOS
    if dist > 90.0:
        ang = math.degrees(math.atan2(dy, dx))
        if abs(angle_diff_deg(observer.angle_deg, ang)) > fov_deg * 0.5:
            return False

    return level_map.has_line_of_sight(
        observer.x, observer.y, target.x, target.y, closed_door_rects
    )


def hear_nearest_sound(
    observer: Any,
    sounds: list[SoundEvent],
    hearing_range: float,
) -> SoundEvent | None:
    """Return the most salient recent hostile sound event within hearing range."""
    best: SoundEvent | None = None
    best_dist = 1e9
    for s in sounds:
        if s.team == observer.team:
            continue
        d = math.hypot(s.x - observer.x, s.y - observer.y)
        effective = min(hearing_range, s.radius)
        if d <= effective and d < best_dist:
            best_dist = d
            best = s
    return best
