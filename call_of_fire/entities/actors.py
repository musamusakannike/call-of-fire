"""Actor entity representing players, AI bots, bosses, and temporal echoes."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import math
from typing import Any

from call_of_fire.weapons.system import WEAPON_ORDER, WeaponSlot, load_weapon_specs


@dataclass
class EchoFrame:
    x: float
    y: float
    angle_deg: float
    firing: bool
    weapon_id: str


class Actor:
    """Combatant with 8-way accel/friction movement, dash, weapons, overclock, and echo recording."""

    def __init__(
        self,
        actor_id: str,
        x: float,
        y: float,
        team: int = 0,
        is_player: bool = False,
        player_index: int = -1,
        char_sprite: str = "soldier",
        max_hp: float = 100.0,
        speed: float = 285.0,
        radius: float = 18.0,
        name: str = "OPERATIVE",
        is_boss: bool = False,
        is_echo: bool = False,
        corrupted_echo: bool = False,
        elite_mod: str | None = None,
    ) -> None:
        self.id = actor_id
        self.name = name
        self.x = float(x)
        self.y = float(y)
        self.vx = 0.0
        self.vy = 0.0
        self.angle_deg = 0.0
        self.radius = radius
        self.team = team
        self.is_player = is_player
        self.player_index = player_index
        self.char_sprite = char_sprite
        self.is_boss = is_boss
        self.is_echo = is_echo
        self.corrupted_echo = corrupted_echo
        self.elite_mod = elite_mod

        self.max_hp = max_hp
        self.hp = max_hp
        self.alive = True
        self.speed = speed
        self.accel = 2200.0
        self.friction = 10.5

        # Dash with invulnerability and cooldown
        self.dash_timer = 0.0
        self.dash_duration = 0.16
        self.dash_cooldown = 0.0
        self.dash_cooldown_max = 1.25
        self.dash_speed = 760.0
        self.dash_dir = (1.0, 0.0)
        self.invuln_timer = 0.0

        # Combat state
        specs = load_weapon_specs()
        self.weapons: list[WeaponSlot] = [WeaponSlot(specs[wid]) for wid in WEAPON_ORDER]
        self.weapon_idx = 0
        self.fire_cooldown = 0.0
        self.reload_timer = 0.0
        self.melee_cooldown = 0.0
        self.melee_swing_timer = 0.0
        self.grenades = 3
        self.max_grenades = 5
        self.grenade_cooldown = 0.0

        # Modifiers (Endless upgrades / Overclock / Boss phases)
        self.damage_mult = 1.0
        self.fire_rate_mult = 1.0
        self.speed_mult = 1.0
        self.reload_mult = 1.0
        self.life_steal = 0.0

        # Overclock (Signature Twist #2)
        self.overclock_meter = 0.0  # 0..100
        self.overclock_active = False
        self.overclock_hold_time = 0.0

        # Echo recorder (Signature Twist #1): 10 seconds at 30 Hz = 300 frames
        self.echo_history: deque[EchoFrame] = deque(maxlen=300)
        self._echo_sample_accum = 0.0
        self.echo_playback: list[EchoFrame] = []
        self.echo_playback_idx = 0
        self.echo_ttl = 10.0

        # Boss multi-phase state
        self.boss_phase = 1
        self.boss_attack_timer = 0.0

        # Juice / feedback timers
        self.hit_flash_timer = 0.0
        self.muzzle_flash_timer = 0.0
        self.footstep_timer = 0.0
        self.recoil_offset = 0.0

        # Score / match stats
        self.kills = 0
        self.deaths = 0
        self.score = 0
        self.respawn_timer = 0.0
        self.spawn_pos = (float(x), float(y))

        # AI link
        self.ai_controller: Any = None

    @property
    def current_slot(self) -> WeaponSlot:
        return self.weapons[self.weapon_idx]

    @property
    def current_weapon(self):
        return self.weapons[self.weapon_idx].spec

    def select_weapon(self, idx: int) -> None:
        idx = idx % len(self.weapons)
        if idx != self.weapon_idx:
            self.weapon_idx = idx
            self.reload_timer = 0.0

    def select_weapon_by_id(self, wid: str) -> None:
        for i, slot in enumerate(self.weapons):
            if slot.spec.id == wid:
                self.select_weapon(i)
                return

    def start_dash(self, dx: float, dy: float) -> bool:
        if self.dash_cooldown > 0.0 or self.dash_timer > 0.0 or not self.alive:
            return False
        mag = math.hypot(dx, dy)
        if mag < 0.1:
            rad = math.radians(self.angle_deg)
            dx, dy = math.cos(rad), math.sin(rad)
        else:
            dx, dy = dx / mag, dy / mag
        self.dash_dir = (dx, dy)
        self.dash_timer = self.dash_duration
        self.invuln_timer = max(self.invuln_timer, self.dash_duration + 0.06)
        self.dash_cooldown = self.dash_cooldown_max
        return True

    def start_reload(self) -> bool:
        if self.reload_timer > 0.0:
            return False
        slot = self.current_slot
        if not slot.can_reload():
            return False
        self.reload_timer = slot.spec.reload_time / max(self.reload_mult, 0.25)
        return True

    def toggle_overclock(self) -> bool:
        if self.overclock_active:
            self.overclock_active = False
            self.overclock_hold_time = 0.0
            return True
        if self.overclock_meter >= 25.0:
            self.overclock_active = True
            self.overclock_hold_time = 0.0
            return True
        return False

    def add_overclock(self, amount: float) -> None:
        self.overclock_meter = min(100.0, self.overclock_meter + amount)

    def apply_damage(
        self,
        amount: float,
        knock_x: float = 0.0,
        knock_y: float = 0.0,
        ignore_invuln: bool = False,
    ) -> float:
        if not self.alive:
            return 0.0
        if self.invuln_timer > 0.0 and not ignore_invuln:
            return 0.0
        actual = max(0.0, float(amount))
        self.hp -= actual
        self.hit_flash_timer = 0.12
        self.vx += knock_x
        self.vy += knock_y
        if self.hp <= 0.0:
            self.hp = 0.0
            self.alive = False
            self.overclock_active = False
        return actual

    def heal(self, amount: float) -> float:
        if not self.alive:
            return 0.0
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - before

    def update_timers(self, dt: float) -> bool:
        """Advance cooldowns, reload, overclock drain, and echo recording.

        Returns True if reload completed this tick.
        """
        reload_done = False
        if self.fire_cooldown > 0.0:
            self.fire_cooldown = max(0.0, self.fire_cooldown - dt)
        if self.melee_cooldown > 0.0:
            self.melee_cooldown = max(0.0, self.melee_cooldown - dt)
        if self.melee_swing_timer > 0.0:
            self.melee_swing_timer = max(0.0, self.melee_swing_timer - dt)
        if self.grenade_cooldown > 0.0:
            self.grenade_cooldown = max(0.0, self.grenade_cooldown - dt)
        if self.dash_cooldown > 0.0:
            self.dash_cooldown = max(0.0, self.dash_cooldown - dt)
        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)
        if self.hit_flash_timer > 0.0:
            self.hit_flash_timer = max(0.0, self.hit_flash_timer - dt)
        if self.muzzle_flash_timer > 0.0:
            self.muzzle_flash_timer = max(0.0, self.muzzle_flash_timer - dt)
        if self.recoil_offset > 0.0:
            self.recoil_offset = max(0.0, self.recoil_offset - dt * 28.0)

        if self.reload_timer > 0.0:
            self.reload_timer -= dt
            if self.reload_timer <= 0.0:
                self.reload_timer = 0.0
                self.current_slot.finish_reload()
                reload_done = True

        # Overclock active consumption & overhold health drain
        if self.overclock_active and self.alive:
            self.overclock_hold_time += dt
            self.overclock_meter -= dt * 16.0
            # Holding Overclock past 3.5s drains health (risk/reward twist!)
            if self.overclock_hold_time > 3.5:
                drain = 11.0 * dt
                self.hp = max(1.0, self.hp - drain)
            if self.overclock_meter <= 0.0:
                self.overclock_meter = 0.0
                self.overclock_active = False
                self.overclock_hold_time = 0.0

        return reload_done

    def update_movement(self, dt: float, move_x: float, move_y: float) -> None:
        if not self.alive:
            self.vx = 0.0
            self.vy = 0.0
            return
        if self.dash_timer > 0.0:
            self.dash_timer = max(0.0, self.dash_timer - dt)
            self.vx = self.dash_dir[0] * self.dash_speed
            self.vy = self.dash_dir[1] * self.dash_speed
            return

        oc_boost = 1.22 if self.overclock_active else 1.0
        max_spd = self.speed * self.speed_mult * oc_boost
        if abs(move_x) > 0.01 or abs(move_y) > 0.01:
            self.vx += move_x * self.accel * dt
            self.vy += move_y * self.accel * dt
        # Exponential friction
        drag = math.exp(-self.friction * dt)
        self.vx *= drag
        self.vy *= drag

        spd = math.hypot(self.vx, self.vy)
        if spd > max_spd:
            scale = max_spd / spd
            self.vx *= scale
            self.vy *= scale

    def record_echo_sample(self, dt: float, firing: bool) -> None:
        if not self.is_player or not self.alive:
            return
        self._echo_sample_accum += dt
        if self._echo_sample_accum >= (1.0 / 30.0):
            self._echo_sample_accum -= 1.0 / 30.0
            self.echo_history.append(
                EchoFrame(
                    x=self.x,
                    y=self.y,
                    angle_deg=self.angle_deg,
                    firing=firing,
                    weapon_id=self.current_weapon.id,
                )
            )
