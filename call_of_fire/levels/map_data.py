"""JSON level loader, tile renderer, collision solver, LOS raycast, and level validator."""

from __future__ import annotations

from collections import deque
import json
import math
from pathlib import Path
from typing import Any
import pygame

from call_of_fire.core.config import TILE_SIZE
from call_of_fire.core.resources import AssetManager, resource_path


class LevelMap:
    """Data-driven tile map with pre-rendered floor/wall surface, collisions, and LOS."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.raw = data
        self.id: str = data.get("id", "unknown")
        self.name: str = data.get("name", "Untitled Arena")
        self.act: int = int(data.get("act", 0))
        self.level_index: int = int(data.get("level_index", 0))
        self.objective: str = data.get("objective", "eliminate")
        self.theme: str = data.get("theme", "industrial")
        self.music: str = data.get("music", "calm")
        self.combat_music: str = data.get("combat_music", "combat")
        self.dialogue: list[dict[str, str]] = list(data.get("dialogue", []))
        self.par_time: float = float(data.get("par_time", 90.0))
        self.hold_duration: float = float(data.get("hold_duration", 30.0))

        grid_rows: list[str] = data["grid"]
        self.rows = len(grid_rows)
        self.cols = len(grid_rows[0]) if self.rows else 0
        self.tile_size = TILE_SIZE
        self.width = self.cols * self.tile_size
        self.height = self.rows * self.tile_size

        # Tile codes:
        # '#' = solid wall, '.' = floor, ',' = alt floor, 'W' = water (blocks movement, bullets pass)
        self.grid: list[list[str]] = [list(r) for r in grid_rows]
        self.solid_mask: list[list[bool]] = [
            [ch in ("#", "W") for ch in row] for row in self.grid
        ]
        self.opaque_mask: list[list[bool]] = [
            [ch == "#" for ch in row] for row in self.grid
        ]

        self.player_spawns: list[tuple[float, float]] = [
            self._tile_to_world(p[0], p[1]) for p in data.get("player_spawns", [[2, 2]])
        ]
        self.enemy_spawns: list[dict[str, Any]] = list(data.get("enemies", []))
        self.props_data: list[dict[str, Any]] = list(data.get("props", []))
        self.pickups_data: list[dict[str, Any]] = list(data.get("pickups", []))
        self.checkpoints: list[tuple[float, float]] = [
            self._tile_to_world(p[0], p[1]) for p in data.get("checkpoints", [])
        ]
        self.goal_zone: tuple[float, float, float] | None = None
        if "goal_zone" in data and data["goal_zone"]:
            gz = data["goal_zone"]
            wx, wy = self._tile_to_world(gz[0], gz[1])
            self.goal_zone = (wx, wy, float(gz[2]) if len(gz) > 2 else 84.0)

        self.vip_data: dict[str, Any] | None = data.get("vip")
        self.boss_data: dict[str, Any] | None = data.get("boss")
        self.arena_events_enabled: bool = bool(data.get("arena_events", True))
        self.echo_interval: float = float(data.get("echo_interval", 22.0))

        self.surface: pygame.Surface | None = None

    def _tile_to_world(self, col: float, row: float) -> tuple[float, float]:
        return ((col + 0.5) * self.tile_size, (row + 0.5) * self.tile_size)

    def world_to_tile(self, wx: float, wy: float) -> tuple[int, int]:
        return (int(wx // self.tile_size), int(wy // self.tile_size))

    def in_bounds(self, col: int, row: int) -> bool:
        return 0 <= col < self.cols and 0 <= row < self.rows

    def is_solid_tile(self, col: int, row: int) -> bool:
        if not self.in_bounds(col, row):
            return True
        return self.solid_mask[row][col]

    def is_opaque_tile(self, col: int, row: int) -> bool:
        if not self.in_bounds(col, row):
            return True
        return self.opaque_mask[row][col]

    def build_surface(self, assets: AssetManager) -> pygame.Surface:
        """Pre-render static floor and wall tiles onto a single surface for 60+ FPS."""
        surf = pygame.Surface((self.width, self.height))
        if pygame.display.get_surface() is not None:
            surf = surf.convert()

        theme_tiles = {
            "industrial": ("floor_concrete", "floor_concrete_alt", "wall_steel", "wall_steel_alt"),
            "outpost": ("floor_dirt", "floor_grass", "wall_bunker", "wall_brick"),
            "lab": ("floor_lab", "floor_slate", "wall_steel", "wall_pillar"),
            "urban": ("floor_road", "floor_concrete", "wall_brick", "wall_steel"),
            "foundry": ("floor_terracotta", "floor_slate", "wall_brick", "wall_pillar"),
        }
        f1_k, f2_k, w1_k, w2_k = theme_tiles.get(self.theme, theme_tiles["industrial"])
        f1 = assets.get_tile(f1_k, self.tile_size)
        f2 = assets.get_tile(f2_k, self.tile_size)
        w1 = assets.get_tile(w1_k, self.tile_size)
        w2 = assets.get_tile(w2_k, self.tile_size)
        water = assets.get_tile("floor_water", self.tile_size)
        wood = assets.get_tile("floor_wood", self.tile_size)

        ts = self.tile_size
        for r in range(self.rows):
            for c in range(self.cols):
                ch = self.grid[r][c]
                pos = (c * ts, r * ts)
                if ch == "#":
                    tile = w2 if ((r + c) % 5 == 0) else w1
                    surf.blit(tile, pos)
                elif ch == "W":
                    surf.blit(water, pos)
                elif ch == "=":
                    surf.blit(wood, pos)
                elif ch == ",":
                    surf.blit(f2, pos)
                else:
                    tile = f2 if ((r * 7 + c * 13) % 9 == 0) else f1
                    surf.blit(tile, pos)

        # Subtle tactical grid lines + wall drop shadows
        shadow = pygame.Surface((ts, 10), pygame.SRCALPHA)
        shadow.fill((0, 0, 0, 75))
        for r in range(self.rows - 1):
            for c in range(self.cols):
                if self.grid[r][c] == "#" and self.grid[r + 1][c] != "#":
                    surf.blit(shadow, (c * ts, (r + 1) * ts))

        self.surface = surf
        return surf

    def resolve_circle(
        self, x: float, y: float, radius: float, extra_rects: list[pygame.FRect] | None = None
    ) -> tuple[float, float, bool]:
        """Push circle out of solid tiles and solid props. Returns (nx, ny, hit_wall)."""
        ts = self.tile_size
        hit = False
        min_c = max(0, int((x - radius) // ts) - 1)
        max_c = min(self.cols - 1, int((x + radius) // ts) + 1)
        min_r = max(0, int((y - radius) // ts) - 1)
        max_r = min(self.rows - 1, int((y + radius) // ts) + 1)

        for r in range(min_r, max_r + 1):
            for c in range(min_c, max_c + 1):
                if not self.solid_mask[r][c]:
                    continue
                rx, ry = c * ts, r * ts
                cx = max(rx, min(x, rx + ts))
                cy = max(ry, min(y, ry + ts))
                dx = x - cx
                dy = y - cy
                d2 = dx * dx + dy * dy
                if d2 < radius * radius:
                    hit = True
                    if d2 > 1e-6:
                        d = math.sqrt(d2)
                        push = radius - d
                        x += (dx / d) * push
                        y += (dy / d) * push
                    else:
                        # Center inside tile: push out along smallest overlap
                        x += radius

        if extra_rects:
            for rect in extra_rects:
                cx = max(rect.left, min(x, rect.right))
                cy = max(rect.top, min(y, rect.bottom))
                dx = x - cx
                dy = y - cy
                d2 = dx * dx + dy * dy
                if d2 < radius * radius:
                    hit = True
                    if d2 > 1e-6:
                        d = math.sqrt(d2)
                        push = radius - d
                        x += (dx / d) * push
                        y += (dy / d) * push
                    else:
                        x += radius

        x = max(radius, min(self.width - radius, x))
        y = max(radius, min(self.height - radius, y))
        return x, y, hit

    def has_line_of_sight(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        closed_door_rects: list[pygame.FRect] | None = None,
    ) -> bool:
        """Fast grid raycast checking opaque wall tiles and closed doors."""
        dx = x2 - x1
        dy = y2 - y1
        dist = math.hypot(dx, dy)
        if dist < 1.0:
            return True
        steps = max(2, int(dist / 16.0))
        inv = 1.0 / steps
        for i in range(1, steps):
            t = i * inv
            px = x1 + dx * t
            py = y1 + dy * t
            col, row = self.world_to_tile(px, py)
            if self.is_opaque_tile(col, row):
                return False
            if closed_door_rects:
                for rect in closed_door_rects:
                    if rect.collidepoint(px, py):
                        return False
        return True

    def validate_completable(self) -> list[str]:
        """Verify spawns are walkable and all key points are reachable via BFS."""
        errors: list[str] = []
        if self.rows < 5 or self.cols < 5:
            errors.append("Map too small")
            return errors
        if not self.player_spawns:
            errors.append("No player spawns")
            return errors

        start = self.world_to_tile(*self.player_spawns[0])
        if self.is_solid_tile(*start):
            errors.append(f"Player spawn {start} is inside solid tile")
            return errors

        # BFS flood fill from P1 spawn
        visited: set[tuple[int, int]] = {start}
        q = deque([start])
        while q:
            c, r = q.popleft()
            for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nc, nr = c + dc, r + dr
                if (nc, nr) not in visited and not self.is_solid_tile(nc, nr):
                    visited.add((nc, nr))
                    q.append((nc, nr))

        for i, sp in enumerate(self.player_spawns):
            t = self.world_to_tile(*sp)
            if t not in visited:
                errors.append(f"Player spawn {i} at {t} unreachable")
        for i, esp in enumerate(self.enemy_spawns):
            t = (int(esp["col"]), int(esp["row"]))
            if t not in visited:
                errors.append(f"Enemy spawn {i} at {t} unreachable")
        if self.goal_zone:
            gt = self.world_to_tile(self.goal_zone[0], self.goal_zone[1])
            if gt not in visited:
                errors.append(f"Goal zone at {gt} unreachable")
        if self.boss_data:
            bt = (int(self.boss_data["col"]), int(self.boss_data["row"]))
            if bt not in visited:
                errors.append(f"Boss spawn at {bt} unreachable")
        for i, pr in enumerate(self.props_data):
            pt = (int(pr["col"]), int(pr["row"]))
            if self.is_solid_tile(*pt):
                errors.append(f"Prop {i} ({pr.get('kind')}) at {pt} is inside solid tile")
        for i, pk in enumerate(self.pickups_data):
            pt = (int(pk["col"]), int(pk["row"]))
            if pt not in visited:
                errors.append(f"Pickup {i} ({pk.get('kind')}) at {pt} unreachable")
        return errors


def load_level(rel_path: str | Path) -> LevelMap:
    path = Path(rel_path)
    if not path.is_absolute():
        path = resource_path(str(path))
    data = json.loads(path.read_text(encoding="utf-8"))
    return LevelMap(data)
