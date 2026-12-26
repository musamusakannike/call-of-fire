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
        # '#' = solid opaque wall
        # '|' / '-' = glass window (blocks movement, transparent to LOS & bullets)
        # 'W' = water (blocks movement, transparent to LOS & bullets)
        # 'G' = lush outdoor grass, 'D' = dirt path, 'R' = road/asphalt
        # '=' = warm wood planks (house interior), 'T' = checkered tile (kitchen/hall)
        # 'C' = terracotta tile, 'L' = lab tile, '.' / ',' = theme default floor
        self.grid: list[list[str]] = [list(r) for r in grid_rows]
        self.solid_mask: list[list[bool]] = [
            [ch in ("#", "W", "|", "-") for ch in row] for row in self.grid
        ]
        self.opaque_mask: list[list[bool]] = [
            [ch == "#" for ch in row] for row in self.grid
        ]
        self.decor_data: list[dict[str, Any]] = list(data.get("decor", []))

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
        """Pre-render multi-terrain floors, seamless architectural walls, windows, and decor."""
        surf = pygame.Surface((self.width, self.height))
        if pygame.display.get_surface() is not None:
            surf = surf.convert()

        ts = self.tile_size
        grass_tiles = [
            assets.get_tile("floor_grass", ts),
            assets.get_tile("floor_grass_alt", ts),
            assets.get_tile("floor_grass_3", ts),
            assets.get_tile("floor_grass_4", ts),
        ]
        dirt_tiles = [assets.get_tile("floor_dirt", ts), assets.get_tile("floor_dirt_alt", ts)]
        wood_tiles = [
            assets.get_tile("floor_wood", ts),
            assets.get_tile("floor_wood_alt", ts),
            assets.get_tile("floor_wood_3", ts),
        ]
        checker_tiles = [assets.get_tile("floor_checker", ts), assets.get_tile("floor_checker_alt", ts)]
        terra_tiles = [assets.get_tile("floor_terracotta", ts), assets.get_tile("floor_terracotta_alt", ts)]
        road_tiles = [assets.get_tile("floor_road", ts), assets.get_tile("floor_road_alt", ts)]
        lab_tile = assets.get_tile("floor_lab", ts)
        slate_tile = assets.get_tile("floor_slate", ts)
        water_tile = assets.get_tile("floor_water", ts)
        win_v = assets.get_tile("window_v", ts)
        win_h = assets.get_tile("window_h", ts)

        # Theme default floor (for '.' and ',') and wall trim palette
        theme_defaults = {
            "house": (wood_tiles, checker_tiles, (226, 108, 30), (68, 72, 78)),
            "outpost": (grass_tiles, dirt_tiles, (186, 126, 68), (64, 68, 74)),
            "urban": (road_tiles, wood_tiles, (226, 108, 30), (62, 66, 72)),
            "industrial": (wood_tiles, terra_tiles, (226, 108, 30), (66, 70, 76)),
            "lab": (checker_tiles, [lab_tile, slate_tile], (115, 165, 190), (54, 62, 72)),
            "foundry": (terra_tiles, road_tiles, (215, 92, 36), (56, 58, 64)),
        }
        def_f1, def_f2, trim_col, wall_top = theme_defaults.get(
            self.theme, theme_defaults["house"]
        )

        # Pass 1: Draw all floor tiles (also beneath windows & walls for clean edges)
        for r in range(self.rows):
            for c in range(self.cols):
                ch = self.grid[r][c]
                pos = (c * ts, r * ts)
                h = (r * 31 + c * 17) & 0xFF
                if ch == "G":
                    surf.blit(grass_tiles[h % len(grass_tiles)], pos)
                elif ch == "D":
                    surf.blit(dirt_tiles[h % len(dirt_tiles)], pos)
                elif ch == "=":
                    surf.blit(wood_tiles[h % len(wood_tiles)], pos)
                elif ch == "T":
                    surf.blit(checker_tiles[h % len(checker_tiles)], pos)
                elif ch == "C":
                    surf.blit(terra_tiles[h % len(terra_tiles)], pos)
                elif ch == "R":
                    surf.blit(road_tiles[h % len(road_tiles)], pos)
                elif ch == "L":
                    surf.blit(lab_tile, pos)
                elif ch == "W":
                    surf.blit(water_tile, pos)
                elif ch == ",":
                    surf.blit(def_f2[h % len(def_f2)], pos)
                elif ch in ("|", "-"):
                    # Put interior wood/grass beneath window frame
                    surf.blit(wood_tiles[0], pos)
                    surf.blit(win_v if ch == "|" else win_h, pos)
                else:
                    surf.blit(def_f1[h % len(def_f1)], pos)

        # Pass 2: Seamless connected architectural walls (matches Kenney sample house look!)
        outline_col = (34, 30, 32)
        trim_w = max(8, ts // 8)
        for r in range(self.rows):
            for c in range(self.cols):
                if self.grid[r][c] != "#":
                    continue
                x, y = c * ts, r * ts
                n_w = self.is_opaque_tile(c, r - 1) if r > 0 else True
                s_w = self.is_opaque_tile(c, r + 1) if r < self.rows - 1 else True
                w_w = self.is_opaque_tile(c - 1, r) if c > 0 else True
                e_w = self.is_opaque_tile(c + 1, r) if c < self.cols - 1 else True

                # Fill wall cap
                pygame.draw.rect(surf, wall_top, (x, y, ts, ts))
                # Draw colored trim along every exposed face (non-wall neighbor)
                if not n_w:
                    pygame.draw.rect(surf, trim_col, (x, y, ts, trim_w))
                    pygame.draw.line(surf, outline_col, (x, y), (x + ts, y), 2)
                if not s_w:
                    pygame.draw.rect(surf, trim_col, (x, y + ts - trim_w, ts, trim_w))
                    pygame.draw.line(surf, outline_col, (x, y + ts - 1), (x + ts, y + ts - 1), 2)
                if not w_w:
                    pygame.draw.rect(surf, trim_col, (x, y, trim_w, ts))
                    pygame.draw.line(surf, outline_col, (x, y), (x, y + ts), 2)
                if not e_w:
                    pygame.draw.rect(surf, trim_col, (x + ts - trim_w, y, trim_w, ts))
                    pygame.draw.line(surf, outline_col, (x + ts - 1, y), (x + ts - 1, y + ts), 2)

                # Fill inner corner pips where two adjacent orthogonal neighbors are walls
                # but the diagonal neighbor is open (clean architectural miters)
                if n_w and w_w and r > 0 and c > 0 and not self.is_opaque_tile(c - 1, r - 1):
                    pygame.draw.rect(surf, trim_col, (x, y, trim_w, trim_w))
                if n_w and e_w and r > 0 and c < self.cols - 1 and not self.is_opaque_tile(c + 1, r - 1):
                    pygame.draw.rect(surf, trim_col, (x + ts - trim_w, y, trim_w, trim_w))
                if s_w and w_w and r < self.rows - 1 and c > 0 and not self.is_opaque_tile(c - 1, r + 1):
                    pygame.draw.rect(surf, trim_col, (x, y + ts - trim_w, trim_w, trim_w))
                if s_w and e_w and r < self.rows - 1 and c < self.cols - 1 and not self.is_opaque_tile(c + 1, r + 1):
                    pygame.draw.rect(surf, trim_col, (x + ts - trim_w, y + ts - trim_w, trim_w, trim_w))

        # Pass 3: Soft wall drop shadows on floor tiles below/right of walls
        shadow_s = pygame.Surface((ts, 12), pygame.SRCALPHA)
        shadow_s.fill((0, 0, 0, 62))
        shadow_e = pygame.Surface((10, ts), pygame.SRCALPHA)
        shadow_e.fill((0, 0, 0, 42))
        for r in range(self.rows):
            for c in range(self.cols):
                if self.grid[r][c] == "#":
                    if r + 1 < self.rows and self.grid[r + 1][c] != "#":
                        surf.blit(shadow_s, (c * ts, (r + 1) * ts))
                    if c + 1 < self.cols and self.grid[r][c + 1] != "#":
                        surf.blit(shadow_e, ((c + 1) * ts, r * ts))

        # Pass 4: Non-blocking ground decor (rugs, debris, foliage accents)
        for dec in self.decor_data:
            tk = dec.get("tile", "rug_orange")
            sz = int(dec.get("size", ts))
            ang = float(dec.get("angle", 0.0))
            spr = assets.get_tile(tk, sz)
            if abs(ang) > 0.5:
                spr = pygame.transform.rotate(spr, -ang)
            wx = int((float(dec["col"]) + 0.5) * ts)
            wy = int((float(dec["row"]) + 0.5) * ts)
            surf.blit(spr, (wx - spr.get_width() // 2, wy - spr.get_height() // 2))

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
