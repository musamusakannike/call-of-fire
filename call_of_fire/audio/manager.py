"""Audio manager with combat-intensity music crossfades, positional panning, and repeat limiting."""

from __future__ import annotations

import random
import time
import numpy as np
import pygame

from call_of_fire.core.resources import resource_path


class AudioManager:
    """Manages looping OGG music crossfading, Kenney jingles, and positional SFX."""

    MUSIC_FILES = {
        "menu": "assets/audio/music/menu.ogg",
        "calm": "assets/audio/music/calm.ogg",
        "combat": "assets/audio/music/combat.ogg",
        "boss": "assets/audio/music/boss.ogg",
        "endless": "assets/audio/music/endless.ogg",
    }

    JINGLE_FILES = {
        "victory": "assets/kenney/music-jingles/Audio/Hit jingles/jingles_HIT00.ogg",
        "defeat": "assets/kenney/music-jingles/Audio/Hit jingles/jingles_HIT06.ogg",
        "transition": "assets/kenney/music-jingles/Audio/Steel jingles/jingles_STEEL02.ogg",
        "level_up": "assets/kenney/music-jingles/Audio/Steel jingles/jingles_STEEL10.ogg",
    }

    SFX_FILES = {
        "pistol": "assets/audio/sfx/pistol.ogg",
        "smg": "assets/audio/sfx/smg.ogg",
        "shotgun": "assets/audio/sfx/shotgun.ogg",
        "rifle": "assets/audio/sfx/rifle.ogg",
        "rocket_launch": "assets/audio/sfx/rocket_launch.ogg",
        "explosion": "assets/audio/sfx/explosion.ogg",
        "melee": "assets/audio/sfx/melee.ogg",
        "reload": "assets/audio/sfx/reload.ogg",
        "dash": "assets/audio/sfx/dash.ogg",
        "overclock_on": "assets/audio/sfx/overclock_on.ogg",
        "overclock_off": "assets/audio/sfx/overclock_off.ogg",
        "echo_spawn": "assets/audio/sfx/echo_spawn.ogg",
        "alarm": "assets/audio/sfx/alarm.ogg",
        "empty_click": "assets/audio/sfx/empty_click.ogg",
        "pickup": "assets/audio/sfx/pickup.ogg",
        # Verified Kenney audio cues
        "ui_click": "assets/kenney/interface-sounds/Audio/click_001.ogg",
        "ui_hover": "assets/kenney/interface-sounds/Audio/click_003.ogg",
        "ui_back": "assets/kenney/interface-sounds/Audio/back_001.ogg",
        "ui_confirm": "assets/kenney/interface-sounds/Audio/confirmation_001.ogg",
        "footstep": "assets/kenney/impact-sounds/Audio/footstep_concrete_000.ogg",
        "impact_soft": "assets/kenney/impact-sounds/Audio/impactSoft_heavy_000.ogg",
        "impact_metal": "assets/kenney/impact-sounds/Audio/impactMetal_light_000.ogg",
        "impact_wood": "assets/kenney/impact-sounds/Audio/impactWood_medium_000.ogg",
        "door_open": "assets/kenney/sci-fi-sounds/Audio/doorOpen_000.ogg",
        "door_close": "assets/kenney/sci-fi-sounds/Audio/doorClose_000.ogg",
        "laser": "assets/kenney/sci-fi-sounds/Audio/laserSmall_000.ogg",
    }

    def __init__(self, settings: dict) -> None:
        self.settings = settings
        self.enabled = False
        self._sfx_variants: dict[str, list[pygame.mixer.Sound]] = {}
        self._music_sounds: dict[str, pygame.mixer.Sound] = {}
        self._jingles: dict[str, pygame.mixer.Sound] = {}
        self._last_played: dict[str, float] = {}
        self._music_ch_a: pygame.mixer.Channel | None = None
        self._music_ch_b: pygame.mixer.Channel | None = None
        self._current_track: str | None = None
        self._secondary_track: str | None = None
        self._intensity = 0.0
        self._target_intensity = 0.0
        self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(32)
            # Reserve channels 0 and 1 for dual-stem music crossfading
            pygame.mixer.set_reserved(2)
            self._music_ch_a = pygame.mixer.Channel(0)
            self._music_ch_b = pygame.mixer.Channel(1)
            self.enabled = True
        except Exception:
            self.enabled = False

    def _load_sfx(self, name: str) -> list[pygame.mixer.Sound]:
        if name in self._sfx_variants:
            return self._sfx_variants[name]
        rel = self.SFX_FILES.get(name)
        if not rel or not self.enabled:
            return []
        path = resource_path(rel)
        if not path.exists():
            return []
        try:
            base = pygame.mixer.Sound(str(path))
            variants = [base]
            # Create subtle pitch-shifted variants (+/- 6%) using sndarray resampling
            try:
                arr = pygame.sndarray.array(base)
                for ratio in (0.94, 1.06):
                    n_out = max(64, int(len(arr) / ratio))
                    idx = np.linspace(0, len(arr) - 1, n_out).astype(np.int32)
                    variants.append(pygame.sndarray.make_sound(arr[idx]))
            except Exception:
                pass
            self._sfx_variants[name] = variants
            return variants
        except Exception:
            return []

    def _load_music(self, track: str) -> pygame.mixer.Sound | None:
        if track in self._music_sounds:
            return self._music_sounds[track]
        rel = self.MUSIC_FILES.get(track)
        if not rel or not self.enabled:
            return None
        path = resource_path(rel)
        if not path.exists():
            return None
        try:
            snd = pygame.mixer.Sound(str(path))
            self._music_sounds[track] = snd
            return snd
        except Exception:
            return None

    def play_music(self, primary: str, combat_layer: str | None = None) -> None:
        if not self.enabled or not self._music_ch_a or not self._music_ch_b:
            return
        if primary == self._current_track and combat_layer == self._secondary_track:
            return
        self._current_track = primary
        self._secondary_track = combat_layer
        snd_a = self._load_music(primary)
        if snd_a:
            self._music_ch_a.play(snd_a, loops=-1, fade_ms=400)
        else:
            self._music_ch_a.stop()
        if combat_layer:
            snd_b = self._load_music(combat_layer)
            if snd_b:
                self._music_ch_b.play(snd_b, loops=-1, fade_ms=400)
            else:
                self._music_ch_b.stop()
        else:
            self._music_ch_b.fadeout(350)
        self._apply_music_volumes()

    def set_combat_intensity(self, intensity: float) -> None:
        self._target_intensity = max(0.0, min(1.0, intensity))

    def update(self, dt: float) -> None:
        if not self.enabled:
            return
        diff = self._target_intensity - self._intensity
        self._intensity += diff * min(1.0, dt * 2.5)
        self._apply_music_volumes()

    def _apply_music_volumes(self) -> None:
        if not self.enabled or not self._music_ch_a or not self._music_ch_b:
            return
        master = float(self.settings.get("master_volume", 0.8))
        music = float(self.settings.get("music_volume", 0.6))
        vol = max(0.0, min(1.0, master * music))
        if self._secondary_track:
            self._music_ch_a.set_volume(vol * (1.0 - self._intensity * 0.75))
            self._music_ch_b.set_volume(vol * self._intensity)
        else:
            self._music_ch_a.set_volume(vol)
            self._music_ch_b.set_volume(0.0)

    def play_jingle(self, name: str) -> None:
        if not self.enabled:
            return
        snd = self._jingles.get(name)
        if snd is None:
            rel = self.JINGLE_FILES.get(name)
            if not rel:
                return
            path = resource_path(rel)
            if not path.exists():
                return
            try:
                snd = pygame.mixer.Sound(str(path))
                self._jingles[name] = snd
            except Exception:
                return
        master = float(self.settings.get("master_volume", 0.8))
        music = float(self.settings.get("music_volume", 0.6))
        ch = pygame.mixer.find_channel(True)
        if ch:
            ch.set_volume(max(0.0, min(1.0, master * max(music, 0.5))))
            ch.play(snd)

    def play_sfx(
        self,
        name: str,
        world_pos: tuple[float, float] | None = None,
        listener_pos: tuple[float, float] | None = None,
        volume: float = 1.0,
        min_interval: float = 0.045,
    ) -> None:
        if not self.enabled:
            return
        now = time.monotonic()
        if now - self._last_played.get(name, 0.0) < min_interval:
            return
        self._last_played[name] = now

        variants = self._load_sfx(name)
        if not variants:
            return
        snd = random.choice(variants)

        master = float(self.settings.get("master_volume", 0.8))
        sfx = float(self.settings.get("sfx_volume", 0.85))
        gain = max(0.0, min(1.0, master * sfx * volume))
        if gain <= 0.005:
            return

        left = gain
        right = gain
        if world_pos is not None and listener_pos is not None:
            dx = world_pos[0] - listener_pos[0]
            dy = world_pos[1] - listener_pos[1]
            dist = (dx * dx + dy * dy) ** 0.5
            att = max(0.0, 1.0 - dist / 1400.0)
            if att <= 0.02:
                return
            pan = max(-1.0, min(1.0, dx / 700.0))
            left = gain * att * (1.0 - max(0.0, pan) * 0.65)
            right = gain * att * (1.0 + min(0.0, pan) * 0.65)

        ch = pygame.mixer.find_channel(False)
        if ch is not None:
            ch.set_volume(left, right)
            ch.play(snd)
