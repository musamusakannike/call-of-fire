#!/usr/bin/env python3
"""CALL OF FIRE — Main entrypoint."""

from __future__ import annotations

import argparse
import sys

from call_of_fire.core.app import GameApp


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="CALL OF FIRE — Top-Down Tactical Shooter")
    parser.add_argument("--headless", action="store_true", help="Run without display/audio")
    parser.add_argument("--scene", default="title", help="Initial scene: title, test, versus, endless, story, settings, controls, split")
    parser.add_argument("--level", default="data/levels/test_arena.json", help="Level JSON path for direct launch")
    parser.add_argument("--debug-ai", action="store_true", help="Enable F3 AI debug overlay on start")
    parser.add_argument("--screenshot", default=None, help="Save screenshot PNG at --screenshot-frame")
    parser.add_argument("--screenshot-frame", type=int, default=20, help="Frame index to capture screenshot")
    parser.add_argument("--max-frames", type=int, default=None, help="Stop automatically after N frames")
    # parse_known_args ignores macOS Finder/LaunchServices -psn_0_* arguments
    args, _ = parser.parse_known_args(argv)
    return args


def _write_early_crash(exc: BaseException) -> None:
    try:
        import time
        import traceback
        from call_of_fire.save.storage import get_user_data_dir

        log_path = get_user_data_dir() / "crash.log"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"\n=== STARTUP CRASH {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
            f.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    try:
        args = parse_args(argv)
        app = GameApp(headless=args.headless)

        from call_of_fire.scenes.gameplay import GameplayScene
        from call_of_fire.scenes.overlays import PauseScene

        app.set_pause_factory(lambda a, reason="PAUSED": PauseScene(a, reason))

        if args.scene == "test":
            sc = GameplayScene(app, mode="story", level_path=args.level, num_players=1)
            sc.debug_overlay = args.debug_ai
            app.push_scene(sc)
        elif args.scene == "versus":
            sc = GameplayScene(app, mode="versus", level_path=args.level, num_players=1, num_bots=5)
            sc.debug_overlay = args.debug_ai
            app.push_scene(sc)
        elif args.scene == "split":
            sc = GameplayScene(app, mode="mp_tdm", level_path=args.level, num_players=2, num_bots=4, split_screen=True)
            sc.debug_overlay = args.debug_ai
            app.push_scene(sc)
        elif args.scene == "endless":
            sc = GameplayScene(app, mode="endless", level_path=args.level, num_players=1)
            sc.debug_overlay = args.debug_ai
            app.push_scene(sc)
        elif args.scene == "settings":
            from call_of_fire.scenes.settings import SettingsScene
            app.push_scene(SettingsScene(app))
        elif args.scene == "controls":
            from call_of_fire.scenes.settings import SettingsScene
            app.push_scene(SettingsScene(app, start_tab="controls"))
        else:
            from call_of_fire.scenes.title import TitleScene
            app.push_scene(TitleScene(app))

        app.run(
            max_frames=args.max_frames,
            screenshot_path=args.screenshot,
            screenshot_frame=args.screenshot_frame,
        )
        return 0
    except Exception as exc:
        _write_early_crash(exc)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
