"""Main application controller with fixed-timestep simulation, scene stack, and focus-loss pause."""

from __future__ import annotations

import os
from pathlib import Path
import time
import traceback
import pygame

from call_of_fire.audio.manager import AudioManager
from call_of_fire.core.config import (
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    FIXED_DT,
    GAME_TITLE,
    MAX_FRAME_DT,
    MIN_HEIGHT,
    MIN_WIDTH,
)
from call_of_fire.core.resources import AssetManager
from call_of_fire.input.manager import InputManager
from call_of_fire.save.storage import SaveManager
from call_of_fire.scenes.base import Scene


class GameApp:
    """Owns the Pygame window, fixed-timestep loop, shared services, and scene stack."""

    def __init__(
        self,
        headless: bool = False,
        save_dir: Path | None = None,
    ) -> None:
        self.headless = headless
        if headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
            os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

        pygame.init()
        self.save_manager = SaveManager(save_dir)
        self.settings = self.save_manager.settings

        res = self.settings.get("resolution", [DEFAULT_WIDTH, DEFAULT_HEIGHT])
        self.width = max(MIN_WIDTH, int(res[0]))
        self.height = max(MIN_HEIGHT, int(res[1]))
        self.fullscreen = bool(self.settings.get("fullscreen", False))

        flags = pygame.RESIZABLE
        if self.fullscreen and not headless:
            flags |= pygame.FULLSCREEN
        self.screen = pygame.display.set_mode((self.width, self.height), flags)
        pygame.display.set_caption(GAME_TITLE)

        self.assets = AssetManager()
        self.audio = AudioManager(self.settings)
        self.input = InputManager(self.save_manager)
        self.clock = pygame.time.Clock()

        self.scenes: list[Scene] = []
        self.running = True
        self.fps = 60.0
        self.frame_count = 0
        self._accumulator = 0.0
        self._pause_factory = None

    def set_pause_factory(self, factory) -> None:
        self._pause_factory = factory

    def apply_display_settings(self) -> None:
        if self.headless:
            return
        res = self.settings.get("resolution", [DEFAULT_WIDTH, DEFAULT_HEIGHT])
        self.width = max(MIN_WIDTH, int(res[0]))
        self.height = max(MIN_HEIGHT, int(res[1]))
        self.fullscreen = bool(self.settings.get("fullscreen", False))
        flags = pygame.RESIZABLE | (pygame.FULLSCREEN if self.fullscreen else 0)
        self.screen = pygame.display.set_mode((self.width, self.height), flags)
        for s in self.scenes:
            s.on_resize(self.width, self.height)

    def push_scene(self, scene: Scene) -> None:
        self.scenes.append(scene)
        scene.on_enter()

    def pop_scene(self) -> Scene | None:
        if not self.scenes:
            return None
        top = self.scenes.pop()
        top.on_exit()
        return top

    def replace_scene(self, scene: Scene) -> None:
        while self.scenes:
            self.scenes.pop().on_exit()
        self.scenes.append(scene)
        scene.on_enter()

    @property
    def current_scene(self) -> Scene | None:
        return self.scenes[-1] if self.scenes else None

    def _trigger_auto_pause(self, reason: str) -> None:
        if self._pause_factory is None or not self.scenes:
            return
        top = self.scenes[-1]
        if getattr(top, "is_gameplay", False):
            self.input.clear_held()
            self.push_scene(self._pause_factory(self, reason))

    def step_frame(self, real_dt: float) -> None:
        self.input.begin_frame()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return
            if event.type == pygame.VIDEORESIZE and not self.fullscreen:
                self.width = max(MIN_WIDTH, event.w)
                self.height = max(MIN_HEIGHT, event.h)
                self.screen = pygame.display.set_mode((self.width, self.height), pygame.RESIZABLE)
                for s in self.scenes:
                    s.on_resize(self.width, self.height)
                continue
            if event.type == pygame.WINDOWFOCUSLOST:
                self._trigger_auto_pause("Window focus lost")
                continue

            self.input.process_event(event)
            if self.scenes:
                self.scenes[-1].handle_event(event)

        if self.input.controller_disconnected_flag:
            self._trigger_auto_pause("Controller disconnected")

        clamped = min(real_dt, MAX_FRAME_DT)
        self._accumulator += clamped
        while self._accumulator >= FIXED_DT:
            if self.scenes:
                self.scenes[-1].update(FIXED_DT)
            self.audio.update(FIXED_DT)
            self._accumulator -= FIXED_DT

        # Render stack from lowest opaque scene upward
        if self.scenes:
            start_idx = len(self.scenes) - 1
            while start_idx > 0 and self.scenes[start_idx].transparent:
                start_idx -= 1
            for s in self.scenes[start_idx:]:
                s.render(self.screen)

        if not self.headless:
            pygame.display.flip()
        self.frame_count += 1

    def run(
        self,
        max_frames: int | None = None,
        screenshot_path: str | None = None,
        screenshot_frame: int = 20,
    ) -> None:
        prev = time.perf_counter()
        try:
            while self.running:
                now = time.perf_counter()
                dt = now - prev
                prev = now
                if self.headless:
                    dt = FIXED_DT
                self.step_frame(dt)
                if screenshot_path and self.frame_count == screenshot_frame:
                    Path(screenshot_path).parent.mkdir(parents=True, exist_ok=True)
                    pygame.image.save(self.screen, screenshot_path)
                if max_frames is not None and self.frame_count >= max_frames:
                    break
                if not self.headless:
                    self.clock.tick(60)
                    self.fps = self.clock.get_fps() or 60.0
        except Exception:
            self.log_crash()
            raise
        finally:
            pygame.quit()

    def log_crash(self) -> None:
        try:
            tb = traceback.format_exc()
            stamp = time.strftime("%Y-%m-%d %H:%M:%S")
            with open(self.save_manager.crash_log_path, "a", encoding="utf-8") as f:
                f.write(f"\n=== CRASH {stamp} ===\n{tb}\n")
        except Exception:
            pass
