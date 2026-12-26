#!/usr/bin/env python3
"""Generate and validate all JSON level files with grass yards, furnished house/compound rooms, and shiftable props."""

from __future__ import annotations

import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from call_of_fire.levels.map_data import LevelMap


def make_compound_grid(
    cols: int,
    rows: int,
    bx1: int,
    by1: int,
    bx2: int,
    by2: int,
    room_fills: list[tuple[int, int, int, int, str]],
    interior_walls: list[tuple[int, int]] | None = None,
    doorways: list[tuple[int, int]] | None = None,
    windows: list[tuple[int, int, str]] | None = None,
    outdoor_paths: list[tuple[int, int]] | None = None,
) -> list[str]:
    """Build a realistic map: lush grass outside, connected house/compound walls, room floors, doors & windows."""
    g = [["G" for _ in range(cols)] for _ in range(rows)]

    # Outdoor dirt/gravel walkways
    for c, r in (outdoor_paths or []):
        if 0 <= c < cols and 0 <= r < rows:
            g[r][c] = "D"

    # Interior room floors (wood planks '=', checkered 'T', terracotta 'C', lab 'L')
    for x1, y1, x2, y2, ch in room_fills:
        for r in range(max(0, y1), min(rows, y2 + 1)):
            for c in range(max(0, x1), min(cols, x2 + 1)):
                g[r][c] = ch

    # Perimeter walls of the house/compound enclosure
    for c in range(bx1, bx2 + 1):
        g[by1][c] = "#"
        g[by2][c] = "#"
    for r in range(by1, by2 + 1):
        g[r][bx1] = "#"
        g[r][bx2] = "#"

    # Interior partition walls
    for c, r in (interior_walls or []):
        if 1 <= c < cols - 1 and 1 <= r < rows - 1:
            g[r][c] = "#"

    # Carve doorways cleanly (restore wood/floor underneath)
    for c, r in (doorways or []):
        if 1 <= c < cols - 1 and 1 <= r < rows - 1:
            g[r][c] = "="

    # Place glass windows ('|' or '-')
    for c, r, wch in (windows or []):
        if 1 <= c < cols - 1 and 1 <= r < rows - 1:
            g[r][c] = wch

    return ["".join(row) for row in g]


def line_pts(x1: int, y1: int, x2: int, y2: int) -> list[tuple[int, int]]:
    pts = []
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for y in range(min(y1, y2), max(y1, y2) + 1):
            pts.append((x, y))
    return pts


