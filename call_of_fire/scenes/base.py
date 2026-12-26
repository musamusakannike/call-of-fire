"""Base Scene interface for CALL OF FIRE."""

from __future__ import annotations

from typing import TYPE_CHECKING
import pygame

if TYPE_CHECKING:
    from call_of_fire.core.app import GameApp


class Scene:
    """Abstract base scene managed by GameApp's scene stack."""

    transparent: bool = False  # If True, scene beneath is still rendered

    def __init__(self, app: GameApp) -> None:
        self.app = app

    def on_enter(self) -> None:
        pass

    def on_exit(self) -> None:
        pass

    def on_resize(self, width: int, height: int) -> None:
        pass

    def handle_event(self, event: pygame.event.Event) -> None:
        pass

    def update(self, dt: float) -> None:
        pass

    def render(self, surface: pygame.Surface) -> None:
        pass
