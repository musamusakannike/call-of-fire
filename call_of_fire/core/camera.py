"""Smooth camera with aim lead, screen shake, and shared multiplayer zoom-to-fit."""

from __future__ import annotations

import math
import random
import pygame


class Camera:
    """2D camera supporting aim-lead, multi-target zoom-to-fit, and screen shake."""

    def __init__(self, view_w: int, view_h: int) -> None:
        self.view_w = view_w
        self.view_h = view_h
        self.x = 0.0
        self.y = 0.0
        self.zoom = 1.0
        self.target_zoom = 1.0
        self.shake_mag = 0.0
        self.shake_x = 0.0
        self.shake_y = 0.0

    def resize(self, view_w: int, view_h: int) -> None:
        self.view_w = max(1, view_w)
        self.view_h = max(1, view_h)

    def snap_to(self, x: float, y: float, zoom: float = 1.0) -> None:
        self.x = x
        self.y = y
        self.zoom = zoom
        self.target_zoom = zoom

    def add_shake(self, intensity: float, scale: float = 1.0) -> None:
        self.shake_mag = min(28.0, self.shake_mag + intensity * scale)

    def update(
        self,
        dt: float,
        targets: list[tuple[float, float]],
        aim_offset: tuple[float, float] = (0.0, 0.0),
        world_bounds: tuple[float, float] | None = None,
        reduced_motion: bool = False,
    ) -> None:
        if targets:
            xs = [t[0] for t in targets]
            ys = [t[1] for t in targets]
            cx = (min(xs) + max(xs)) * 0.5
            cy = (min(ys) + max(ys)) * 0.5

            if len(targets) == 1:
                lead = 0.35 if reduced_motion else 1.0
                tx = cx + aim_offset[0] * lead
                ty = cy + aim_offset[1] * lead
                self.target_zoom = 1.0
            else:
                tx, ty = cx, cy
                span_x = (max(xs) - min(xs)) + 420.0
                span_y = (max(ys) - min(ys)) + 320.0
                zx = self.view_w / max(span_x, 1.0)
                zy = self.view_h / max(span_y, 1.0)
                self.target_zoom = max(0.45, min(1.0, min(zx, zy)))

            lerp = 1.0 - math.exp(-7.5 * dt)
            self.x += (tx - self.x) * lerp
            self.y += (ty - self.y) * lerp
            self.zoom += (self.target_zoom - self.zoom) * (1.0 - math.exp(-5.0 * dt))

        if world_bounds is not None:
            bw, bh = world_bounds
            half_w = (self.view_w * 0.5) / max(self.zoom, 0.25)
            half_h = (self.view_h * 0.5) / max(self.zoom, 0.25)
            if bw > half_w * 2:
                self.x = max(half_w, min(bw - half_w, self.x))
            else:
                self.x = bw * 0.5
            if bh > half_h * 2:
                self.y = max(half_h, min(bh - half_h, self.y))
            else:
                self.y = bh * 0.5

        if self.shake_mag > 0.1 and not reduced_motion:
            angle = random.uniform(0.0, math.tau)
            self.shake_x = math.cos(angle) * self.shake_mag
            self.shake_y = math.sin(angle) * self.shake_mag
            self.shake_mag *= math.exp(-14.0 * dt)
        else:
            self.shake_mag = 0.0
            self.shake_x = 0.0
            self.shake_y = 0.0

    def world_to_screen(self, wx: float, wy: float) -> tuple[float, float]:
        sx = (wx - self.x) * self.zoom + self.view_w * 0.5 + self.shake_x
        sy = (wy - self.y) * self.zoom + self.view_h * 0.5 + self.shake_y
        return sx, sy

    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        wx = (sx - self.view_w * 0.5 - self.shake_x) / max(self.zoom, 0.01) + self.x
        wy = (sy - self.view_h * 0.5 - self.shake_y) / max(self.zoom, 0.01) + self.y
        return wx, wy

    def visible_world_rect(self, margin: float = 128.0) -> pygame.FRect:
        hw = (self.view_w * 0.5) / max(self.zoom, 0.01) + margin
        hh = (self.view_h * 0.5) / max(self.zoom, 0.01) + margin
        return pygame.FRect(self.x - hw, self.y - hh, hw * 2.0, hh * 2.0)
