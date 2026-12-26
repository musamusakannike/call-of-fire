#!/usr/bin/env python3
"""Generate and validate all JSON level files for Story, Versus AI, Local MP, and Endless."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from call_of_fire.levels.map_data import LevelMap


def make_grid(cols: int, rows: int, walls: list[tuple[int, int]] | None = None, alt: list[tuple[int, int]] | None = None) -> list[str]:
    g = [["." for _ in range(cols)] for _ in range(rows)]
    for c in range(cols):
        g[0][c] = "#"
        g[rows - 1][c] = "#"
    for r in range(rows):
        g[r][0] = "#"
        g[r][cols - 1] = "#"
    for c, r in (walls or []):
        if 1 <= c < cols - 1 and 1 <= r < rows - 1:
            g[r][c] = "#"
    for c, r in (alt or []):
        if 1 <= c < cols - 1 and 1 <= r < rows - 1 and g[r][c] == ".":
            g[r][c] = ","
    return ["".join(row) for row in g]


def rect_walls(x1: int, y1: int, x2: int, y2: int) -> list[tuple[int, int]]:
    pts = []
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            pts.append((x, y))
    return pts


def build_all_levels() -> dict[str, dict]:
    levels: dict[str, dict] = {}

    # === 00: TUTORIAL ===
    w = rect_walls(8, 3, 8, 5) + rect_walls(8, 10, 8, 12) + rect_walls(15, 5, 15, 10)
    levels["story/00_tutorial.json"] = {
        "id": "story_00_tutorial",
        "name": "00: BOOT CAMP",
        "act": 0,
        "level_index": 0,
        "objective": "eliminate",
        "theme": "industrial",
        "music": "calm",
        "combat_music": "combat",
        "par_time": 60,
        "arena_events": False,
        "echo_interval": 16,
        "dialogue": [
            {"speaker": "COMMANDER VEX", "text": "Welcome to CALL OF FIRE. Move with WASD, aim with Mouse, Dash with SPACE."},
            {"speaker": "COMMANDER VEX", "text": "Switch weapons with E/1-5, throw Grenades with G, Melee with V, and trigger Overclock with Q."},
            {"speaker": "COMMANDER VEX", "text": "Your Echo replays your last 10 seconds to draw fire or hold switches. Clear the target dummies!"},
        ],
        "grid": make_grid(24, 16, w),
        "player_spawns": [[3, 8], [3, 6], [3, 10], [5, 8]],
        "checkpoints": [[10, 8]],
        "enemies": [
            {"col": 12, "row": 4, "personality": "coward", "weapon": "pistol", "sprite": "man_brown", "hp": 55},
            {"col": 12, "row": 11, "personality": "support", "weapon": "pistol", "sprite": "man_brown", "hp": 55},
            {"col": 19, "row": 8, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 65},
        ],
        "props": [
            {"id": "c1", "kind": "crate", "col": 6, "row": 8},
            {"id": "b1", "kind": "barrel", "col": 17, "row": 6},
            {"id": "b2", "kind": "barrel", "col": 17, "row": 10},
        ],
        "pickups": [
            {"kind": "ammo", "col": 6, "row": 5},
            {"kind": "medkit", "col": 11, "row": 8},
            {"kind": "overclock", "col": 13, "row": 8},
        ],
    }

    # === ACT 1: ASHES OF SECTOR 7 ===
    w1 = rect_walls(7, 2, 7, 6) + rect_walls(7, 10, 7, 13) + rect_walls(14, 4, 15, 6) + rect_walls(14, 10, 15, 12) + rect_walls(20, 6, 20, 10)
    levels["story/01_act1_breach.json"] = {
        "id": "story_01_breach",
        "name": "1-1: PERIMETER BREACH",
        "act": 1,
        "level_index": 1,
        "objective": "eliminate",
        "theme": "outpost",
        "music": "calm",
        "combat_music": "combat",
        "par_time": 75,
        "arena_events": True,
        "dialogue": [
            {"speaker": "INTEL", "text": "Act 1: Ashes of Sector 7. Rogue syndicate forces seized the outer relay outpost."},
            {"speaker": "COMMANDER VEX", "text": "Breach the yard and neutralize every hostile patrol."},
        ],
        "grid": make_grid(26, 16, w1),
        "player_spawns": [[2, 8], [2, 6], [2, 10], [4, 8]],
        "checkpoints": [[11, 8]],
        "enemies": [
            {"col": 11, "row": 3, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 70},
            {"col": 11, "row": 12, "personality": "ambusher", "weapon": "shotgun", "sprite": "man_brown", "hp": 75},
            {"col": 18, "row": 4, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 75},
            {"col": 18, "row": 12, "personality": "support", "weapon": "smg", "sprite": "woman_green", "hp": 75},
            {"col": 23, "row": 8, "personality": "rusher", "weapon": "rifle", "sprite": "hitman", "hp": 85},
        ],
        "props": [
            {"id": "c1", "kind": "crate", "col": 9, "row": 8},
            {"id": "c2", "kind": "crate", "col": 17, "row": 8},
            {"id": "b1", "kind": "barrel", "col": 12, "row": 6},
            {"id": "b2", "kind": "barrel", "col": 22, "row": 5},
        ],
        "pickups": [
            {"kind": "medkit", "col": 10, "row": 13},
            {"kind": "ammo", "col": 16, "row": 2},
            {"kind": "grenade", "col": 16, "row": 13},
        ],
    }

    w2 = rect_walls(9, 2, 10, 5) + rect_walls(9, 10, 10, 13) + rect_walls(17, 5, 18, 10)
    levels["story/02_act1_convoy.json"] = {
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
            {"speaker": "ENG. VANCE", "text": "Stay close to me! I can't cross this roadblock without cover."},
        ],
        "grid": make_grid(28, 16, w2),
        "player_spawns": [[3, 8], [3, 6], [3, 10], [5, 8]],
        "vip": {"col": 4, "row": 8, "waypoints": [[11, 8], [14, 3], [22, 3], [24, 8]]},
        "goal_zone": [24, 8, 84],
        "checkpoints": [[14, 8]],
        "enemies": [
            {"col": 13, "row": 6, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 75},
            {"col": 15, "row": 12, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 75},
            {"col": 21, "row": 4, "personality": "ambusher", "weapon": "shotgun", "sprite": "man_brown", "hp": 85},
            {"col": 23, "row": 12, "personality": "support", "weapon": "rifle", "sprite": "woman_green", "hp": 80},
            {"col": 25, "row": 6, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 85},
        ],
        "props": [
            {"id": "c1", "kind": "crate", "col": 12, "row": 8},
            {"id": "b1", "kind": "barrel", "col": 20, "row": 6},
            {"id": "t1", "kind": "trap", "col": 15, "row": 4},
        ],
        "pickups": [
            {"kind": "medkit", "col": 13, "row": 2},
            {"kind": "ammo", "col": 20, "row": 13},
        ],
    }

    w3 = rect_walls(6, 4, 7, 5) + rect_walls(16, 4, 17, 5) + rect_walls(6, 10, 7, 11) + rect_walls(16, 10, 17, 11)
    levels["story/03_act1_relay.json"] = {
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
            {"speaker": "COMMANDER VEX", "text": "Stand inside the green Relay Zone for 22 seconds to finish the uplink!"},
        ],
        "grid": make_grid(24, 16, w3),
        "player_spawns": [[12, 8], [11, 8], [12, 7], [11, 7]],
        "goal_zone": [12, 8, 110],
        "checkpoints": [[12, 8]],
        "enemies": [
            {"col": 3, "row": 3, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 80},
            {"col": 20, "row": 3, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 80},
            {"col": 3, "row": 12, "personality": "ambusher", "weapon": "shotgun", "sprite": "man_brown", "hp": 85},
            {"col": 20, "row": 12, "personality": "support", "weapon": "rifle", "sprite": "woman_green", "hp": 80},
            {"col": 12, "row": 2, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 80},
            {"col": 12, "row": 13, "personality": "rusher", "weapon": "shotgun", "sprite": "zombie", "hp": 85},
        ],
        "props": [
            {"id": "c1", "kind": "crate", "col": 9, "row": 8},
            {"id": "c2", "kind": "crate", "col": 14, "row": 8},
            {"id": "b1", "kind": "barrel", "col": 5, "row": 8},
            {"id": "b2", "kind": "barrel", "col": 18, "row": 8},
        ],
        "pickups": [
            {"kind": "medkit", "col": 12, "row": 5},
            {"kind": "ammo", "col": 12, "row": 10},
            {"kind": "overclock", "col": 9, "row": 6},
        ],
    }

    w4 = rect_walls(6, 4, 7, 5) + rect_walls(16, 4, 17, 5) + rect_walls(6, 10, 7, 11) + rect_walls(16, 10, 17, 11)
    levels["story/04_act1_boss_warden.json"] = {
        "id": "story_04_boss_warden",
        "name": "1-4: BOSS — WARDEN MK-IV",
        "act": 1,
        "level_index": 4,
        "objective": "eliminate",
        "theme": "industrial",
        "music": "boss",
        "combat_music": "boss",
        "par_time": 95,
        "arena_events": True,
        "dialogue": [
            {"speaker": "WARDEN MK-IV", "text": "INTRUDER DETECTED. ENGAGING THREE-PHASE EXTERMINATION PROTOCOL."},
            {"speaker": "COMMANDER VEX", "text": "Watch its radial bursts on phase shifts! Use cover and Overclock!"},
        ],
        "grid": make_grid(24, 16, w4),
        "player_spawns": [[3, 8], [3, 6], [3, 10], [4, 8]],
        "checkpoints": [[3, 8]],
        "enemies": [
            {"col": 18, "row": 3, "personality": "support", "weapon": "smg", "sprite": "hitman", "hp": 70},
            {"col": 18, "row": 12, "personality": "support", "weapon": "smg", "sprite": "hitman", "hp": 70},
        ],
        "boss": {"col": 19, "row": 8, "name": "WARDEN MK-IV", "hp": 580, "weapon": "rifle", "sprite": "robot"},
        "props": [
            {"id": "b1", "kind": "barrel", "col": 12, "row": 5},
            {"id": "b2", "kind": "barrel", "col": 12, "row": 10},
            {"id": "c1", "kind": "crate", "col": 10, "row": 8},
            {"id": "c2", "kind": "crate", "col": 14, "row": 8},
        ],
        "pickups": [
            {"kind": "medkit", "col": 4, "row": 3},
            {"kind": "medkit", "col": 4, "row": 12},
            {"kind": "ammo", "col": 12, "row": 2},
            {"kind": "overclock", "col": 12, "row": 13},
        ],
    }

    # === ACT 2: BLACKSITE LABYRINTH ===
    # Level 5 features an Echo Pressure-Switch Puzzle!
    w5 = rect_walls(12, 1, 12, 6) + rect_walls(12, 9, 12, 14) + rect_walls(18, 4, 18, 11)
    levels["story/05_act2_ghost_gate.json"] = {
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
            {"speaker": "COMMANDER VEX", "text": "Stand on the switch, wait for your Echo to replicate your position, then dash through the open gate!"},
        ],
        "grid": make_grid(26, 16, w5),
        "player_spawns": [[3, 8], [3, 6], [3, 10], [4, 8]],
        "goal_zone": [23, 8, 80],
        "checkpoints": [[14, 8]],
        "enemies": [
            {"col": 9, "row": 3, "personality": "ambusher", "weapon": "shotgun", "sprite": "robot", "hp": 80},
            {"col": 15, "row": 4, "personality": "sniper", "weapon": "rifle", "sprite": "hitman", "hp": 80},
            {"col": 15, "row": 12, "personality": "rusher", "weapon": "smg", "sprite": "man_brown", "hp": 85},
            {"col": 22, "row": 5, "personality": "support", "weapon": "rifle", "sprite": "robot", "hp": 90},
        ],
        "props": [
            {"id": "sw1", "kind": "switch", "col": 8, "row": 8, "target_id": "gate1"},
            {"id": "gate1", "kind": "door", "col": 12, "row": 7, "locked_by": "sw1", "orientation": "v"},
            {"id": "c1", "kind": "crate", "col": 15, "row": 8},
            {"id": "b1", "kind": "barrel", "col": 20, "row": 8},
        ],
        "pickups": [
            {"kind": "medkit", "col": 6, "row": 13},
            {"kind": "ammo", "col": 16, "row": 13},
        ],
    }

    w6 = rect_walls(6, 3, 6, 7) + rect_walls(12, 8, 12, 13) + rect_walls(18, 2, 18, 8)
    levels["story/06_act2_blackout.json"] = {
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
        "grid": make_grid(26, 16, w6),
        "player_spawns": [[2, 8], [2, 6], [2, 10], [4, 8]],
        "checkpoints": [[13, 6]],
        "enemies": [
            {"col": 9, "row": 4, "personality": "ambusher", "weapon": "shotgun", "sprite": "zombie", "hp": 85},
            {"col": 9, "row": 12, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 85},
            {"col": 15, "row": 3, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 90},
            {"col": 15, "row": 12, "personality": "support", "weapon": "rifle", "sprite": "woman_green", "hp": 85},
            {"col": 22, "row": 5, "personality": "rusher", "weapon": "shotgun", "sprite": "robot", "hp": 95},
            {"col": 22, "row": 12, "personality": "ambusher", "weapon": "rifle", "sprite": "hitman", "hp": 95},
        ],
        "props": [
            {"id": "b1", "kind": "barrel", "col": 10, "row": 8},
            {"id": "b2", "kind": "barrel", "col": 20, "row": 9},
            {"id": "t1", "kind": "trap", "col": 15, "row": 7},
            {"id": "c1", "kind": "crate", "col": 8, "row": 8},
        ],
        "pickups": [
            {"kind": "medkit", "col": 13, "row": 2},
            {"kind": "ammo", "col": 13, "row": 13},
            {"kind": "grenade", "col": 21, "row": 8},
        ],
    }

    w7 = rect_walls(8, 2, 8, 6) + rect_walls(14, 9, 14, 13) + rect_walls(20, 2, 20, 6)
    levels["story/07_act2_extraction.json"] = {
        "id": "story_07_extraction",
        "name": "2-3: DATA COURIER",
        "act": 2,
        "level_index": 7,
        "objective": "escort",
        "theme": "industrial",
        "music": "calm",
        "combat_music": "combat",
        "par_time": 90,
        "arena_events": True,
        "dialogue": [
            {"speaker": "COURIER", "text": "I have the encrypted core schematics—escort me to the helipad!"},
        ],
        "grid": make_grid(28, 16, w7),
        "player_spawns": [[3, 12], [3, 10], [4, 12], [4, 10]],
        "vip": {"col": 4, "row": 11, "waypoints": [[11, 11], [11, 4], [24, 4], [25, 11]]},
        "goal_zone": [25, 11, 84],
        "checkpoints": [[12, 5]],
        "enemies": [
            {"col": 11, "row": 7, "personality": "rusher", "weapon": "smg", "sprite": "hitman", "hp": 85},
            {"col": 16, "row": 4, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 90},
            {"col": 18, "row": 11, "personality": "ambusher", "weapon": "shotgun", "sprite": "man_brown", "hp": 90},
            {"col": 23, "row": 6, "personality": "support", "weapon": "rifle", "sprite": "woman_green", "hp": 90},
            {"col": 24, "row": 13, "personality": "rusher", "weapon": "smg", "sprite": "robot", "hp": 95},
        ],
        "props": [
            {"id": "c1", "kind": "crate", "col": 12, "row": 8},
            {"id": "b1", "kind": "barrel", "col": 22, "row": 9},
        ],
        "pickups": [
            {"kind": "medkit", "col": 12, "row": 3},
            {"kind": "overclock", "col": 22, "row": 3},
        ],
    }

    w8 = rect_walls(7, 3, 8, 4) + rect_walls(15, 3, 16, 4) + rect_walls(7, 11, 8, 12) + rect_walls(15, 11, 16, 12) + rect_walls(11, 7, 12, 8)
    levels["story/08_act2_boss_spectre.json"] = {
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
        "grid": make_grid(24, 16, w8),
        "player_spawns": [[3, 8], [3, 6], [3, 10], [4, 8]],
        "checkpoints": [[3, 8]],
        "enemies": [
            {"col": 19, "row": 3, "personality": "ambusher", "weapon": "shotgun", "sprite": "hitman", "hp": 80},
            {"col": 19, "row": 12, "personality": "sniper", "weapon": "rifle", "sprite": "hitman", "hp": 80},
        ],
        "boss": {"col": 20, "row": 8, "name": "SPECTRE ZERO", "hp": 720, "weapon": "smg", "sprite": "hitman"},
        "props": [
            {"id": "b1", "kind": "barrel", "col": 11, "row": 4},
            {"id": "b2", "kind": "barrel", "col": 11, "row": 11},
            {"id": "t1", "kind": "trap", "col": 16, "row": 8},
        ],
        "pickups": [
            {"kind": "medkit", "col": 4, "row": 2},
            {"kind": "medkit", "col": 4, "row": 13},
            {"kind": "ammo", "col": 18, "row": 6},
            {"kind": "overclock", "col": 18, "row": 9},
        ],
    }

    # === ACT 3: THE CRUCIBLE FOUNDRY ===
    w9 = rect_walls(5, 4, 6, 5) + rect_walls(17, 4, 18, 5) + rect_walls(5, 10, 6, 11) + rect_walls(17, 10, 18, 11)
    levels["story/09_act3_lockdown.json"] = {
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
            {"speaker": "COMMANDER VEX", "text": "Act 3: The Crucible Foundry. Override the blast doors by holding the central console!"},
        ],
        "grid": make_grid(24, 16, w9),
        "player_spawns": [[12, 8], [11, 8], [12, 7], [11, 7]],
        "goal_zone": [12, 8, 115],
        "checkpoints": [[12, 8]],
        "enemies": [
            {"col": 3, "row": 3, "personality": "rusher", "weapon": "shotgun", "sprite": "robot", "hp": 95},
            {"col": 20, "row": 3, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 95},
            {"col": 3, "row": 12, "personality": "ambusher", "weapon": "smg", "sprite": "hitman", "hp": 95},
            {"col": 20, "row": 12, "personality": "support", "weapon": "rocket", "sprite": "robot", "hp": 105},
            {"col": 12, "row": 2, "personality": "rusher", "weapon": "rifle", "sprite": "man_brown", "hp": 95},
            {"col": 12, "row": 13, "personality": "rusher", "weapon": "shotgun", "sprite": "zombie", "hp": 100},
        ],
        "props": [
            {"id": "c1", "kind": "crate", "col": 9, "row": 8},
            {"id": "c2", "kind": "crate", "col": 14, "row": 8},
            {"id": "b1", "kind": "barrel", "col": 7, "row": 8},
            {"id": "b2", "kind": "barrel", "col": 16, "row": 8},
        ],
        "pickups": [
            {"kind": "medkit", "col": 12, "row": 4},
            {"kind": "ammo", "col": 12, "row": 11},
            {"kind": "grenade", "col": 8, "row": 12},
        ],
    }

    w10 = rect_walls(7, 2, 7, 10) + rect_walls(14, 5, 14, 13) + rect_walls(21, 2, 21, 10)
    levels["story/10_act3_sabotage.json"] = {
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
            {"speaker": "INTEL", "text": "Weave through the foundry baffles and plant the charge at the far vault."},
        ],
        "grid": make_grid(28, 16, w10),
        "player_spawns": [[3, 4], [3, 6], [4, 4], [4, 6]],
        "goal_zone": [25, 4, 84],
        "checkpoints": [[11, 12], [18, 3]],
        "enemies": [
            {"col": 10, "row": 12, "personality": "ambusher", "weapon": "shotgun", "sprite": "hitman", "hp": 95},
            {"col": 11, "row": 4, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 95},
            {"col": 17, "row": 4, "personality": "rusher", "weapon": "smg", "sprite": "robot", "hp": 100},
            {"col": 18, "row": 12, "personality": "support", "weapon": "rifle", "sprite": "woman_green", "hp": 95},
            {"col": 24, "row": 12, "personality": "ambusher", "weapon": "shotgun", "sprite": "robot", "hp": 105},
            {"col": 25, "row": 6, "personality": "rusher", "weapon": "rocket", "sprite": "robot", "hp": 110},
        ],
        "props": [
            {"id": "b1", "kind": "barrel", "col": 10, "row": 9},
            {"id": "b2", "kind": "barrel", "col": 18, "row": 8},
            {"id": "t1", "kind": "trap", "col": 11, "row": 13},
            {"id": "t2", "kind": "trap", "col": 23, "row": 12},
        ],
        "pickups": [
            {"kind": "medkit", "col": 10, "row": 2},
            {"kind": "ammo", "col": 17, "row": 13},
            {"kind": "overclock", "col": 24, "row": 13},
        ],
    }

    w11 = rect_walls(9, 4, 10, 11) + rect_walls(17, 2, 18, 7) + rect_walls(17, 10, 18, 13)
    levels["story/11_act3_gauntlet.json"] = {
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
            {"speaker": "COMMANDER VEX", "text": "Charges armed! Sprint to the eastern extraction airlock!"},
        ],
        "grid": make_grid(28, 16, w11),
        "player_spawns": [[3, 8], [3, 6], [3, 10], [4, 8]],
        "goal_zone": [25, 8, 86],
        "checkpoints": [[14, 8]],
        "enemies": [
            {"col": 13, "row": 3, "personality": "rusher", "weapon": "smg", "sprite": "robot", "hp": 95},
            {"col": 13, "row": 12, "personality": "rusher", "weapon": "shotgun", "sprite": "hitman", "hp": 95},
            {"col": 21, "row": 4, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 100},
            {"col": 21, "row": 12, "personality": "support", "weapon": "rifle", "sprite": "robot", "hp": 100},
            {"col": 24, "row": 8, "personality": "ambusher", "weapon": "rocket", "sprite": "robot", "hp": 110},
        ],
        "props": [
            {"id": "b1", "kind": "barrel", "col": 13, "row": 8},
            {"id": "b2", "kind": "barrel", "col": 22, "row": 8},
            {"id": "c1", "kind": "crate", "col": 15, "row": 8},
        ],
        "pickups": [
            {"kind": "medkit", "col": 14, "row": 2},
            {"kind": "overclock", "col": 14, "row": 13},
        ],
    }

    w12 = rect_walls(6, 4, 7, 5) + rect_walls(18, 4, 19, 5) + rect_walls(6, 10, 7, 11) + rect_walls(18, 10, 19, 11)
    levels["story/12_act3_boss_inferno.json"] = {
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
            {"speaker": "COMMANDER VEX", "text": "Everything you've learned—Echoes, Overclock, Rockets. Take Inferno down!"},
        ],
        "grid": make_grid(26, 16, w12),
        "player_spawns": [[3, 8], [3, 6], [3, 10], [4, 8]],
        "checkpoints": [[3, 8]],
        "enemies": [
            {"col": 20, "row": 2, "personality": "sniper", "weapon": "rifle", "sprite": "robot", "hp": 90},
            {"col": 20, "row": 13, "personality": "rusher", "weapon": "shotgun", "sprite": "hitman", "hp": 90},
        ],
        "boss": {"col": 21, "row": 8, "name": "OVERLORD INFERNO", "hp": 920, "weapon": "rocket", "sprite": "robot"},
        "props": [
            {"id": "b1", "kind": "barrel", "col": 12, "row": 4},
            {"id": "b2", "kind": "barrel", "col": 12, "row": 11},
            {"id": "c1", "kind": "crate", "col": 10, "row": 8},
            {"id": "c2", "kind": "crate", "col": 15, "row": 8},
        ],
        "pickups": [
            {"kind": "medkit", "col": 4, "row": 2},
            {"kind": "medkit", "col": 4, "row": 13},
            {"kind": "ammo", "col": 13, "row": 2},
            {"kind": "ammo", "col": 13, "row": 13},
            {"kind": "overclock", "col": 13, "row": 8},
        ],
    }

    # === VERSUS & ENDLESS ARENAS ===
    wf = rect_walls(5, 4, 6, 5) + rect_walls(17, 4, 18, 5) + rect_walls(5, 10, 6, 11) + rect_walls(17, 10, 18, 11) + rect_walls(11, 3, 12, 3) + rect_walls(11, 12, 12, 12)
    levels["versus_foundry.json"] = {
        "id": "versus_foundry",
        "name": "FOUNDRY YARD",
        "act": 0,
        "level_index": 0,
        "objective": "eliminate",
        "theme": "foundry",
        "music": "calm",
        "combat_music": "combat",
        "arena_events": True,
        "grid": make_grid(24, 16, wf),
        "player_spawns": [[3, 3], [20, 12], [20, 3], [3, 12]],
        "goal_zone": [12, 8, 95],
        "enemies": [
            {"col": 12, "row": 5, "personality": "rusher", "weapon": "smg"},
            {"col": 12, "row": 10, "personality": "sniper", "weapon": "rifle"},
            {"col": 8, "row": 8, "personality": "ambusher", "weapon": "shotgun"},
            {"col": 16, "row": 8, "personality": "support", "weapon": "rifle"},
        ],
        "props": [
            {"id": "c1", "kind": "crate", "col": 9, "row": 8},
            {"id": "c2", "kind": "crate", "col": 14, "row": 8},
            {"id": "b1", "kind": "barrel", "col": 12, "row": 6},
            {"id": "b2", "kind": "barrel", "col": 12, "row": 9},
        ],
        "pickups": [
            {"kind": "medkit", "col": 12, "row": 2},
            {"kind": "medkit", "col": 12, "row": 13},
            {"kind": "ammo", "col": 3, "row": 8},
            {"kind": "ammo", "col": 20, "row": 8},
            {"kind": "overclock", "col": 12, "row": 8},
        ],
    }

    wl = rect_walls(6, 3, 6, 6) + rect_walls(17, 3, 17, 6) + rect_walls(6, 9, 6, 12) + rect_walls(17, 9, 17, 12) + rect_walls(11, 7, 12, 8)
    levels["versus_lab.json"] = {
        "id": "versus_lab",
        "name": "BLACKOUT LAB",
        "act": 0,
        "level_index": 0,
        "objective": "eliminate",
        "theme": "lab",
        "music": "calm",
        "combat_music": "combat",
        "arena_events": True,
        "grid": make_grid(24, 16, wl),
        "player_spawns": [[3, 8], [20, 8], [12, 3], [12, 12]],
        "goal_zone": [12, 5, 85],
        "enemies": [
            {"col": 9, "row": 4, "personality": "ambusher", "weapon": "shotgun"},
            {"col": 14, "row": 11, "personality": "sniper", "weapon": "rifle"},
            {"col": 9, "row": 11, "personality": "rusher", "weapon": "smg"},
            {"col": 14, "row": 4, "personality": "support", "weapon": "rifle"},
        ],
        "props": [
            {"id": "b1", "kind": "barrel", "col": 9, "row": 7},
            {"id": "b2", "kind": "barrel", "col": 14, "row": 8},
            {"id": "t1", "kind": "trap", "col": 12, "row": 10},
        ],
        "pickups": [
            {"kind": "medkit", "col": 3, "row": 3},
            {"kind": "medkit", "col": 20, "row": 12},
            {"kind": "grenade", "col": 12, "row": 5},
        ],
    }

    we = (
        rect_walls(6, 4, 7, 5)
        + rect_walls(20, 4, 21, 5)
        + rect_walls(6, 12, 7, 13)
        + rect_walls(20, 12, 21, 13)
        + rect_walls(13, 4, 14, 4)
        + rect_walls(13, 13, 14, 13)
    )
    levels["endless_arena.json"] = {
        "id": "endless_crucible",
        "name": "ENDLESS CRUCIBLE",
        "act": 0,
        "level_index": 0,
        "objective": "eliminate",
        "theme": "industrial",
        "music": "endless",
        "combat_music": "endless",
        "arena_events": True,
        "grid": make_grid(28, 18, we),
        "player_spawns": [[14, 9], [13, 9], [14, 8], [13, 8]],
        "enemies": [],
        "props": [
            {"id": "c1", "kind": "crate", "col": 10, "row": 9},
            {"id": "c2", "kind": "crate", "col": 17, "row": 9},
            {"id": "b1", "kind": "barrel", "col": 10, "row": 6},
            {"id": "b2", "kind": "barrel", "col": 17, "row": 11},
            {"id": "b3", "kind": "barrel", "col": 17, "row": 6},
            {"id": "b4", "kind": "barrel", "col": 10, "row": 11},
            {"id": "t1", "kind": "trap", "col": 14, "row": 6},
        ],
        "pickups": [
            {"kind": "medkit", "col": 4, "row": 9},
            {"kind": "medkit", "col": 23, "row": 9},
            {"kind": "ammo", "col": 14, "row": 2},
            {"kind": "ammo", "col": 14, "row": 15},
            {"kind": "overclock", "col": 14, "row": 11},
        ],
    }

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
            print(f"OK {rel} ({lm.cols}x{lm.rows}, obj={lm.objective})")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
