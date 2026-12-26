"""Overlay scenes: Pause, Results, Endless Upgrade Picker, and Credits."""

from __future__ import annotations

from typing import Any
import pygame

from call_of_fire.core.config import (
    UI_ACCENT,
    UI_ACCENT_BRIGHT,
    UI_BG,
    UI_BORDER,
    UI_CYAN,
    UI_DANGER,
    UI_PANEL,
    UI_SUCCESS,
    UI_TEXT,
    UI_TEXT_DIM,
)
from call_of_fire.core.resources import resource_path
from call_of_fire.scenes.base import Scene
from call_of_fire.ui.widgets import Button, MenuNav


class PauseScene(Scene):
    transparent = True

    def __init__(self, app: Any, reason: str = "PAUSED") -> None:
        super().__init__(app)
        self.reason = reason
        self.nav = MenuNav([], on_back=self._resume)
        self._build()

    def _build(self) -> None:
        cx, cy = self.app.width // 2, self.app.height // 2
        bw, bh = 320, 48
        items = [
            Button(pygame.Rect(cx - bw // 2, cy - 80, bw, bh), "RESUME", self._resume, accent=True),
            Button(pygame.Rect(cx - bw // 2, cy - 18, bw, bh), "SETTINGS & CONTROLS", self._open_settings),
            Button(pygame.Rect(cx - bw // 2, cy + 44, bw, bh), "RESTART MISSION", self._restart),
            Button(pygame.Rect(cx - bw // 2, cy + 106, bw, bh), "QUIT TO TITLE", self._quit_title),
        ]
        self.nav.set_items(items)

    def on_resize(self, width: int, height: int) -> None:
        self._build()

    def _resume(self) -> None:
        self.app.pop_scene()

    def _open_settings(self) -> None:
        from call_of_fire.scenes.settings import SettingsScene
        self.app.push_scene(SettingsScene(self.app))

    def _restart(self) -> None:
        from call_of_fire.scenes.gameplay import GameplayScene
        # Find gameplay scene underneath
        gp = next((s for s in reversed(self.app.scenes) if isinstance(s, GameplayScene)), None)
        if gp:
            new_gp = GameplayScene(
                self.app,
                mode=gp.mode,
                level_path=gp.level_path,
                num_players=gp.num_players,
                num_bots=gp.num_bots,
                difficulty=gp.difficulty,
                team_mode=gp.team_mode,
                score_limit=gp.score_limit,
                time_limit=gp.time_limit,
                split_screen=gp.split_screen,
            )
            self.app.replace_scene(new_gp)

    def _quit_title(self) -> None:
        from call_of_fire.scenes.title import TitleScene
        self.app.replace_scene(TitleScene(self.app))

    def handle_event(self, event: pygame.event.Event) -> None:
        self.nav.handle_event(event, self.app.audio)

    def render(self, surface: pygame.Surface) -> None:
        dim = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        dim.fill((6, 10, 18, 175))
        surface.blit(dim, (0, 0))

        cx, cy = self.app.width // 2, self.app.height // 2
        box = pygame.Rect(cx - 210, cy - 165, 420, 355)
        pygame.draw.rect(surface, UI_PANEL, box, border_radius=12)
        pygame.draw.rect(surface, UI_ACCENT, box, 2, border_radius=12)

        ft = self.app.assets.get_font(28, "title")
        fm = self.app.assets.get_font(17)
        t = ft.render(self.reason.upper(), True, UI_ACCENT_BRIGHT)
        surface.blit(t, (cx - t.get_width() // 2, box.top + 24))
        self.nav.render(surface, fm)


class ResultsScene(Scene):
    transparent = True

    def __init__(self, app: Any, gameplay: Any, victory: bool, summary: str, stars: int = 0) -> None:
        super().__init__(app)
        self.gp = gameplay
        self.victory = victory
        self.summary = summary
        self.stars = stars
        self.nav = MenuNav([], on_back=self._to_title)
        self._build()

    def _build(self) -> None:
        cx, cy = self.app.width // 2, self.app.height // 2
        bw, bh = 300, 48
        items = [
            Button(pygame.Rect(cx - bw // 2, cy + 55, bw, bh), "PLAY AGAIN", self._replay, accent=True),
            Button(pygame.Rect(cx - bw // 2, cy + 115, bw, bh), "MAIN MENU", self._to_title),
        ]
        self.nav.set_items(items)

    def on_resize(self, width: int, height: int) -> None:
        self._build()

    def _replay(self) -> None:
        from call_of_fire.scenes.gameplay import GameplayScene
        gp = self.gp
        self.app.replace_scene(
            GameplayScene(
                self.app,
                mode=gp.mode,
                level_path=gp.level_path,
                num_players=gp.num_players,
                num_bots=gp.num_bots,
                difficulty=gp.difficulty,
                team_mode=gp.team_mode,
                score_limit=gp.score_limit,
                time_limit=gp.time_limit,
                split_screen=gp.split_screen,
            )
        )

    def _to_title(self) -> None:
        from call_of_fire.scenes.title import TitleScene
        self.app.replace_scene(TitleScene(self.app))

    def handle_event(self, event: pygame.event.Event) -> None:
        self.nav.handle_event(event, self.app.audio)

    def render(self, surface: pygame.Surface) -> None:
        dim = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        dim.fill((6, 10, 18, 195))
        surface.blit(dim, (0, 0))

        cx, cy = self.app.width // 2, self.app.height // 2
        box = pygame.Rect(cx - 280, cy - 190, 560, 390)
        pygame.draw.rect(surface, UI_PANEL, box, border_radius=14)
        col = UI_SUCCESS if self.victory else UI_DANGER
        pygame.draw.rect(surface, col, box, 3, border_radius=14)

        ft = self.app.assets.get_font(34, "title")
        fm = self.app.assets.get_font(18)
        fs = self.app.assets.get_font(15)

        head = ft.render("MISSION ACCOMPLISHED" if self.victory else "MISSION FAILED", True, col)
        surface.blit(head, (cx - head.get_width() // 2, box.top + 26))

        sub = fm.render(self.summary, True, UI_TEXT)
        surface.blit(sub, (cx - sub.get_width() // 2, box.top + 82))

        stats = fs.render(
            f"TIME: {self.gp.elapsed:.1f}s   |   KILLS: {self.gp.total_kills}   |   SCORE: {self.gp.total_score}",
            True,
            UI_CYAN,
        )
        surface.blit(stats, (cx - stats.get_width() // 2, box.top + 124))

        if self.stars > 0:
            star_str = "* " * self.stars + "- " * (3 - self.stars)
            st = ft.render(f"RATING: {star_str.strip()}", True, UI_ACCENT_BRIGHT)
            surface.blit(st, (cx - st.get_width() // 2, box.top + 162))

        self.nav.render(surface, fm)


class UpgradePickerScene(Scene):
    """Endless mode 1-of-3 upgrade selection between waves."""

    transparent = True

    def __init__(self, app: Any, gameplay: Any, choices: list[dict[str, Any]]) -> None:
        super().__init__(app)
        self.gp = gameplay
        self.choices = choices
        self.nav = MenuNav([])
        self._build()

    def _build(self) -> None:
        cx, cy = self.app.width // 2, self.app.height // 2
        cw, ch = 290, 120
        gap = 24
        total_w = len(self.choices) * cw + max(0, len(self.choices) - 1) * gap
        start_x = cx - total_w // 2
        items = []
        for i, ch_data in enumerate(self.choices):
            r = pygame.Rect(start_x + i * (cw + gap), cy - ch // 2, cw, ch)
            items.append(
                Button(
                    r,
                    ch_data["name"],
                    lambda d=ch_data: self._pick(d),
                    subtitle=ch_data["desc"],
                    accent=(i == 0),
                )
            )
        self.nav.set_items(items)

    def on_resize(self, width: int, height: int) -> None:
        self._build()

    def _pick(self, choice: dict[str, Any]) -> None:
        self.app.pop_scene()
        self.gp.apply_endless_upgrade(choice)

    def handle_event(self, event: pygame.event.Event) -> None:
        self.nav.handle_event(event, self.app.audio)

    def render(self, surface: pygame.Surface) -> None:
        dim = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        dim.fill((6, 10, 18, 185))
        surface.blit(dim, (0, 0))
        cx, cy = self.app.width // 2, self.app.height // 2
        ft = self.app.assets.get_font(30, "title")
        fm = self.app.assets.get_font(16)
        head = ft.render(f"WAVE {self.gp.endless_wave} CLEARED — CHOOSE UPGRADE", True, UI_ACCENT_BRIGHT)
        surface.blit(head, (cx - head.get_width() // 2, cy - 130))
        self.nav.render(surface, fm)


class CreditsScene(Scene):
    """Displays verified Kenney CC0 packs and original music/SFX credits."""

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self.lines: list[str] = []
        credits_file = resource_path("CREDITS.md")
        if credits_file.exists():
            for raw in credits_file.read_text(encoding="utf-8").splitlines():
                clean = raw.strip().lstrip("#").strip()
                if clean and not clean.startswith("| ---"):
                    self.lines.append(clean.replace("|", "  "))
        self.nav = MenuNav([], on_back=self._back)
        self._build()

    def _build(self) -> None:
        r = pygame.Rect(self.app.width // 2 - 140, self.app.height - 74, 280, 48)
        self.nav.set_items([Button(r, "BACK", self._back, accent=True)])

    def on_resize(self, width: int, height: int) -> None:
        self._build()

    def _back(self) -> None:
        self.app.pop_scene()

    def handle_event(self, event: pygame.event.Event) -> None:
        self.nav.handle_event(event, self.app.audio)

    def render(self, surface: pygame.Surface) -> None:
        surface.fill(UI_BG)
        ft = self.app.assets.get_font(32, "title")
        fs = self.app.assets.get_font(14)
        fm = self.app.assets.get_font(17)
        title = ft.render("CREDITS & LICENSES", True, UI_ACCENT_BRIGHT)
        surface.blit(title, (self.app.width // 2 - title.get_width() // 2, 28))

        y = 84
        for line in self.lines[:24]:
            col = UI_CYAN if line.startswith("Kenney") or line.startswith("Original") else UI_TEXT_DIM
            s = fs.render(line[:110], True, col)
            surface.blit(s, (64, y))
            y += 22

        self.nav.render(surface, fm)
