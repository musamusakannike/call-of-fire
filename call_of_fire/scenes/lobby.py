"""Lobby scene for Versus AI, Endless Survival (+ Leaderboard), and 2-4P Local Multiplayer."""

from __future__ import annotations

import random
from typing import Any
import pygame

from call_of_fire.core.config import (
    DIFFICULTIES,
    UI_ACCENT_BRIGHT,
    UI_BG,
    UI_BORDER,
    UI_CYAN,
    UI_PANEL,
    UI_TEXT,
    UI_TEXT_DIM,
)
from call_of_fire.scenes.base import Scene
from call_of_fire.ui.widgets import Button, MenuNav, Selector


ARENA_MAPS = [
    ("Proving Grounds", "data/levels/test_arena.json"),
    ("Foundry Yard", "data/levels/versus_foundry.json"),
    ("Blackout Lab", "data/levels/versus_lab.json"),
    ("Endless Crucible", "data/levels/endless_arena.json"),
]

MP_MODES = [
    ("Deathmatch", "mp_dm"),
    ("Team Deathmatch", "mp_tdm"),
    ("King of the Hill", "mp_koth"),
    ("Co-op Story", "coop_story"),
    ("Co-op Endless", "coop_endless"),
]


class LobbyScene(Scene):
    def __init__(self, app: Any, preset: str = "versus") -> None:
        super().__init__(app)
        self.preset = preset  # versus, endless, local_mp
        self.map_idx = 3 if preset == "endless" else 0
        self.mp_mode_idx = 0
        self.num_players = 2 if preset == "local_mp" else 1
        self.num_bots = 4 if preset == "versus" else (2 if preset == "local_mp" else 0)
        self.difficulty = str(app.settings.get("difficulty", "Normal"))
        self.team_mode = False
        self.score_limit = 15
        self.time_limit = 180
        self.split_screen = bool(app.settings.get("split_screen_2p", False))
        self.seed = random.randint(10000, 999999)

        self.nav = MenuNav([], on_back=self._back)
        self._build()

    def _build(self) -> None:
        w, h = self.app.width, self.app.height
        col_w = min(560, w - 120)
        x0 = (w - col_w) // 2 if self.preset != "endless" else 64
        y = 112
        bh = 44
        gap = 10
        items = []

        if self.preset == "local_mp":
            items.append(
                Selector(
                    pygame.Rect(x0, y, col_w, bh),
                    "MULTIPLAYER MODE",
                    MP_MODES,
                    self.mp_mode_idx,
                    lambda v: setattr(self, "mp_mode_idx", MP_MODES.index(v)),
                    formatter=lambda v: v[0],
                )
            )
            y += bh + gap
            items.append(
                Selector(
                    pygame.Rect(x0, y, col_w, bh),
                    "LOCAL PLAYERS",
                    [2, 3, 4],
                    [2, 3, 4].index(self.num_players) if self.num_players in (2, 3, 4) else 0,
                    lambda v: setattr(self, "num_players", v),
                    formatter=lambda v: f"{v} PLAYERS",
                )
            )
            y += bh + gap
            items.append(
                Selector(
                    pygame.Rect(x0, y, col_w, bh),
                    "2P SPLIT SCREEN",
                    [False, True],
                    1 if self.split_screen else 0,
                    lambda v: setattr(self, "split_screen", v),
                    formatter=lambda v: "ON (2P)" if v else "SHARED CAMERA",
                )
            )
            y += bh + gap

        if self.preset in ("versus", "local_mp"):
            items.append(
                Selector(
                    pygame.Rect(x0, y, col_w, bh),
                    "ARENA MAP",
                    ARENA_MAPS,
                    self.map_idx,
                    lambda v: setattr(self, "map_idx", ARENA_MAPS.index(v)),
                    formatter=lambda v: v[0],
                )
            )
            y += bh + gap
            bot_opts = [0, 1, 2, 3, 4, 5, 6, 7] if self.preset == "local_mp" else [1, 2, 3, 4, 5, 6, 7]
            b_idx = bot_opts.index(self.num_bots) if self.num_bots in bot_opts else 0
            items.append(
                Selector(
                    pygame.Rect(x0, y, col_w, bh),
                    "AI BOTS",
                    bot_opts,
                    b_idx,
                    lambda v: setattr(self, "num_bots", v),
                    formatter=lambda v: f"{v} BOTS",
                )
            )
            y += bh + gap

        items.append(
            Selector(
                pygame.Rect(x0, y, col_w, bh),
                "DIFFICULTY",
                list(DIFFICULTIES),
                list(DIFFICULTIES).index(self.difficulty) if self.difficulty in DIFFICULTIES else 1,
                lambda v: setattr(self, "difficulty", v),
            )
        )
        y += bh + gap

        if self.preset == "versus":
            items.append(
                Selector(
                    pygame.Rect(x0, y, col_w, bh),
                    "TEAMS",
                    [False, True],
                    1 if self.team_mode else 0,
                    lambda v: setattr(self, "team_mode", v),
                    formatter=lambda v: "TEAMS (2v2..4v4)" if v else "FREE-FOR-ALL",
                )
            )
            y += bh + gap
            items.append(
                Selector(
                    pygame.Rect(x0, y, col_w, bh),
                    "SCORE LIMIT",
                    [10, 15, 25, 40],
                    [10, 15, 25, 40].index(self.score_limit) if self.score_limit in (10, 15, 25, 40) else 1,
                    lambda v: setattr(self, "score_limit", v),
                    formatter=lambda v: f"{v} KILLS",
                )
            )
            y += bh + gap
            items.append(
                Selector(
                    pygame.Rect(x0, y, col_w, bh),
                    "TIME LIMIT",
                    [120, 180, 300, 600],
                    [120, 180, 300, 600].index(self.time_limit) if self.time_limit in (120, 180, 300, 600) else 1,
                    lambda v: setattr(self, "time_limit", v),
                    formatter=lambda v: f"{v // 60} MIN",
                )
            )
            y += bh + gap

        if self.preset == "endless":
            items.append(
                Button(
                    pygame.Rect(x0, y, col_w, bh),
                    f"SEED: {self.seed}  (CLICK TO REROLL)",
                    self._reroll_seed,
                )
            )
            y += bh + gap

        items.append(
            Button(
                pygame.Rect(x0, y + 10, col_w, 52),
                "LAUNCH MATCH",
                self._launch,
                accent=True,
            )
        )
        items.append(
            Button(
                pygame.Rect(x0, y + 72, col_w, 44),
                "BACK",
                self._back,
            )
        )
        self.nav.set_items(items)

    def on_resize(self, width: int, height: int) -> None:
        self._build()

    def _reroll_seed(self) -> None:
        self.seed = random.randint(10000, 999999)
        self._build()

    def _launch(self) -> None:
        from call_of_fire.scenes.gameplay import GameplayScene
        from call_of_fire.scenes.level_select import LevelSelectScene

        map_path = ARENA_MAPS[self.map_idx][1]
        if self.preset == "endless":
            self.app.replace_scene(
                GameplayScene(
                    self.app,
                    mode="endless",
                    level_path="data/levels/endless_arena.json",
                    num_players=1,
                    difficulty=self.difficulty,
                    seed=self.seed,
                )
            )
            return

        if self.preset == "local_mp":
            mp_code = MP_MODES[self.mp_mode_idx][1]
            if mp_code == "coop_story":
                self.app.push_scene(LevelSelectScene(self.app, num_players=self.num_players))
                return
            if mp_code == "coop_endless":
                self.app.replace_scene(
                    GameplayScene(
                        self.app,
                        mode="coop_endless",
                        level_path="data/levels/endless_arena.json",
                        num_players=self.num_players,
                        difficulty=self.difficulty,
                        seed=self.seed,
                        split_screen=self.split_screen and self.num_players == 2,
                    )
                )
                return
            self.app.replace_scene(
                GameplayScene(
                    self.app,
                    mode=mp_code,
                    level_path=map_path,
                    num_players=self.num_players,
                    num_bots=self.num_bots,
                    difficulty=self.difficulty,
                    team_mode=(mp_code == "mp_tdm"),
                    score_limit=self.score_limit,
                    time_limit=float(self.time_limit),
                    split_screen=self.split_screen and self.num_players == 2,
                )
            )
            return

        # Versus AI
        self.app.replace_scene(
            GameplayScene(
                self.app,
                mode="versus",
                level_path=map_path,
                num_players=1,
                num_bots=self.num_bots,
                difficulty=self.difficulty,
                team_mode=self.team_mode,
                score_limit=self.score_limit,
                time_limit=float(self.time_limit),
            )
        )

    def _back(self) -> None:
        self.app.pop_scene()

    def handle_event(self, event: pygame.event.Event) -> None:
        self.nav.handle_event(event, self.app.audio)

    def render(self, surface: pygame.Surface) -> None:
        surface.fill(UI_BG)
        ft = self.app.assets.get_font(34, "title")
        fm = self.app.assets.get_font(17)
        fs = self.app.assets.get_font(14)

        titles = {
            "versus": "VERSUS AI LOBBY",
            "endless": "ENDLESS SURVIVAL",
            "local_mp": "LOCAL MULTIPLAYER LOBBY",
        }
        t = ft.render(titles.get(self.preset, "LOBBY"), True, UI_ACCENT_BRIGHT)
        surface.blit(t, (self.app.width // 2 - t.get_width() // 2, 38))

        self.nav.render(surface, fm)

        # Show Endless local leaderboard on the right side
        if self.preset == "endless":
            rx = 660
            rw = max(320, self.app.width - rx - 48)
            rect = pygame.Rect(rx, 112, rw, 440)
            pygame.draw.rect(surface, UI_PANEL, rect, border_radius=10)
            pygame.draw.rect(surface, UI_BORDER, rect, 2, border_radius=10)
            hdr = fm.render("LOCAL LEADERBOARD", True, UI_CYAN)
            surface.blit(hdr, (rect.left + 18, rect.top + 14))
            board = self.app.save_manager.data.get("endless_leaderboard", [])
            if not board:
                empty = fs.render("No runs recorded yet. Survive to claim #1!", True, UI_TEXT_DIM)
                surface.blit(empty, (rect.left + 18, rect.top + 56))
            else:
                y = rect.top + 52
                for idx, row in enumerate(board[:12]):
                    line = (
                        f"#{idx + 1}  {row['score']} pts  W{row['wave']}  "
                        f"{row['kills']}K  [{row['difficulty']}]  SEED {row['seed']}"
                    )
                    surface.blit(fs.render(line, True, UI_TEXT), (rect.left + 16, y))
                    y += 28
