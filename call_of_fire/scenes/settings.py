"""Settings & Controls Rebinding screen (per-player physical scancodes, mouse, gamepad, conflicts, profiles)."""

from __future__ import annotations

from typing import Any
import pygame

from call_of_fire.core.config import (
    DIFFICULTIES,
    UI_ACCENT,
    UI_ACCENT_BRIGHT,
    UI_BG,
    UI_BORDER,
    UI_CYAN,
    UI_DANGER,
    UI_PANEL,
    UI_TEXT,
    UI_TEXT_DIM,
)
from call_of_fire.input.manager import ACTION_LABELS, ACTIONS, format_binding
from call_of_fire.scenes.base import Scene
from call_of_fire.ui.widgets import Button, MenuNav, Selector, Slider

RESOLUTIONS = ([1280, 720], [1600, 900], [1920, 1080], [2560, 1440])


class SettingsScene(Scene):
    """Dual-tab Settings + Per-Player Controls Rebinding scene."""

    def __init__(self, app: Any, start_tab: str = "settings") -> None:
        super().__init__(app)
        self.tab = start_tab  # "settings" or "controls"
        self.control_player = 0
        self.capturing_action: str | None = None
        self.conflict_pending: tuple[str, dict[str, Any], tuple[int, str]] | None = None
        self.status_msg = ""
        self.nav = MenuNav([], on_back=self._back)
        self._build()

    def _build(self) -> None:
        w, h = self.app.width, self.app.height
        s = self.app.settings
        items = []

        # Top tab switcher buttons
        items.append(
            Button(
                pygame.Rect(w // 2 - 250, 76, 240, 40),
                "GENERAL SETTINGS",
                lambda: self._switch_tab("settings"),
                accent=(self.tab == "settings"),
            )
        )
        items.append(
            Button(
                pygame.Rect(w // 2 + 10, 76, 240, 40),
                "CONTROLS & REBIND",
                lambda: self._switch_tab("controls"),
                accent=(self.tab == "controls"),
            )
        )

        if self.tab == "settings":
            cw = min(620, w - 120)
            x0 = (w - cw) // 2
            y = 132
            bh = 38
            gap = 7

            def set_val(k: str, v: Any, apply_disp: bool = False) -> None:
                s[k] = v
                self.app.save_manager.save()
                if apply_disp:
                    self.app.apply_display_settings()

            items.append(Slider(pygame.Rect(x0, y, cw, bh), "MASTER VOLUME", s["master_volume"], 0.0, 1.0, 0.05, lambda v: set_val("master_volume", v)))
            y += bh + gap
            items.append(Slider(pygame.Rect(x0, y, cw, bh), "MUSIC VOLUME", s["music_volume"], 0.0, 1.0, 0.05, lambda v: set_val("music_volume", v)))
            y += bh + gap
            items.append(Slider(pygame.Rect(x0, y, cw, bh), "EFFECTS VOLUME", s["sfx_volume"], 0.0, 1.0, 0.05, lambda v: set_val("sfx_volume", v)))
            y += bh + gap
            cur_res = s.get("resolution", [1280, 720])
            res_idx = list(RESOLUTIONS).index(cur_res) if cur_res in RESOLUTIONS else 0
            items.append(Selector(pygame.Rect(x0, y, cw, bh), "RESOLUTION", list(RESOLUTIONS), res_idx, lambda v: set_val("resolution", v, True), formatter=lambda r: f"{r[0]} x {r[1]}"))
            y += bh + gap
            items.append(Selector(pygame.Rect(x0, y, cw, bh), "FULLSCREEN", [False, True], 1 if s["fullscreen"] else 0, lambda v: set_val("fullscreen", v, True), formatter=lambda v: "FULLSCREEN" if v else "WINDOWED"))
            y += bh + gap
            d_idx = list(DIFFICULTIES).index(s["difficulty"]) if s["difficulty"] in DIFFICULTIES else 1
            items.append(Selector(pygame.Rect(x0, y, cw, bh), "DEFAULT DIFFICULTY", list(DIFFICULTIES), d_idx, lambda v: set_val("difficulty", v)))
            y += bh + gap
            items.append(Slider(pygame.Rect(x0, y, cw, bh), "SCREEN SHAKE", s["screen_shake"], 0.0, 1.5, 0.1, lambda v: set_val("screen_shake", v)))
            y += bh + gap
            items.append(Selector(pygame.Rect(x0, y, cw, bh), "HIT FLASHES", [True, False], 0 if s["hit_flashes"] else 1, lambda v: set_val("hit_flashes", v), formatter=lambda v: "ON" if v else "OFF"))
            y += bh + gap
            items.append(Selector(pygame.Rect(x0, y, cw, bh), "DAMAGE NUMBERS", [True, False], 0 if s["damage_numbers"] else 1, lambda v: set_val("damage_numbers", v), formatter=lambda v: "ON" if v else "OFF"))
            y += bh + gap
            items.append(Selector(pygame.Rect(x0, y, cw, bh), "COLOR-BLIND MARKERS", [True, False], 0 if s["colorblind_markers"] else 1, lambda v: set_val("colorblind_markers", v), formatter=lambda v: "SHAPES + COLOR" if v else "COLOR ONLY"))
            y += bh + gap
            items.append(Selector(pygame.Rect(x0, y, cw, bh), "REDUCED MOTION", [False, True], 1 if s["reduced_motion"] else 0, lambda v: set_val("reduced_motion", v), formatter=lambda v: "ON" if v else "OFF"))
            y += bh + gap
            items.append(Slider(pygame.Rect(x0, y, cw, bh), "HUD TEXT SIZE", s["text_scale"], 0.85, 1.35, 0.05, lambda v: set_val("text_scale", v)))
            y += bh + gap
            items.append(Selector(pygame.Rect(x0, y, cw, bh), "KB AIM ASSIST", [True, False], 0 if s.get("aim_assist_kb", True) else 1, lambda v: set_val("aim_assist_kb", v), formatter=lambda v: "ON" if v else "OFF"))

        else:
            # Controls & Rebinding tab (2-column action grid for clean 720p fit)
            items.append(
                Selector(
                    pygame.Rect(w // 2 - 260, 126, 520, 38),
                    "EDIT PLAYER",
                    [0, 1, 2, 3],
                    self.control_player,
                    self._select_player,
                    formatter=lambda i: f"PLAYER {i + 1}",
                )
            )
            col_w = min(450, (w - 120) // 2)
            left_x = w // 2 - col_w - 12
            right_x = w // 2 + 12
            y0 = 176
            bh = 36
            gap = 6
            half = (len(ACTIONS) + 1) // 2

            for idx, act in enumerate(ACTIONS):
                col = 0 if idx < half else 1
                row = idx if idx < half else idx - half
                x = left_x if col == 0 else right_x
                y = y0 + row * (bh + gap)
                bound_txt = self.app.input.prompt_for(self.control_player, act)
                label = f"{ACTION_LABELS[act]}:   [{bound_txt}]"
                items.append(
                    Button(
                        pygame.Rect(x, y, col_w, bh),
                        label,
                        lambda a=act: self._start_capture(a),
                    )
                )

            # Profile & Reset buttons along bottom row
            by = h - 108
            items.append(Button(pygame.Rect(w // 2 - 420, by, 200, 38), "RESET PLAYER", self._reset_player))
            items.append(Button(pygame.Rect(w // 2 - 205, by, 200, 38), "SAVE PROFILE A", lambda: self._save_profile("Profile A")))
            items.append(Button(pygame.Rect(w // 2 + 10, by, 200, 38), "LOAD PROFILE A", lambda: self._load_profile("Profile A")))
            items.append(Button(pygame.Rect(w // 2 + 225, by, 195, 38), "BACK", self._back, accent=True))

        if self.tab == "settings":
            items.append(Button(pygame.Rect(w // 2 - 120, h - 54, 240, 40), "BACK", self._back, accent=True))

        self.nav.set_items(items)

    def on_resize(self, width: int, height: int) -> None:
        self._build()

    def _switch_tab(self, tab: str) -> None:
        self.tab = tab
        self.capturing_action = None
        self.conflict_pending = None
        self._build()

    def _select_player(self, p_idx: int) -> None:
        self.control_player = p_idx
        self._build()

    def _start_capture(self, action: str) -> None:
        self.capturing_action = action
        self.conflict_pending = None
        self.status_msg = f"Press key, mouse button, or gamepad input for {ACTION_LABELS[action]} (ESC to cancel)"

    def _reset_player(self) -> None:
        self.app.input.reset_player(self.control_player)
        self.status_msg = f"Reset Player {self.control_player + 1} controls to defaults."
        self._build()

    def _save_profile(self, name: str) -> None:
        self.app.input.save_profile(name)
        self.status_msg = f"Saved control profile '{name}'."

    def _load_profile(self, name: str) -> None:
        if self.app.input.load_profile(name):
            self.status_msg = f"Loaded control profile '{name}'."
            self._build()
        else:
            self.status_msg = f"No saved profile '{name}' yet."

    def _back(self) -> None:
        self.app.pop_scene()

    def handle_event(self, event: pygame.event.Event) -> None:
        # Handle conflict modal (Y/Enter = Swap, N/Esc = Cancel)
        if self.conflict_pending is not None:
            action, binding, _ = self.conflict_pending
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_y, pygame.K_SPACE):
                    self.app.input.rebind(self.control_player, action, binding, swap_on_conflict=True)
                    self.status_msg = f"Swapped binding for {ACTION_LABELS[action]}."
                    self.conflict_pending = None
                    self._build()
                elif event.key in (pygame.K_ESCAPE, pygame.K_n):
                    self.status_msg = "Rebind cancelled."
                    self.conflict_pending = None
            return

        # Handle active input capture (Escape always cancels without locking user out)
        if self.capturing_action is not None:
            status, binding = self.app.input.capture_from_event(event)
            if status == "cancel":
                self.capturing_action = None
                self.status_msg = "Capture cancelled."
                return
            if status == "captured" and binding is not None:
                act = self.capturing_action
                self.capturing_action = None
                conflict = self.app.input.find_conflict(self.control_player, act, binding)
                if conflict is not None:
                    self.conflict_pending = (act, binding, conflict)
                    c_p, c_a = conflict
                    self.status_msg = (
                        f"Conflict: [{format_binding(binding)}] is used by P{c_p + 1} {ACTION_LABELS[c_a]}. "
                        f"Press ENTER/Y to SWAP or ESC/N to CANCEL."
                    )
                else:
                    self.app.input.rebind(self.control_player, act, binding, swap_on_conflict=False)
                    self.status_msg = f"Bound {ACTION_LABELS[act]} to [{format_binding(binding)}]."
                    self._build()
            return

        self.nav.handle_event(event, self.app.audio)

    def render(self, surface: pygame.Surface) -> None:
        surface.fill(UI_BG)
        ft = self.app.assets.get_font(30, "title")
        fm = self.app.assets.get_font(15)
        fs = self.app.assets.get_font(13)

        title = ft.render("SETTINGS & CONTROLS", True, UI_ACCENT_BRIGHT)
        surface.blit(title, (self.app.width // 2 - title.get_width() // 2, 22))
        self.nav.render(surface, fm)

        if self.tab == "controls":
            note = fs.render(
                "Keys stored by physical position (AZERTY/Dvorak safe). Note: shared keyboards may drop simultaneous keys (NKRO); gamepads hot-plug automatically.",
                True,
                UI_TEXT_DIM,
            )
            surface.blit(note, (self.app.width // 2 - note.get_width() // 2, self.app.height - 54))

        if self.status_msg:
            col = UI_DANGER if self.conflict_pending else UI_CYAN
            st = fs.render(self.status_msg, True, col)
            surface.blit(st, (self.app.width // 2 - st.get_width() // 2, self.app.height - 28))

        # Capture / Conflict overlay modal
        if self.capturing_action or self.conflict_pending:
            dim = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            dim.fill((6, 10, 18, 175))
            surface.blit(dim, (0, 0))
            box = pygame.Rect(self.app.width // 2 - 330, self.app.height // 2 - 75, 660, 150)
            pygame.draw.rect(surface, UI_PANEL, box, border_radius=12)
            pygame.draw.rect(surface, UI_ACCENT if self.capturing_action else UI_DANGER, box, 3, border_radius=12)
            msg = self.status_msg
            s1 = fm.render(msg[:72], True, UI_TEXT)
            surface.blit(s1, (box.centerx - s1.get_width() // 2, box.centery - 22))
            if len(msg) > 72:
                s2 = fm.render(msg[72:], True, UI_ACCENT_BRIGHT)
                surface.blit(s2, (box.centerx - s2.get_width() // 2, box.centery + 8))
