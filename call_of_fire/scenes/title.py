"""Title screen with animated tactical preview, mouse/keyboard/gamepad navigation."""

from __future__ import annotations

import math
from typing import Any
import pygame

from call_of_fire.core.config import (
    GAME_TITLE,
    UI_ACCENT,
    UI_ACCENT_BRIGHT,
    UI_BG,
    UI_CYAN,
    UI_PANEL,
    UI_TEXT,
    UI_TEXT_DIM,
)
from call_of_fire.scenes.base import Scene
from call_of_fire.ui.widgets import Button, MenuNav


class TitleScene(Scene):
    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.t = 0.0
        self.nav = MenuNav([])
        self._build()

    def on_enter(self) -> None:
        self.app.audio.play_music("menu")

    def _build(self) -> None:
        cx = self.app.width // 2
        cy = self.app.height // 2
        bw, bh = 320, 50
        gap = 12
        y0 = cy - 40
        items = [
            Button(pygame.Rect(cx - bw // 2, y0 + 0 * (bh + gap), bw, bh), "PLAY", self._open_modes, accent=True),
            Button(pygame.Rect(cx - bw // 2, y0 + 1 * (bh + gap), bw, bh), "SETTINGS & CONTROLS", self._open_settings),
            Button(pygame.Rect(cx - bw // 2, y0 + 2 * (bh + gap), bw, bh), "CREDITS", self._open_credits),
            Button(pygame.Rect(cx - bw // 2, y0 + 3 * (bh + gap), bw, bh), "QUIT", self._quit),
        ]
        self.nav.set_items(items)

    def on_resize(self, width: int, height: int) -> None:
        self._build()

    def _open_modes(self) -> None:
        from call_of_fire.scenes.mode_select import ModeSelectScene
        self.app.push_scene(ModeSelectScene(self.app))

    def _open_settings(self) -> None:
        from call_of_fire.scenes.settings import SettingsScene
        self.app.push_scene(SettingsScene(self.app))

    def _open_credits(self) -> None:
        from call_of_fire.scenes.overlays import CreditsScene
        self.app.push_scene(CreditsScene(self.app))

    def _quit(self) -> None:
        self.app.running = False

    def handle_event(self, event: pygame.event.Event) -> None:
        self.nav.handle_event(event, self.app.audio)

    def update(self, dt: float) -> None:
        self.t += dt

    def render(self, surface: pygame.Surface) -> None:
        surface.fill(UI_BG)
        w, h = surface.get_size()

        # Subtle tactical grid backdrop
        grid_col = (22, 30, 44)
        for gx in range(0, w, 64):
            pygame.draw.line(surface, grid_col, (gx, 0), (gx, h), 1)
        for gy in range(0, h, 64):
            pygame.draw.line(surface, grid_col, (0, gy), (w, gy), 1)

        # Decorative Kenney operatives flanking the title
        sol = self.app.assets.get_rotated(
            self.app.assets.get_character("soldier", "machine", 2.1),
            math.sin(self.t * 1.4) * 14.0,
        )
        rob = self.app.assets.get_rotated(
            self.app.assets.get_character("robot", "silencer", 2.1),
            180.0 + math.cos(self.t * 1.2) * 14.0,
        )
        surface.blit(sol, (w // 4 - sol.get_width() // 2, h // 2 - sol.get_height() // 2))
        surface.blit(rob, (3 * w // 4 - rob.get_width() // 2, h // 2 - rob.get_height() // 2))

        # Title Banner
        ft = self.app.assets.get_font(62, "title")
        fsub = self.app.assets.get_font(18)
        fm = self.app.assets.get_font(18)
        fs = self.app.assets.get_font(13)

        glow = ft.render(GAME_TITLE, True, UI_ACCENT)
        main_t = ft.render(GAME_TITLE, True, UI_ACCENT_BRIGHT)
        surface.blit(glow, (w // 2 - glow.get_width() // 2 + 3, h // 5 - 32 + 3))
        surface.blit(main_t, (w // 2 - main_t.get_width() // 2, h // 5 - 32))

        sub = fsub.render("TACTICAL TOP-DOWN SHOOTER  |  ECHOES  |  OVERCLOCK  |  LIVING ARENA", True, UI_CYAN)
        surface.blit(sub, (w // 2 - sub.get_width() // 2, h // 5 + 42))

        self.nav.render(surface, fm)

        hint = fs.render("Navigate with Mouse, Arrow Keys / WASD + Enter, or Gamepad D-Pad + A", True, UI_TEXT_DIM)
        surface.blit(hint, (w // 2 - hint.get_width() // 2, h - 36))