def furnish_level(
    grid: list[str],
    reserved: set[tuple[int, int]],
    seed: int,
    indoor_theme: str = "house",
) -> tuple[list[dict], list[dict]]:
    """Auto-add safe outdoor bushes/debris + indoor furniture & shiftable cover without blocking paths."""
    rng = random.Random(seed)
    rows, cols = len(grid), len(grid[0])
    props: list[dict] = []
    decor: list[dict] = []
    used = set(reserved)

    def can_place(c: int, r: int, need_open_neighbors: int = 0) -> bool:
        if not (1 <= c < cols - 1 and 1 <= r < rows - 1):
            return False
        if (c, r) in used or grid[r][c] in ("#", "|", "-", "W"):
            return False
        if need_open_neighbors > 0:
            open_n = sum(
                1
                for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if grid[r + dr][c + dc] not in ("#", "|", "-", "W")
            )
            if open_n < need_open_neighbors:
                return False
        return True

    # 1. Outdoor grass bushes & scattered debris (just like the sample image!)
    grass_cells = [
        (c, r)
        for r in range(1, rows - 1)
        for c in range(1, cols - 1)
        if grid[r][c] == "G" and (c, r) not in used
    ]
    rng.shuffle(grass_cells)
    bush_count = min(10, max(4, len(grass_cells) // 18))
    for c, r in grass_cells:
        if bush_count <= 0:
            break
        if can_place(c, r):
            props.append({"id": f"bush_{c}_{r}", "kind": rng.choice(("bush", "bush_small")), "col": c, "row": r})
            used.add((c, r))
            bush_count -= 1

    # Scattered bricks/wood/glass debris on grass
    debris_count = min(7, len(grass_cells) // 25)
    for c, r in grass_cells:
        if debris_count <= 0:
            break
        if can_place(c, r):
            decor.append({
                "tile": rng.choice(("debris_brick", "debris_wood", "debris_glass")),
                "col": c,
                "row": r,
                "size": 42,
                "angle": rng.uniform(0, 360),
            })
            used.add((c, r))
            debris_count -= 1

    # 2. Indoor rugs (non-blocking decor on wood floor)
    wood_cells = [
        (c, r)
        for r in range(2, rows - 2)
        for c in range(2, cols - 2)
        if grid[r][c] == "=" and (c, r) not in used
    ]
    rng.shuffle(wood_cells)
    for c, r in wood_cells[:3]:
        decor.append({
            "tile": rng.choice(("rug_orange", "rug_green")),
            "col": c,
            "row": r,
            "size": 92,
            "angle": rng.choice((0, 15, -18, 90)),
        })

    # 3. Indoor shiftable furniture & cover (tables, chairs, sofas, plants, crates)
    indoor_cells = [
        (c, r)
        for r in range(2, rows - 2)
        for c in range(2, cols - 2)
        if grid[r][c] in ("=", "T", "C", "L") and can_place(c, r, need_open_neighbors=4)
    ]
    rng.shuffle(indoor_cells)
    if indoor_theme == "house":
        furn_pool = ("table", "table_cloth", "chair", "chair_blue", "chair_orange", "sofa", "plant", "crate_small")
    elif indoor_theme == "lab":
        furn_pool = ("desk", "chair_blue", "crate", "plant", "barrel_metal", "sofa_dark")
    else:
        furn_pool = ("crate", "crate_small", "table_round", "chair_orange", "desk", "barrel_metal", "plant")

    placed = 0
    for c, r in indoor_cells:
        if placed >= 9:
            break
        # Keep furniture spaced at least 2 tiles apart so bots & players never get boxed in
        if any(abs(c - p["col"]) + abs(r - p["row"]) <= 2 for p in props if p["kind"] not in ("bush", "bush_small")):
            continue
        kind = furn_pool[placed % len(furn_pool)]
        props.append({
            "id": f"furn_{c}_{r}",
            "kind": kind,
            "col": c,
            "row": r,
            "angle": rng.choice((0, 0, 12, -14, 90, 180)),
        })
        used.add((c, r))
        placed += 1

    return props, decor


def build_house_layout(cols: int, rows: int, seed: int, theme: str = "house") -> tuple[list[str], list[dict], list[dict]]:
    """Create a rich multi-room house/compound surrounded by a lush grass yard."""
    bx1, by1 = 3, 2
    bx2, by2 = cols - 4, rows - 3
    mid_x = cols // 2
    mid_y = rows // 2

    rooms = [
        # West living/dining room (warm wood planks)
        (bx1 + 1, by1 + 1, mid_x - 1, by2 - 1, "="),
        # North-East kitchen / bath (checkered tile)
        (mid_x, by1 + 1, bx2 - 1, mid_y, "T"),
        # South-East lounge / hall (terracotta or wood)
        (mid_x, mid_y + 1, bx2 - 1, by2 - 1, "C" if theme != "lab" else "L"),
    ]
    int_walls = (
        line_pts(mid_x, by1 + 1, mid_x, by2 - 1)
        + line_pts(mid_x + 1, mid_y, bx2 - 1, mid_y)
    )
    doorways = [
        # Exterior doors into the grass yard (West, East, North, South)
        (bx1, mid_y),
        (bx1, mid_y + 1),
        (bx2, mid_y - 2),
        (bx2, mid_y + 2),
        (bx1 + 3, by1),
        (bx2 - 3, by2),
        # Interior doors connecting the 3 rooms
        (mid_x, by1 + 2),
        (mid_x, by2 - 2),
        (mid_x + 3, mid_y),
    ]
    windows = [
        (bx1, by1 + 2, "|"),
        (bx1, by2 - 2, "|"),
        (bx2, mid_y, "|"),
        (mid_x + 2, by1, "-"),
        (bx1 + 3, by2, "-"),
    ]
    paths = (
        line_pts(1, mid_y, bx1 - 1, mid_y)
        + line_pts(bx2 + 1, mid_y - 2, cols - 2, mid_y - 2)
    )
    grid = make_compound_grid(cols, rows, bx1, by1, bx2, by2, rooms, int_walls, doorways, windows, paths)

    # Fixed kitchen counter/stove/sink tucked neatly along the north wall of the checkered room!
    kitchen_props = [
        {"id": "k_stove", "kind": "kitchen_stove", "col": mid_x + 1, "row": by1 + 1},
        {"id": "k_sink", "kind": "kitchen_sink", "col": mid_x + 2, "row": by1 + 1},
        {"id": "k_cnt", "kind": "kitchen_counter", "col": mid_x + 3, "row": by1 + 1},
    ]
    return grid, kitchen_props, []


def build_all_levels() -> dict[str, dict]:
    levels: dict[str, dict] = {}

    def finalize_level(
        key: str,
        meta: dict,
        grid: list[str],
        extra_props: list[dict],
        extra_decor: list[dict],
        seed: int,
        indoor_theme: str = "house",
    ) -> None:
        reserved: set[tuple[int, int]] = set()
        for sp in meta.get("player_spawns", []):
            reserved.add((int(sp[0]), int(sp[1])))
        for en in meta.get("enemies", []):
            reserved.add((int(en["col"]), int(en["row"])))
        for pk in meta.get("pickups", []):
            reserved.add((int(pk["col"]), int(pk["row"])))
        for cp in meta.get("checkpoints", []):
            reserved.add((int(cp[0]), int(cp[1])))
        if meta.get("goal_zone"):
            gz = meta["goal_zone"]
            reserved.add((int(gz[0]), int(gz[1])))
        if meta.get("boss"):
            reserved.add((int(meta["boss"]["col"]), int(meta["boss"]["row"])))
        if meta.get("vip"):
            reserved.add((int(meta["vip"]["col"]), int(meta["vip"]["row"])))
            for wp in meta["vip"].get("waypoints", []):
                reserved.add((int(wp[0]), int(wp[1])))
        for pr in extra_props:
            reserved.add((int(pr["col"]), int(pr["row"])))

        # Keep 1-tile buffer around doorways/spawns clear
        auto_props, auto_decor = furnish_level(grid, reserved, seed, indoor_theme)
        data = dict(meta)
        data["grid"] = grid
        data["props"] = extra_props + auto_props
        data["decor"] = extra_decor + auto_decor
        levels[key] = data

    # === TEST ARENA (Showcase House Compound + Grass Yard + Shiftable Furniture) ===
    g_test, k_test, d_test = build_house_layout(26, 16, seed=100, theme="house")
    finalize_level(
        "test_arena.json",
        {
            "id": "test_arena",
            "name": "SECTOR 01 — SAFEHOUSE YARD",
            "act": 0,
            "level_index": 0,
            "objective": "eliminate",
            "theme": "house",
            "music": "calm",
            "combat_music": "combat",
            "par_time": 60,
            "arena_events": True,
            "player_spawns": [[2, 8], [2, 6], [23, 8], [23, 6]],
            "enemies": [
                {"col": 8, "row": 5, "personality": "rusher", "weapon": "smg", "sprite": "hitman"},
                {"col": 17, "row": 5, "personality": "sniper", "weapon": "rifle", "sprite": "robot"},
                {"col": 17, "row": 11, "personality": "ambusher", "weapon": "shotgun", "sprite": "man_brown"},
                {"col": 23, "row": 11, "personality": "support", "weapon": "pistol", "sprite": "woman_green"},
            ],
            "pickups": [
                {"kind": "medkit", "col": 6, "row": 11},
                {"kind": "ammo", "col": 10, "row": 4},
                {"kind": "grenade", "col": 15, "row": 11},
                {"kind": "overclock", "col": 20, "row": 6},
            ],
        },
        g_test,
        k_test + [
            {"id": "b1", "kind": "barrel", "col": 10, "row": 9},
            {"id": "b2", "kind": "barrel", "col": 19, "row": 10},
            {"id": "t1", "kind": "trap", "col": 13, "row": 11},
        ],
        d_test,
        seed=100,
        indoor_theme="house",
    )

    # === 00: TUTORIAL ===
    g0, k0, d0 = build_house_layout(26, 16, seed=101, theme="house")
    finalize_level(
        "story/00_tutorial.json",
        {
            "id": "story_00_tutorial",
            "name": "00: BOOT CAMP",
            "act": 0,
            "level_index": 0,
            "objective": "eliminate",
            "theme": "house",
            "music": "calm",
            "combat_music": "combat",
            "par_time": 60,
            "arena_events": False,
            "echo_interval": 16,
            "dialogue": [
                {"speaker": "COMMANDER VEX", "text": "Welcome to CALL OF FIRE. Move with WASD, aim with Mouse, Dash with SPACE."},
                {"speaker": "COMMANDER VEX", "text": "Use bushes, walls, and shiftable furniture for cover—shove tables and crates to block fire!"},
                {"speaker": "COMMANDER VEX", "text": "Switch weapons (E/1-5), throw Grenades (G), Melee (V), and trigger Overclock (Q)."},
            ],
            "player_spawns": [[2, 8], [2, 6], [2, 10], [5, 8]],
            "checkpoints": [[10, 8]],
            "enemies": [
                {"col": 9, "row": 5, "personality": "coward", "weapon": "pistol", "sprite": "man_brown", "hp": 55},
                {"col": 16, "row": 5, "personality": "support", "weapon": "pistol", "sprite": "man_brown", "hp": 55},
                {"col": 19, "row": 11, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 65},
            ],
            "pickups": [
                {"kind": "ammo", "col": 6, "row": 5},
                {"kind": "medkit", "col": 11, "row": 11},
                {"kind": "overclock", "col": 15, "row": 10},
            ],
        },
        g0,
        k0 + [{"id": "b1", "kind": "barrel", "col": 18, "row": 6}],
        d0,
        seed=101,
    )

    # === ACT 1: ASHES OF SECTOR 7 ===
    g1, k1, d1 = build_house_layout(26, 16, seed=102, theme="house")
    finalize_level(
        "story/01_act1_breach.json",
        {
            "id": "story_01_breach",
            "name": "1-1: SAFEHOUSE BREACH",
            "act": 1,
            "level_index": 1,
            "objective": "eliminate",
            "theme": "house",
            "music": "calm",
            "combat_music": "combat",
            "par_time": 75,
            "arena_events": True,
            "dialogue": [
                {"speaker": "INTEL", "text": "Act 1: Ashes of Sector 7. Syndicate gunmen fortified the wooded safehouse."},
                {"speaker": "COMMANDER VEX", "text": "Flank through the grass yard or breach through the windows—clear every room."},
            ],
            "player_spawns": [[2, 8], [2, 6], [2, 10], [1, 8]],
            "checkpoints": [[10, 8]],
            "enemies": [
                {"col": 8, "row": 4, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 70},
                {"col": 9, "row": 11, "personality": "ambusher", "weapon": "shotgun", "sprite": "man_brown", "hp": 75},
                {"col": 18, "row": 5, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 75},
                {"col": 18, "row": 11, "personality": "support", "weapon": "smg", "sprite": "woman_green", "hp": 75},
                {"col": 23, "row": 8, "personality": "rusher", "weapon": "rifle", "sprite": "hitman", "hp": 85},
            ],
            "pickups": [
                {"kind": "medkit", "col": 10, "row": 12},
                {"kind": "ammo", "col": 15, "row": 5},
                {"kind": "grenade", "col": 16, "row": 12},
            ],
        },
        g1,
        k1 + [{"id": "b1", "kind": "barrel", "col": 11, "row": 6}, {"id": "b2", "kind": "barrel", "col": 21, "row": 6}],
        d1,
        seed=102,
    )

    g2, k2, d2 = build_house_layout(28, 16, seed=103, theme="urban")
    finalize_level(
        "story/02_act1_convoy.json",
        {
            "id": "story_02_convoy",
            "name": "1-2: CONVOY ESCORT",
            "act": 1,
            "level_index": 2,
            "objective": "escort",
            "theme": "urban",
            "music": "calm",
            "combat_music": "combat",
            "par_time": 85,
            "arena_events": True,
            "dialogue": [
                {"speaker": "ENG. VANCE", "text": "Stay close to me! I'll follow you through the compound to the eastern yard."},
            ],
            "player_spawns": [[2, 8], [2, 6], [2, 10], [1, 8]],
            "vip": {"col": 2, "row": 9, "waypoints": [[8, 9], [14, 4], [21, 5], [25, 6]]},
            "goal_zone": [25, 6, 84],
            "checkpoints": [[12, 5]],
            "enemies": [
                {"col": 10, "row": 6, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 75},
                {"col": 11, "row": 11, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 75},
                {"col": 20, "row": 5, "personality": "ambusher", "weapon": "shotgun", "sprite": "man_brown", "hp": 85},
                {"col": 21, "row": 11, "personality": "support", "weapon": "rifle", "sprite": "woman_green", "hp": 80},
                {"col": 25, "row": 9, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 85},
            ],
            "pickups": [
                {"kind": "medkit", "col": 12, "row": 4},
                {"kind": "ammo", "col": 19, "row": 12},
            ],
        },
        g2,
        k2 + [{"id": "b1", "kind": "barrel", "col": 19, "row": 6}, {"id": "t1", "kind": "trap", "col": 15, "row": 5}],
        d2,
        seed=103,
    )

    g3, k3, d3 = build_house_layout(26, 16, seed=104, theme="outpost")
    finalize_level(
        "story/03_act1_relay.json",
        {
            "id": "story_03_relay",
            "name": "1-3: RELAY DEFENSE",
            "act": 1,
            "level_index": 3,
            "objective": "hold",
            "hold_duration": 22,
            "theme": "outpost",
            "music": "calm",
            "combat_music": "combat",
            "par_time": 70,
            "arena_events": True,
            "dialogue": [
                {"speaker": "COMMANDER VEX", "text": "Hold the living-room Relay Zone for 22 seconds—shove furniture into the doorways!"},
            ],
            "player_spawns": [[8, 8], [7, 8], [8, 7], [7, 7]],
            "goal_zone": [8, 8, 108],
            "checkpoints": [[8, 8]],
            "enemies": [
                {"col": 2, "row": 3, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 80},
                {"col": 23, "row": 3, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 80},
                {"col": 2, "row": 12, "personality": "ambusher", "weapon": "shotgun", "sprite": "man_brown", "hp": 85},
                {"col": 23, "row": 12, "personality": "support", "weapon": "rifle", "sprite": "woman_green", "hp": 80},
                {"col": 16, "row": 5, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 80},
                {"col": 17, "row": 11, "personality": "rusher", "weapon": "shotgun", "sprite": "zombie", "hp": 85},
            ],
            "pickups": [
                {"kind": "medkit", "col": 6, "row": 5},
                {"kind": "ammo", "col": 10, "row": 11},
                {"kind": "overclock", "col": 10, "row": 5},
            ],
        },
        g3,
        k3 + [{"id": "b1", "kind": "barrel", "col": 5, "row": 8}, {"id": "b2", "kind": "barrel", "col": 18, "row": 9}],
        d3,
        seed=104,
    )

    g4, k4, d4 = build_house_layout(26, 16, seed=105, theme="house")
    finalize_level(
        "story/04_act1_boss_warden.json",
        {
            "id": "story_04_boss_warden",
            "name": "1-4: BOSS — WARDEN MK-IV",
            "act": 1,
            "level_index": 4,
            "objective": "eliminate",
            "theme": "house",
            "music": "boss",
            "combat_music": "boss",
            "par_time": 95,
            "arena_events": True,
            "dialogue": [
                {"speaker": "WARDEN MK-IV", "text": "INTRUDER DETECTED. ENGAGING THREE-PHASE EXTERMINATION PROTOCOL."},
                {"speaker": "COMMANDER VEX", "text": "Use the rooms and outdoor yard to break line of sight during its radial bursts!"},
            ],
            "player_spawns": [[2, 8], [2, 6], [2, 10], [1, 8]],
            "checkpoints": [[2, 8]],
            "enemies": [
                {"col": 18, "row": 4, "personality": "support", "weapon": "smg", "sprite": "hitman", "hp": 70},
                {"col": 18, "row": 12, "personality": "support", "weapon": "smg", "sprite": "hitman", "hp": 70},
            ],
            "boss": {"col": 20, "row": 10, "name": "WARDEN MK-IV", "hp": 580, "weapon": "rifle", "sprite": "robot"},
            "pickups": [
                {"kind": "medkit", "col": 5, "row": 4},
                {"kind": "medkit", "col": 5, "row": 12},
                {"kind": "ammo", "col": 15, "row": 5},
                {"kind": "overclock", "col": 15, "row": 12},
            ],
        },
        g4,
        k4 + [{"id": "b1", "kind": "barrel", "col": 10, "row": 6}, {"id": "b2", "kind": "barrel", "col": 17, "row": 10}],
        d4,
        seed=105,
    )

    # === ACT 2: BLACKSITE LABYRINTH ===
    # Level 5: Echo Pressure-Switch Puzzle inside a grass-surrounded research facility!
    g5 = make_compound_grid(
        26, 16, 3, 2, 22, 13,
        room_fills=[(4, 3, 12, 12, "="), (13, 3, 21, 12, "T")],
        interior_walls=line_pts(13, 3, 13, 12),
        doorways=[(3, 8), (13, 7), (22, 8)],
        windows=[(3, 5, "|"), (3, 11, "|"), (13, 5, "|"), (13, 10, "|"), (22, 5, "|")],
        outdoor_paths=line_pts(1, 8, 2, 8) + line_pts(23, 8, 24, 8),
    )
    finalize_level(
        "story/05_act2_ghost_gate.json",
        {
            "id": "story_05_ghost_gate",
            "name": "2-1: GHOST GATE",
            "act": 2,
            "level_index": 5,
            "objective": "infiltrate",
            "theme": "lab",
            "music": "calm",
            "combat_music": "combat",
            "par_time": 80,
            "arena_events": False,
            "echo_interval": 12,
            "dialogue": [
                {"speaker": "INTEL", "text": "Act 2: Blacksite Labyrinth. The security gate requires weight on the orange Pressure Switch."},
                {"speaker": "COMMANDER VEX", "text": "Stand on the switch, let your Echo hold it, then dash through the open gate!"},
            ],
            "player_spawns": [[2, 8], [2, 6], [2, 10], [1, 8]],
            "goal_zone": [20, 8, 80],
            "checkpoints": [[15, 8]],
            "enemies": [
                {"col": 9, "row": 4, "personality": "ambusher", "weapon": "shotgun", "sprite": "robot", "hp": 80},
                {"col": 16, "row": 4, "personality": "sniper", "weapon": "rifle", "sprite": "hitman", "hp": 80},
                {"col": 16, "row": 11, "personality": "rusher", "weapon": "smg", "sprite": "man_brown", "hp": 85},
                {"col": 20, "row": 5, "personality": "support", "weapon": "rifle", "sprite": "robot", "hp": 90},
            ],
            "pickups": [
                {"kind": "medkit", "col": 6, "row": 11},
                {"kind": "ammo", "col": 17, "row": 11},
            ],
        },
        g5,
        [
            {"id": "sw1", "kind": "switch", "col": 9, "row": 8, "target_id": "gate1"},
            {"id": "gate1", "kind": "door", "col": 13, "row": 7, "locked_by": "sw1", "orientation": "v"},
            {"id": "b1", "kind": "barrel", "col": 18, "row": 8},
        ],
        [],
        seed=106,
        indoor_theme="lab",
    )

    g6, k6, d6 = build_house_layout(26, 16, seed=107, theme="lab")
    finalize_level(
        "story/06_act2_blackout.json",
        {
            "id": "story_06_blackout",
            "name": "2-2: REACTOR BLACKOUT",
            "act": 2,
            "level_index": 6,
            "objective": "eliminate",
            "theme": "lab",
            "music": "calm",
            "combat_music": "combat",
            "par_time": 85,
            "arena_events": True,
            "dialogue": [
                {"speaker": "INTEL", "text": "Power grid unstable—expect rolling blackouts and toxic coolant leaks."},
            ],
            "player_spawns": [[2, 8], [2, 6], [2, 10], [1, 8]],
            "checkpoints": [[10, 6]],
            "enemies": [
                {"col": 9, "row": 4, "personality": "ambusher", "weapon": "shotgun", "sprite": "zombie", "hp": 85},
                {"col": 9, "row": 11, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 85},
                {"col": 16, "row": 5, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 90},
                {"col": 16, "row": 11, "personality": "support", "weapon": "rifle", "sprite": "woman_green", "hp": 85},
                {"col": 23, "row": 5, "personality": "rusher", "weapon": "shotgun", "sprite": "robot", "hp": 95},
                {"col": 23, "row": 11, "personality": "ambusher", "weapon": "rifle", "sprite": "hitman", "hp": 95},
            ],
            "pickups": [
                {"kind": "medkit", "col": 11, "row": 4},
                {"kind": "ammo", "col": 11, "row": 12},
                {"kind": "grenade", "col": 20, "row": 10},
            ],
        },
        g6,
        k6 + [{"id": "b1", "kind": "barrel", "col": 10, "row": 8}, {"id": "t1", "kind": "trap", "col": 17, "row": 9}],
        d6,
        seed=107,
        indoor_theme="lab",
    )

    g7, k7, d7 = build_house_layout(28, 16, seed=108, theme="house")
    finalize_level(
        "story/07_act2_extraction.json",
        {
            "id": "story_07_extraction",
            "name": "2-3: DATA COURIER",
            "act": 2,
            "level_index": 7,
            "objective": "escort",
            "theme": "house",
            "music": "calm",
            "combat_music": "combat",
            "par_time": 90,
            "arena_events": True,
            "dialogue": [
                {"speaker": "COURIER", "text": "I have the encrypted core schematics—escort me through the estate to extraction!"},
            ],
            "player_spawns": [[2, 9], [2, 7], [1, 9], [1, 7]],
            "vip": {"col": 2, "row": 8, "waypoints": [[9, 8], [14, 4], [22, 5], [25, 6]]},
            "goal_zone": [25, 6, 84],
            "checkpoints": [[12, 5]],
            "enemies": [
                {"col": 11, "row": 6, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 85},
                {"col": 16, "row": 5, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 90},
                {"col": 18, "row": 11, "personality": "ambusher", "weapon": "shotgun", "sprite": "man_brown", "hp": 90},
                {"col": 22, "row": 6, "personality": "support", "weapon": "rifle", "sprite": "woman_green", "hp": 90},
                {"col": 25, "row": 11, "personality": "rusher", "weapon": "smg", "sprite": "robot", "hp": 95},
            ],
            "pickups": [
                {"kind": "medkit", "col": 11, "row": 4},
                {"kind": "overclock", "col": 21, "row": 11},
            ],
        },
        g7,
        k7 + [{"id": "b1", "kind": "barrel", "col": 20, "row": 10}],
        d7,
        seed=108,
    )

    g8, k8, d8 = build_house_layout(26, 16, seed=109, theme="lab")
    finalize_level(
        "story/08_act2_boss_spectre.json",
        {
            "id": "story_08_boss_spectre",
            "name": "2-4: BOSS — SPECTRE ZERO",
            "act": 2,
            "level_index": 8,
            "objective": "eliminate",
            "theme": "lab",
            "music": "boss",
            "combat_music": "boss",
            "par_time": 100,
            "arena_events": True,
            "dialogue": [
                {"speaker": "SPECTRE ZERO", "text": "Your echoes are crude. Let me show you true velocity."},
            ],
            "player_spawns": [[2, 8], [2, 6], [2, 10], [1, 8]],
            "checkpoints": [[2, 8]],
            "enemies": [
                {"col": 19, "row": 4, "personality": "ambusher", "weapon": "shotgun", "sprite": "hitman", "hp": 80},
                {"col": 19, "row": 12, "personality": "sniper", "weapon": "rifle", "sprite": "hitman", "hp": 80},
            ],
            "boss": {"col": 20, "row": 10, "name": "SPECTRE ZERO", "hp": 720, "weapon": "smg", "sprite": "hitman"},
            "pickups": [
                {"kind": "medkit", "col": 5, "row": 4},
                {"kind": "medkit", "col": 5, "row": 12},
                {"kind": "ammo", "col": 17, "row": 6},
                {"kind": "overclock", "col": 17, "row": 11},
            ],
        },
        g8,
        k8 + [{"id": "b1", "kind": "barrel", "col": 10, "row": 5}, {"id": "t1", "kind": "trap", "col": 15, "row": 10}],
        d8,
        seed=109,
        indoor_theme="lab",
    )

    # === ACT 3: THE CRUCIBLE FOUNDRY ===
    g9, k9, d9 = build_house_layout(26, 16, seed=110, theme="foundry")
    finalize_level(
        "story/09_act3_lockdown.json",
        {
            "id": "story_09_lockdown",
            "name": "3-1: FOUNDRY LOCKDOWN",
            "act": 3,
            "level_index": 9,
            "objective": "hold",
            "hold_duration": 26,
            "theme": "foundry",
            "music": "calm",
            "combat_music": "combat",
            "par_time": 80,
            "arena_events": True,
            "dialogue": [
                {"speaker": "COMMANDER VEX", "text": "Act 3: The Crucible Foundry. Override the blast doors by holding the main hall!"},
            ],
            "player_spawns": [[8, 8], [7, 8], [8, 7], [7, 7]],
            "goal_zone": [8, 8, 110],
            "checkpoints": [[8, 8]],
            "enemies": [
                {"col": 2, "row": 3, "personality": "rusher", "weapon": "shotgun", "sprite": "robot", "hp": 95},
                {"col": 23, "row": 3, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 95},
                {"col": 2, "row": 12, "personality": "ambusher", "weapon": "smg", "sprite": "hitman", "hp": 95},
                {"col": 23, "row": 12, "personality": "support", "weapon": "rocket", "sprite": "robot", "hp": 105},
                {"col": 17, "row": 5, "personality": "rusher", "weapon": "rifle", "sprite": "man_brown", "hp": 95},
                {"col": 17, "row": 11, "personality": "rusher", "weapon": "shotgun", "sprite": "zombie", "hp": 100},
            ],
            "pickups": [
                {"kind": "medkit", "col": 6, "row": 5},
                {"kind": "ammo", "col": 10, "row": 11},
                {"kind": "grenade", "col": 11, "row": 5},
            ],
        },
        g9,
        k9 + [{"id": "b1", "kind": "barrel", "col": 6, "row": 10}, {"id": "b2", "kind": "barrel", "col": 19, "row": 9}],
        d9,
        seed=110,
        indoor_theme="foundry",
    )

    g10, k10, d10 = build_house_layout(28, 16, seed=111, theme="foundry")
    finalize_level(
        "story/10_act3_sabotage.json",
        {
            "id": "story_10_sabotage",
            "name": "3-2: VAULT SABOTAGE",
            "act": 3,
            "level_index": 10,
            "objective": "infiltrate",
            "theme": "foundry",
            "music": "calm",
            "combat_music": "combat",
            "par_time": 90,
            "arena_events": True,
            "dialogue": [
                {"speaker": "INTEL", "text": "Infiltrate the eastern wing and plant the charge inside the vault room."},
            ],
            "player_spawns": [[2, 8], [2, 6], [1, 8], [1, 6]],
            "goal_zone": [22, 11, 84],
            "checkpoints": [[11, 11]],
            "enemies": [
                {"col": 10, "row": 11, "personality": "ambusher", "weapon": "shotgun", "sprite": "hitman", "hp": 95},
                {"col": 11, "row": 5, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 95},
                {"col": 18, "row": 5, "personality": "rusher", "weapon": "smg", "sprite": "robot", "hp": 100},
                {"col": 18, "row": 11, "personality": "support", "weapon": "rifle", "sprite": "woman_green", "hp": 95},
                {"col": 22, "row": 6, "personality": "ambusher", "weapon": "shotgun", "sprite": "robot", "hp": 105},
                {"col": 25, "row": 10, "personality": "rusher", "weapon": "rocket", "sprite": "robot", "hp": 110},
            ],
            "pickups": [
                {"kind": "medkit", "col": 9, "row": 4},
                {"kind": "ammo", "col": 17, "row": 12},
                {"kind": "overclock", "col": 25, "row": 4},
            ],
        },
        g10,
        k10 + [{"id": "b1", "kind": "barrel", "col": 10, "row": 8}, {"id": "t1", "kind": "trap", "col": 19, "row": 10}],
        d10,
        seed=111,
        indoor_theme="foundry",
    )

    g11, k11, d11 = build_house_layout(28, 16, seed=112, theme="foundry")
    finalize_level(
        "story/11_act3_gauntlet.json",
        {
            "id": "story_11_gauntlet",
            "name": "3-3: THERMAL ESCAPE",
            "act": 3,
            "level_index": 11,
            "objective": "escape",
            "theme": "foundry",
            "music": "combat",
            "combat_music": "combat",
            "par_time": 75,
            "arena_events": True,
            "dialogue": [
                {"speaker": "COMMANDER VEX", "text": "Charges armed! Fight out of the house and reach the eastern extraction clearing!"},
            ],
            "player_spawns": [[2, 8], [2, 6], [2, 10], [1, 8]],
            "goal_zone": [25, 8, 86],
            "checkpoints": [[12, 8]],
            "enemies": [
                {"col": 10, "row": 5, "personality": "rusher", "weapon": "smg", "sprite": "robot", "hp": 95},
                {"col": 10, "row": 11, "personality": "rusher", "weapon": "shotgun", "sprite": "hitman", "hp": 95},
                {"col": 19, "row": 5, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 100},
                {"col": 19, "row": 11, "personality": "support", "weapon": "rifle", "sprite": "robot", "hp": 100},
                {"col": 24, "row": 10, "personality": "ambusher", "weapon": "rocket", "sprite": "robot", "hp": 110},
            ],
            "pickups": [
                {"kind": "medkit", "col": 11, "row": 4},
                {"kind": "overclock", "col": 17, "row": 12},
            ],
        },
        g11,
        k11 + [{"id": "b1", "kind": "barrel", "col": 12, "row": 6}, {"id": "b2", "kind": "barrel", "col": 21, "row": 6}],
        d11,
        seed=112,
        indoor_theme="foundry",
    )

    g12, k12, d12 = build_house_layout(26, 16, seed=113, theme="foundry")
    finalize_level(
        "story/12_act3_boss_inferno.json",
        {
            "id": "story_12_boss_inferno",
            "name": "3-4: BOSS — OVERLORD INFERNO",
            "act": 3,
            "level_index": 12,
            "objective": "eliminate",
            "theme": "foundry",
            "music": "boss",
            "combat_music": "boss",
            "par_time": 120,
            "arena_events": True,
            "dialogue": [
                {"speaker": "OVERLORD INFERNO", "text": "THE CRUCIBLE BURNS FOR ETERNITY. FACE YOUR FINAL TRIAL!"},
                {"speaker": "COMMANDER VEX", "text": "Everything you've learned—Echoes, Overclock, Cover, Rockets. Take Inferno down!"},
            ],
            "player_spawns": [[2, 8], [2, 6], [2, 10], [1, 8]],
            "checkpoints": [[2, 8]],
            "enemies": [
                {"col": 20, "row": 4, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 90},
                {"col": 20, "row": 12, "personality": "rusher", "weapon": "shotgun", "sprite": "hitman", "hp": 90},
            ],
            "boss": {"col": 20, "row": 10, "name": "OVERLORD INFERNO", "hp": 920, "weapon": "rocket", "sprite": "robot"},
            "pickups": [
                {"kind": "medkit", "col": 5, "row": 4},
                {"kind": "medkit", "col": 5, "row": 12},
                {"kind": "ammo", "col": 15, "row": 5},
                {"kind": "ammo", "col": 15, "row": 12},
                {"kind": "overclock", "col": 11, "row": 8},
            ],
        },
        g12,
        k12 + [{"id": "b1", "kind": "barrel", "col": 11, "row": 5}, {"id": "b2", "kind": "barrel", "col": 17, "row": 10}],
        d12,
        seed=113,
        indoor_theme="foundry",
    )

    # === VERSUS & ENDLESS ARENAS (House/Compound in Lush Grass Yard) ===
    gf, kf, df = build_house_layout(26, 16, seed=201, theme="house")
    finalize_level(
        "versus_foundry.json",
        {
            "id": "versus_foundry",
            "name": "ESTATE COMPOUND",
            "act": 0,
            "level_index": 0,
            "objective": "eliminate",
            "theme": "house",
            "music": "calm",
            "combat_music": "combat",
            "arena_events": True,
            "player_spawns": [[2, 3], [23, 12], [23, 3], [2, 12]],
            "goal_zone": [9, 8, 95],
            "enemies": [
                {"col": 10, "row": 5, "personality": "rusher", "weapon": "smg"},
                {"col": 17, "row": 11, "personality": "sniper", "weapon": "rifle"},
                {"col": 17, "row": 5, "personality": "ambusher", "weapon": "shotgun"},
                {"col": 8, "row": 11, "personality": "support", "weapon": "rifle"},
            ],
            "pickups": [
                {"kind": "medkit", "col": 11, "row": 4},
                {"kind": "medkit", "col": 16, "row": 12},
                {"kind": "ammo", "col": 2, "row": 8},
                {"kind": "ammo", "col": 23, "row": 8},
                {"kind": "overclock", "col": 9, "row": 8},
            ],
        },
        gf,
        kf + [{"id": "b1", "kind": "barrel", "col": 11, "row": 9}, {"id": "b2", "kind": "barrel", "col": 19, "row": 9}],
        df,
        seed=201,
    )

    gl, kl, dl = build_house_layout(26, 16, seed=202, theme="lab")
    finalize_level(
        "versus_lab.json",
        {
            "id": "versus_lab",
            "name": "BLACKOUT LAB HOUSE",
            "act": 0,
            "level_index": 0,
            "objective": "eliminate",
            "theme": "lab",
            "music": "calm",
            "combat_music": "combat",
            "arena_events": True,
            "player_spawns": [[2, 8], [23, 8], [10, 1], [15, 14]],
            "goal_zone": [17, 5, 85],
            "enemies": [
                {"col": 9, "row": 5, "personality": "ambusher", "weapon": "shotgun"},
                {"col": 18, "row": 11, "personality": "sniper", "weapon": "rifle"},
                {"col": 9, "row": 11, "personality": "rusher", "weapon": "smg"},
                {"col": 18, "row": 5, "personality": "support", "weapon": "rifle"},
            ],
            "pickups": [
                {"kind": "medkit", "col": 2, "row": 3},
                {"kind": "medkit", "col": 23, "row": 12},
                {"kind": "grenade", "col": 11, "row": 8},
            ],
        },
        gl,
        kl + [{"id": "b1", "kind": "barrel", "col": 10, "row": 6}, {"id": "t1", "kind": "trap", "col": 17, "row": 10}],
        dl,
        seed=202,
        indoor_theme="lab",
    )

    ge, ke, de = build_house_layout(28, 18, seed=203, theme="house")
    finalize_level(
        "endless_arena.json",
        {
            "id": "endless_crucible",
            "name": "ENDLESS SAFEHOUSE",
            "act": 0,
            "level_index": 0,
            "objective": "eliminate",
            "theme": "house",
            "music": "endless",
            "combat_music": "endless",
            "arena_events": True,
            "player_spawns": [[9, 9], [8, 9], [9, 8], [8, 8]],
            "enemies": [],
            "pickups": [
                {"kind": "medkit", "col": 2, "row": 9},
                {"kind": "medkit", "col": 25, "row": 9},
                {"kind": "ammo", "col": 11, "row": 4},
                {"kind": "ammo", "col": 18, "row": 13},
                {"kind": "overclock", "col": 19, "row": 6},
            ],
        },
        ge,
        ke + [
            {"id": "b1", "kind": "barrel", "col": 11, "row": 7},
            {"id": "b2", "kind": "barrel", "col": 19, "row": 12},
            {"id": "b3", "kind": "barrel", "col": 21, "row": 6},
            {"id": "t1", "kind": "trap", "col": 12, "row": 12},
        ],
        de,
        seed=203,
    )

    return levels


def main() -> int:
    base = ROOT / "data" / "levels"
    (base / "story").mkdir(parents=True, exist_ok=True)
    levels = build_all_levels()
    all_ok = True
    for rel, data in levels.items():
        out = base / rel
        out.write_text(json.dumps(data, indent=2), encoding="utf-8")
        lm = LevelMap(data)
        errs = lm.validate_completable()
        if errs:
            print(f"INVALID {rel}: {errs}", file=sys.stderr)
            all_ok = False
        else:
            print(f"OK {rel} ({lm.cols}x{lm.rows}, props={len(lm.props_data)}, decor={len(lm.decor_data)})")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
