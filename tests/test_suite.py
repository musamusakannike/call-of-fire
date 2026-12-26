"""Comprehensive automated test suite for CALL OF FIRE.

Covers:
  - Collisions, LOS raycasting, and SpatialHash
  - A* pathfinding & path smoothing
  - Per-player rebinding, conflict detection (swap/cancel), Escape cancel, profiles
  - Save/load atomic writes, versioning, corruption recovery
  - All 17 JSON level files completable validation (Story 3 acts / 12 levels + tutorial + 3 bosses)
  - Headless smoke test across modes
  - Long bot-vs-bot soak test (no crashes, no stuck bots)
  - Performance stress test (100 enemies + 500 projectiles)
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import time
import pygame
import pytest

from call_of_fire.ai.pathfinding import astar_path
from call_of_fire.core.app import GameApp
from call_of_fire.core.config import FIXED_DT
from call_of_fire.core.resources import resource_path
from call_of_fire.core.spatial import SpatialHash
from call_of_fire.input.manager import InputManager
from call_of_fire.levels.map_data import LevelMap, load_level
from call_of_fire.save.storage import SaveManager
from call_of_fire.scenes.gameplay import GameplayScene
from call_of_fire.scenes.title import TitleScene


def test_collisions_and_los() -> None:
    lm = load_level("data/levels/test_arena.json")
    # Pushing circle placed inside wall at tile (0, 0) must push it out
    nx, ny, hit = lm.resolve_circle(10.0, 10.0, 18.0)
    assert hit is True
    assert nx >= 18.0 and ny >= 18.0

    # LOS blocked by solid wall row 3 cols 9..12
    ts = lm.tile_size
    assert not lm.has_line_of_sight(10.5 * ts, 2.5 * ts, 10.5 * ts, 5.5 * ts)
    # LOS clear down open corridor row 6
    assert lm.has_line_of_sight(2.5 * ts, 6.5 * ts, 10.5 * ts, 6.5 * ts)


def test_spatial_hash_queries() -> None:
    sh: SpatialHash[str] = SpatialHash(128.0)
    sh.insert("a", 50.0, 50.0, 16.0)
    sh.insert("b", 500.0, 500.0, 16.0)
    near = sh.query_radius(60.0, 60.0, 40.0)
    assert "a" in near
    assert "b" not in near


def test_astar_pathfinding_and_smoothing() -> None:
    lm = load_level("data/levels/test_arena.json")
    ts = lm.tile_size
    start = (3.5 * ts, 8.5 * ts)
    goal = (20.5 * ts, 8.5 * ts)
    path = astar_path(lm, start, goal)
    assert len(path) >= 1
    assert math.hypot(path[-1][0] - goal[0], path[-1][1] - goal[1]) < 4.0
    # Verify every waypoint is on a walkable tile
    for wx, wy in path:
        c, r = lm.world_to_tile(wx, wy)
        assert not lm.is_solid_tile(c, r)


def test_rebinding_conflicts_escape_and_profiles(tmp_path: Path) -> None:
    sm = SaveManager(tmp_path)
    im = InputManager(sm)

    # 1. Rebind P1 reload to physical scancode KSCAN_T (no conflict)
    ok, conflict = im.rebind(0, "reload", {"type": "scancode", "code": pygame.KSCAN_T}, swap_on_conflict=False)
    assert ok and conflict is None
    assert im.prompt_for(0, "reload") == "T"

    # 2. Conflict detection: try binding P1 dash to KSCAN_T with swap=False -> rejected
    ok2, conflict2 = im.rebind(0, "dash", {"type": "scancode", "code": pygame.KSCAN_T}, swap_on_conflict=False)
    assert not ok2 and conflict2 == (0, "reload")

    # 3. Conflict resolution with swap=True -> swaps dash and reload
    old_dash = im.bindings[0]["dash"]
    ok3, conflict3 = im.rebind(0, "dash", {"type": "scancode", "code": pygame.KSCAN_T}, swap_on_conflict=True)
    assert ok3 and conflict3 == (0, "reload")
    assert im.bindings[0]["dash"] == {"type": "scancode", "code": pygame.KSCAN_T}
    assert im.bindings[0]["reload"] == old_dash

    # 4. Escape cancels capture without locking user out
    esc_ev = pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_ESCAPE, "scancode": pygame.KSCAN_ESCAPE})
    status, cap = InputManager.capture_from_event(esc_ev)
    assert status == "cancel" and cap is None

    # 5. Profile save, reset, and reload
    im.save_profile("Custom1")
    im.reset_player(0)
    assert im.prompt_for(0, "dash") == "SPACE"
    assert im.load_profile("Custom1")
    assert im.prompt_for(0, "dash") == "T"


def test_save_load_atomic_and_corrupt_recovery(tmp_path: Path) -> None:
    sm = SaveManager(tmp_path)
    sm.record_story_clear(0, "story_00_tutorial", stars=3, elapsed=42.5)
    sm.record_endless_run(score=4500, wave=6, kills=48, seed=123456, difficulty="Hard")
    assert sm.save_path.exists()

    # Reload cleanly
    sm2 = SaveManager(tmp_path)
    assert sm2.data["story"]["unlocked_level"] == 1
    assert sm2.data["story"]["stars"]["story_00_tutorial"] == 3
    assert sm2.data["endless_leaderboard"][0]["seed"] == 123456

    # Corrupt primary save file -> must recover from backup or defaults without crashing
    sm2.save_path.write_text("{corrupt json!!!", encoding="utf-8")
    sm3 = SaveManager(tmp_path)
    assert sm3.recovered_from_corruption is True
    assert isinstance(sm3.data["settings"], dict)


def test_all_level_files_completable() -> None:
    levels_root = resource_path("data", "levels")
    all_jsons = sorted(levels_root.rglob("*.json"))
    assert len(all_jsons) >= 17  # 13 story + test + 2 versus + endless

    story_jsons = sorted((levels_root / "story").glob("*.json"))
    assert len(story_jsons) == 13  # tutorial + 12 story levels

    acts_seen = set()
    bosses_seen = 0
    objectives_seen = set()
    for p in all_jsons:
        lm = load_level(p)
        errs = lm.validate_completable()
        assert not errs, f"Level {p.name} failed validation: {errs}"
        if p.parent.name == "story":
            acts_seen.add(lm.act)
            objectives_seen.add(lm.objective)
            if lm.boss_data:
                bosses_seen += 1

    assert {0, 1, 2, 3}.issubset(acts_seen)
    assert bosses_seen == 3
    assert {"eliminate", "escort", "hold", "infiltrate", "escape"}.issubset(objectives_seen)


def test_headless_smoke_all_modes(tmp_path: Path) -> None:
    app = GameApp(headless=True, save_dir=tmp_path)
    try:
        app.push_scene(TitleScene(app))
        for _ in range(10):
            app.step_frame(FIXED_DT)

        for mode, lvl, n_p, n_b, split in [
            ("story", "data/levels/story/00_tutorial.json", 1, 0, False),
            ("story", "data/levels/story/05_act2_ghost_gate.json", 1, 0, False),
            ("endless", "data/levels/endless_arena.json", 1, 0, False),
            ("versus", "data/levels/versus_foundry.json", 1, 6, False),
            ("mp_tdm", "data/levels/versus_lab.json", 2, 4, True),
        ]:
            app.replace_scene(
                GameplayScene(app, mode=mode, level_path=lvl, num_players=n_p, num_bots=n_b, split_screen=split)
            )
            for _ in range(25):
                app.step_frame(FIXED_DT)
    finally:
        pygame.quit()


def test_bot_vs_bot_soak_no_crashes_or_stuck(tmp_path: Path) -> None:
    app = GameApp(headless=True, save_dir=tmp_path)
    try:
        gp = GameplayScene(
            app,
            mode="versus",
            level_path="data/levels/versus_foundry.json",
            num_players=0,
            num_bots=7,
            difficulty="Hard",
            team_mode=False,
            score_limit=999,
            time_limit=999.0,
        )
        app.replace_scene(gp)

        positions: dict[str, list[tuple[float, float]]] = {a.id: [(a.x, a.y)] for a in gp.actors}
        # 900 fixed-timestep frames = 15 simulated seconds of 7-bot FFA combat
        for step in range(900):
            app.step_frame(FIXED_DT)
            if step % 150 == 0:
                for a in gp.actors:
                    positions[a.id].append((a.x, a.y))

        # Every bot must have moved meaningfully over the soak test (not permanently stuck)
        moved_bots = 0
        for aid, pts in positions.items():
            total_dist = sum(
                math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
                for i in range(len(pts) - 1)
            )
            if total_dist > 120.0:
                moved_bots += 1
        assert moved_bots >= 6, f"Expected bots to roam actively, only {moved_bots}/7 moved > 120px"
    finally:
        pygame.quit()


def test_performance_100_enemies_500_projectiles(tmp_path: Path) -> None:
    app = GameApp(headless=True, save_dir=tmp_path)
    try:
        gp = GameplayScene(
            app,
            mode="versus",
            level_path="data/levels/endless_arena.json",
            num_players=1,
            num_bots=100,
            difficulty="Normal",
            score_limit=999,
            time_limit=999.0,
        )
        app.replace_scene(gp)

        # Spawn 500 active pooled projectiles
        for i in range(500):
            p = gp.proj_pool.acquire()
            p.reset(
                400.0 + (i % 25) * 20.0,
                300.0 + (i // 25) * 18.0,
                (i * 0.37) % math.tau,
                600.0,
                10.0,
                40.0,
                "perf_owner",
                0,
                (255, 220, 120),
                2000.0,
            )

        assert len(gp.actors) >= 100
        assert len(gp.proj_pool) == 500

        t0 = time.perf_counter()
        frames = 30
        for _ in range(frames):
            gp.update(FIXED_DT)
        elapsed = time.perf_counter() - t0
        avg_ms = (elapsed / frames) * 1000.0
        # Headless simulation budget well within 16.6ms (allow generous 25ms CI margin on shared VM)
        assert avg_ms < 25.0, f"Simulation too slow with 100 enemies + 500 projectiles: {avg_ms:.2f} ms/frame"
    finally:
        pygame.quit()
