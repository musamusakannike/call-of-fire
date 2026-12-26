"""Story Campaign Level Select screen showing 3 Acts, 12 levels + Tutorial, stars, and unlocks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import pygame

from call_of_fire.core.config import UI_ACCENT_BRIGHT, UI_BG, UI_CYAN, UI_TEXT_DIM
from call_of_fire.core.resources import resource_path
from call_of_fire.scenes.base import Scene
from call_of_fire.ui.widgets import Button, MenuNav


def discover_story_levels() -> list[dict[str, Any]]:
    story_dir = resource_path("data", "levels", "story")
    if not story_dir.exists():
        return []
    levels: list[dict[str, Any]] = []
    for p in sorted(story_dir.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        levels.append(
            {
                "id": d["id"],
                "name": d["name"],
                "act": int(d.get("act", 0)),
                "level_index": int(d.get("level_index", len(levels))),
                "objective": d.get("objective", "eliminate"),
                "path": str(Path("data") / "levels" / "story" / p.name),
            }
        )
    levels.sort(key=lambda x: x["level_index"])
    return levels


class LevelSelectScene(Scene):
    def __init__(self, app: Any, num_players: int = 1) -> None:
        super().__init__(app)
        self.num_players = num_players
        self.levels = discover_story_levels()
        self.nav = MenuNav([], on_back=self._back)
        self._build()

    def _build(self) -> None:
        w, h = self.app.width, self.app.height
        story_save = self.app.save_manager.data.get("story", {})
        unlocked = int(story_save.get("unlocked_level", 0))
        stars_map = story_save.get("stars", {})

        cols = 3
        gap_x, gap_y = 16, 12
        bw = min(360, (w - 120 - gap_x * (cols - 1)) // cols)
        bh = 62
        start_x = (w - (bw * cols + gap_x * (cols - 1))) // 2
        start_y = 96

        items = []
        for idx, lv in enumerate(self.levels):
            r, c = divmod(idx, cols)
            rect = pygame.Rect(start_x + c * (bw + gap_x), start_y + r * (bh + gap_y), bw, bh)
            is_unlocked = idx <= unlocked
            st = int(stars_map.get(lv["id"], 0))
            star_str = ("*" * st + "-" * (3 - st)) if st else "NEW"
            act_lbl = "TUTORIAL" if lv["act"] == 0 else f"ACT {lv['act']}"
            sub = f"{act_lbl} | {lv['objective'].upper()} | {star_str}" if is_unlocked else "LOCKED — CLEAR PREVIOUS"
            btn = Button(
                rect,
                lv["name"],
                lambda path=lv["path"]: self._launch(path),
                subtitle=sub,
                accent=(idx == unlocked),
            )
            btn.enabled = is_unlocked
            items.append(btn)

        items.append(
            Button(pygame.Rect(w // 2 - 140, h - 68, 280, 44), "BACK", self._back)
        )
        self.nav.set_items(items)

    def on_resize(self, width: int, height: int) -> None:
        self._build()

    def _launch(self, path: str) -> None:
        from call_of_fire.scenes.gameplay import GameplayScene
        mode = "coop_story" if self.num_players > 1 else "story"
        self.app.replace_scene(
            GameplayScene(self.app, mode=mode, level_path=path, num_players=self.num_players)
        )

    def _back(self) -> None:
        self.app.pop_scene()

    def handle_event(self, event: pygame.event.Event) -> None:
        self.nav.handle_event(event, self.app.audio)

    def render(self, surface: pygame.Surface) -> None:
        surface.fill(UI_BG)
        ft = self.app.assets.get_font(34, "title")
        fm = self.app.assets.get_font(15)
        t = ft.render(
            f"STORY CAMPAIGN ({self.num_players}P)" if self.num_players > 1 else "STORY CAMPAIGN",
            True,
            UI_ACCENT_BRIGHT,
        )
        surface.blit(t, (self.app.width // 2 - t.get_width() // 2, 32))
        self.nav.render(surface, fm)
