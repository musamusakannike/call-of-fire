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
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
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


if __name__ == "__main__":
    raise SystemExit(main())
