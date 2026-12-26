"""A* grid pathfinding with line-of-sight path smoothing."""

from __future__ import annotations

import heapq
import math
from typing import Any


def astar_path(
    level_map: Any,
    start_world: tuple[float, float],
    goal_world: tuple[float, float],
    max_expansions: int = 600,
) -> list[tuple[float, float]]:
    """Compute smoothed world-space waypoints from start_world to goal_world using A*."""
    sc, sr = level_map.world_to_tile(*start_world)
    gc, gr = level_map.world_to_tile(*goal_world)

    if not level_map.in_bounds(gc, gr) or level_map.is_solid_tile(gc, gr):
        # Snap goal to nearest walkable neighbor
        best = None
        for dc in (-1, 0, 1):
            for dr in (-1, 0, 1):
                nc, nr = gc + dc, gr + dr
                if level_map.in_bounds(nc, nr) and not level_map.is_solid_tile(nc, nr):
                    best = (nc, nr)
                    break
            if best:
                break
        if best is None:
            return []
        gc, gr = best

    if (sc, sr) == (gc, gr):
        return [goal_world]

    start = (sc, sr)
    goal = (gc, gr)

    open_heap: list[tuple[float, tuple[int, int]]] = [(0.0, start)]
    came_from: dict[tuple[int, int], tuple[int, int]] = {}
    g_score: dict[tuple[int, int], float] = {start: 0.0}
    closed: set[tuple[int, int]] = set()

    neighbors = (
        (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
        (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414),
    )

    expansions = 0
    found = False
    while open_heap and expansions < max_expansions:
        _, current = heapq.heappop(open_heap)
        if current in closed:
            continue
        closed.add(current)
        if current == goal:
            found = True
            break
        expansions += 1

        cx, cy = current
        cur_g = g_score[current]
        for dx, dy, cost in neighbors:
            nx, ny = cx + dx, cy + dy
            if not level_map.in_bounds(nx, ny) or level_map.is_solid_tile(nx, ny):
                continue
            # Prevent diagonal corner cutting through walls
            if dx != 0 and dy != 0:
                if level_map.is_solid_tile(cx + dx, cy) or level_map.is_solid_tile(cx, cy + dy):
                    continue
            nxt = (nx, ny)
            if nxt in closed:
                continue
            tentative = cur_g + cost
            if tentative < g_score.get(nxt, 1e9):
                came_from[nxt] = current
                g_score[nxt] = tentative
                h = math.hypot(gc - nx, gr - ny)
                heapq.heappush(open_heap, (tentative + h, nxt))

    if not found:
        return []

    # Reconstruct tile path
    ts = level_map.tile_size
    raw_pts: list[tuple[float, float]] = []
    node = goal
    while node != start:
        raw_pts.append(((node[0] + 0.5) * ts, (node[1] + 0.5) * ts))
        node = came_from[node]
    raw_pts.reverse()
    if raw_pts and not level_map.is_solid_tile(*level_map.world_to_tile(*goal_world)):
        raw_pts[-1] = goal_world

    return smooth_path(level_map, start_world, raw_pts)


def smooth_path(
    level_map: Any, start: tuple[float, float], waypoints: list[tuple[float, float]]
) -> list[tuple[float, float]]:
    """Greedy line-of-sight string pulling to remove jagged grid zigzags."""
    if len(waypoints) <= 1:
        return waypoints
    smoothed: list[tuple[float, float]] = []
    anchor = start
    i = 0
    n = len(waypoints)
    while i < n:
        furthest = i
        for j in range(n - 1, i, -1):
            if level_map.has_line_of_sight(anchor[0], anchor[1], waypoints[j][0], waypoints[j][1]):
                furthest = j
                break
        smoothed.append(waypoints[furthest])
        anchor = waypoints[furthest]
        i = furthest + 1
    return smoothed
