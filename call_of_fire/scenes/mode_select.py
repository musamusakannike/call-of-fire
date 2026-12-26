"""Mode Select screen: Story, Endless, Versus AI, and Local Multiplayer."""

from __future__ import annotations

from typing import Any
import pygame

from call_of_fire.core.config import UI_ACCENT_BRIGHT, UI_BG, UI_CYAN, UI_TEXT_DIM
from call_of_fire.scenes.base import Scene
from call_of_fire.ui.widgets import Button, MenuNav


class ModeSelectScene(Scene):
    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.nav = MenuNav([], on_back=self._back)
        self._build()

    def _build(self) -> None:
        cx, cy = self.app.width // 2, self.app.height // 2
        bw, bh = 460, 68
        gap = 16
        y0 = cy - 170
        items = [
            Button(
                pygame.Rect(cx - bw // 2, y0 + 0 * (bh + gap), bw, bh),
                "STORY CAMPAIGN",
                self._story,
                subtitle="3 Acts, 12 Levels + Tutorial, 3 Multi-Phase Bosses & Echo Puzzles",
                accent=True,
            ),
            Button(
                pygame.Rect(cx - bw // 2, y0 + 1 * (bh + gap), bw, bh),
                "ENDLESS SURVIVAL",
                self._endless,
                subtitle="AI Director Waves, 1-of-3 Upgrades, Elites, Corrupted Echoes & Leaderboard",
            ),
            Button(
                pygame.Rect(cx - bw // 2, y0 + 2 * (bh + gap), bw, bh),
                "VERSUS AI",
                self._versus,
                subtitle="1 to 7 Bots, FFA or Teams, Easy to Nightmare Tactical AI",
            ),
            Button(
                pygame.Rect(cx - bw // 2, y0 + 3 * (bh + gap), bw, bh),
                "LOCAL MULTIPLAYER (2-4P)",
                self._local_mp,
                subtitle="Deathmatch, TDM, King of the Hill, Co-op Story & Co-op Endless",
            ),
            Button(
                pygame.Rect(cx - 140, y0 + 4 * (bh + gap) + 8, 280, 46),
                "BACK",
                self._back,
            ),
        ]
        self.nav.set_items(items)

    def on_resize(self, width: int, height: int) -> None:
        self._build()

    def _story(self) -> None:
        from call_of_fire.scenes.level_select import LevelSelectScene
        self.app.push_scene(LevelSelectScene(self.app, num_players=1))

    def _endless(self) -> None:
        from call_of_fire.scenes.lobby import LobbyScene
        self.app.push_scene(LobbyScene(self.app, preset="endless"))

    def _versus(self) -> None:
        from call_of_fire.scenes.lobby import LobbyScene
        self.app.push_scene(LobbyScene(self.app, preset="versus"))

    def _local_mp(self) -> None:
        from call_of_fire.scenes.lobby import LobbyScene
        self.app.push_scene(LobbyScene(self.app, preset="local_mp"))

    def _back(self) -> None:
        self.app.pop_scene()

    def handle_event(self, event: pygame.event.Event) -> None:
        self.nav.handle_event(event, self.app.audio)

    def render(self, surface: pygame.Surface) -> None:
        surface.fill(UI_BG)
        ft = self.app.assets.get_font(36, "title")
        fm = self.app.assets.get_font(19)
        t = ft.render("SELECT GAME MODE", True, UI_ACCENT_BRIGHT)
        surface.blit(t, (self.app.width // 2 - t.get_width() // 2, 46))
        self.nav.render(surface, fm)
