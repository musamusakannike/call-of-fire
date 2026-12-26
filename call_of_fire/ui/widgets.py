"""Reusable focusable UI widgets supporting mouse, keyboard, and gamepad navigation."""

from __future__ import annotations

from typing import Any, Callable
import pygame

from call_of_fire.core.config import (
    UI_ACCENT,
    UI_ACCENT_BRIGHT,
    UI_BORDER,
    UI_CYAN,
    UI_PANEL,
    UI_PANEL_ALT,
    UI_TEXT,
    UI_TEXT_DIM,
)


class FocusItem:
    """Base focusable UI widget."""

    def __init__(self, rect: pygame.Rect, label: str) -> None:
        self.rect = rect
        self.label = label
        self.focused = False
        self.enabled = True

    def activate(self) -> None:
        pass

    def adjust(self, direction: int) -> None:
        pass

    def handle_click(self, pos: tuple[int, int]) -> bool:
        if self.enabled and self.rect.collidepoint(pos):
            self.activate()
            return True
        return False

    def render(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        pass


class Button(FocusItem):
    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        on_click: Callable[[], None],
        subtitle: str = "",
        accent: bool = False,
    ) -> None:
        super().__init__(rect, label)
        self.on_click = on_click
        self.subtitle = subtitle
        self.accent = accent

    def activate(self) -> None:
        if self.enabled:
            self.on_click()

    def render(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        if not self.enabled:
            bg, border, txt_col = (24, 28, 36), (48, 54, 66), (95, 105, 120)
        elif self.focused:
            bg = (52, 68, 96) if not self.accent else (195, 95, 22)
            border = UI_ACCENT_BRIGHT
            txt_col = (255, 255, 255)
        else:
            bg = UI_PANEL_ALT if not self.accent else (130, 62, 16)
            border = UI_BORDER if not self.accent else UI_ACCENT
            txt_col = UI_TEXT

        pygame.draw.rect(surface, bg, self.rect, border_radius=8)
        pygame.draw.rect(surface, border, self.rect, 3 if self.focused else 2, border_radius=8)

        lbl = font.render(self.label, True, txt_col)
        if self.subtitle:
            surface.blit(lbl, (self.rect.centerx - lbl.get_width() // 2, self.rect.top + 10))
            sub_font = pygame.font.Font(None, max(18, int(font.get_height() * 0.72)))
            sub = sub_font.render(self.subtitle, True, UI_TEXT_DIM if not self.focused else (245, 235, 215))
            surface.blit(sub, (self.rect.centerx - sub.get_width() // 2, self.rect.bottom - sub.get_height() - 8))
        else:
            surface.blit(lbl, (self.rect.centerx - lbl.get_width() // 2, self.rect.centery - lbl.get_height() // 2))


class Selector(FocusItem):
    """Left/Right option selector (works with arrow keys, D-pad, or clicking left/right halves)."""

    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        options: list[Any],
        index: int,
        on_change: Callable[[Any], None],
        formatter: Callable[[Any], str] | None = None,
    ) -> None:
        super().__init__(rect, label)
        self.options = options
        self.index = max(0, min(len(options) - 1, index)) if options else 0
        self.on_change = on_change
        self.formatter = formatter or str

    @property
    def value(self) -> Any:
        return self.options[self.index]

    def activate(self) -> None:
        self.adjust(1)

    def adjust(self, direction: int) -> None:
        if not self.options:
            return
        self.index = (self.index + direction) % len(self.options)
        self.on_change(self.value)

    def handle_click(self, pos: tuple[int, int]) -> bool:
        if not self.enabled or not self.rect.collidepoint(pos):
            return False
        if pos[0] < self.rect.left + self.rect.width * 0.65:
            self.adjust(-1)
        else:
            self.adjust(1)
        return True

    def render(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        bg = (40, 54, 78) if self.focused else UI_PANEL
        border = UI_ACCENT_BRIGHT if self.focused else UI_BORDER
        pygame.draw.rect(surface, bg, self.rect, border_radius=7)
        pygame.draw.rect(surface, border, self.rect, 3 if self.focused else 2, border_radius=7)

        lbl = font.render(self.label, True, UI_TEXT)
        val = font.render(f"<  {self.formatter(self.value)}  >", True, UI_CYAN if self.focused else UI_ACCENT_BRIGHT)
        surface.blit(lbl, (self.rect.left + 16, self.rect.centery - lbl.get_height() // 2))
        surface.blit(val, (self.rect.right - val.get_width() - 16, self.rect.centery - val.get_height() // 2))


class Slider(FocusItem):
    """Numeric slider with keyboard/gamepad Left/Right and mouse click-to-set."""

    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        value: float,
        min_val: float,
        max_val: float,
        step: float,
        on_change: Callable[[float], None],
        fmt: str = "{:.0%}",
    ) -> None:
        super().__init__(rect, label)
        self.value = value
        self.min_val = min_val
        self.max_val = max_val
        self.step = step
        self.on_change = on_change
        self.fmt = fmt

    def adjust(self, direction: int) -> None:
        self.value = max(self.min_val, min(self.max_val, round(self.value + direction * self.step, 3)))
        self.on_change(self.value)

    def activate(self) -> None:
        self.adjust(1)

    def handle_click(self, pos: tuple[int, int]) -> bool:
        if not self.enabled or not self.rect.collidepoint(pos):
            return False
        bar_l = self.rect.left + self.rect.width * 0.48
        bar_w = self.rect.width * 0.36
        frac = max(0.0, min(1.0, (pos[0] - bar_l) / max(1.0, bar_w)))
        raw = self.min_val + frac * (self.max_val - self.min_val)
        steps = round((raw - self.min_val) / self.step)
        self.value = max(self.min_val, min(self.max_val, round(self.min_val + steps * self.step, 3)))
        self.on_change(self.value)
        return True

    def render(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        bg = (40, 54, 78) if self.focused else UI_PANEL
        border = UI_ACCENT_BRIGHT if self.focused else UI_BORDER
        pygame.draw.rect(surface, bg, self.rect, border_radius=7)
        pygame.draw.rect(surface, border, self.rect, 3 if self.focused else 2, border_radius=7)

        lbl = font.render(self.label, True, UI_TEXT)
        surface.blit(lbl, (self.rect.left + 16, self.rect.centery - lbl.get_height() // 2))

        bar_l = int(self.rect.left + self.rect.width * 0.48)
        bar_w = int(self.rect.width * 0.36)
        bar_y = self.rect.centery - 5
        pygame.draw.rect(surface, (16, 22, 32), (bar_l, bar_y, bar_w, 10), border_radius=5)
        frac = (self.value - self.min_val) / max(1e-5, self.max_val - self.min_val)
        pygame.draw.rect(surface, UI_ACCENT if self.focused else UI_CYAN, (bar_l, bar_y, int(bar_w * frac), 10), border_radius=5)
        pygame.draw.circle(surface, (255, 255, 255), (bar_l + int(bar_w * frac), bar_y + 5), 7)

        val_txt = font.render(self.fmt.format(self.value), True, UI_TEXT)
        surface.blit(val_txt, (self.rect.right - val_txt.get_width() - 14, self.rect.centery - val_txt.get_height() // 2))


class MenuNav:
    """Unified keyboard, mouse, and gamepad focus controller for a list of FocusItems."""

    def __init__(self, items: list[FocusItem], on_back: Callable[[], None] | None = None) -> None:
        self.items = items
        self.on_back = on_back
        self.focus_idx = 0
        self._sync_focus()

    def set_items(self, items: list[FocusItem]) -> None:
        self.items = items
        self.focus_idx = max(0, min(self.focus_idx, len(items) - 1)) if items else 0
        self._sync_focus()

    def _sync_focus(self) -> None:
        for i, it in enumerate(self.items):
            it.focused = (i == self.focus_idx)

    def move(self, delta: int) -> None:
        if not self.items:
            return
        for _ in range(len(self.items)):
            self.focus_idx = (self.focus_idx + delta) % len(self.items)
            if self.items[self.focus_idx].enabled:
                break
        self._sync_focus()

    def handle_event(self, event: pygame.event.Event, audio: Any | None = None) -> bool:
        if not self.items:
            return False
        if event.type == pygame.MOUSEMOTION:
            for i, it in enumerate(self.items):
                if it.enabled and it.rect.collidepoint(event.pos):
                    if self.focus_idx != i:
                        self.focus_idx = i
                        self._sync_focus()
                        if audio:
                            audio.play_sfx("ui_hover", volume=0.45)
                    return True
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, it in enumerate(self.items):
                if it.handle_click(event.pos):
                    self.focus_idx = i
                    self._sync_focus()
                    if audio:
                        audio.play_sfx("ui_click")
                    return True
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self.move(-1)
                if audio:
                    audio.play_sfx("ui_hover", volume=0.45)
                return True
            if event.key in (pygame.K_DOWN, pygame.K_s):
                self.move(1)
                if audio:
                    audio.play_sfx("ui_hover", volume=0.45)
                return True
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self.items[self.focus_idx].adjust(-1)
                if audio:
                    audio.play_sfx("ui_click")
                return True
            if event.key in (pygame.K_RIGHT, pygame.K_d):
                self.items[self.focus_idx].adjust(1)
                if audio:
                    audio.play_sfx("ui_click")
                return True
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.items[self.focus_idx].activate()
                if audio:
                    audio.play_sfx("ui_confirm")
                return True
            if event.key == pygame.K_ESCAPE and self.on_back:
                if audio:
                    audio.play_sfx("ui_back")
                self.on_back()
                return True
        elif event.type == pygame.JOYHATMOTION:
            hx, hy = event.value
            if hy > 0:
                self.move(-1)
                return True
            if hy < 0:
                self.move(1)
                return True
            if hx != 0:
                self.items[self.focus_idx].adjust(hx)
                return True
        elif event.type == pygame.JOYBUTTONDOWN:
            if event.button == 0:  # A / Cross
                self.items[self.focus_idx].activate()
                if audio:
                    audio.play_sfx("ui_confirm")
                return True
            if event.button == 1 and self.on_back:  # B / Circle
                if audio:
                    audio.play_sfx("ui_back")
                self.on_back()
                return True
        return False

    def render(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        for it in self.items:
            it.render(surface, font)
