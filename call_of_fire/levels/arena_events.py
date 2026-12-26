"""Living Arena event director: blackouts, lockdowns, gas leaks, and supply drops with warnings."""

from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Any


@dataclass
class ArenaEvent:
    kind: str  # blackout, lockdown, gas_leak, supply_drop
    warning_timer: float
    active_timer: float
    x: float = 0.0
    y: float = 0.0
    radius: float = 170.0
    triggered: bool = False

    @property
    def label(self) -> str:
        return {
            "blackout": "POWER BLACKOUT",
            "lockdown": "SECTOR LOCKDOWN",
            "gas_leak": "TOXIC GAS LEAK",
            "supply_drop": "SUPPLY DROP INBOUND",
        }.get(self.kind, self.kind.upper())


class LivingArenaDirector:
    """Schedules readable environmental twists that dynamically reshape the fight."""

    EVENT_TYPES = ("blackout", "lockdown", "gas_leak", "supply_drop")

    def __init__(self, map_w: float, map_h: float, enabled: bool = True, interval: float = 26.0) -> None:
        self.map_w = map_w
        self.map_h = map_h
        self.enabled = enabled
        self.interval = interval
        self.cooldown = interval * 0.65
        self.current: ArenaEvent | None = None
        self.gas_zones: list[tuple[float, float, float, float]] = []  # x, y, r, ttl
        self.blackout_alpha = 0.0
        self.lockdown_active = False

    def trigger_now(self, kind: str, x: float | None = None, y: float | None = None) -> ArenaEvent:
        ex = x if x is not None else random.uniform(self.map_w * 0.25, self.map_w * 0.75)
        ey = y if y is not None else random.uniform(self.map_h * 0.25, self.map_h * 0.75)
        dur = {"blackout": 10.0, "lockdown": 9.0, "gas_leak": 12.0, "supply_drop": 4.0}.get(kind, 9.0)
        self.current = ArenaEvent(
            kind=kind,
            warning_timer=3.0,
            active_timer=dur,
            x=ex,
            y=ey,
            radius=185.0,
        )
        return self.current

    def update(self, dt: float) -> list[dict[str, Any]]:
        """Advance timers and return discrete signals (e.g., alarm, spawn_supply, gas_active)."""
        signals: list[dict[str, Any]] = []
        if not self.enabled:
            return signals

        # Update lingering gas zones
        next_gas = []
        for gx, gy, gr, ttl in self.gas_zones:
            ttl -= dt
            if ttl > 0:
                next_gas.append((gx, gy, gr, ttl))
        self.gas_zones = next_gas

        if self.current is None:
            self.blackout_alpha = max(0.0, self.blackout_alpha - dt * 160.0)
            self.lockdown_active = False
            self.cooldown -= dt
            if self.cooldown <= 0.0:
                kind = random.choice(self.EVENT_TYPES)
                ev = self.trigger_now(kind)
                signals.append({"type": "warning", "event": ev})
                self.cooldown = self.interval
            return signals

        ev = self.current
        if ev.warning_timer > 0.0:
            ev.warning_timer -= dt
            if ev.warning_timer <= 0.0 and not ev.triggered:
                ev.triggered = True
                signals.append({"type": "activate", "event": ev})
                if ev.kind == "gas_leak":
                    self.gas_zones.append((ev.x, ev.y, ev.radius, ev.active_timer))
                elif ev.kind == "supply_drop":
                    signals.append({"type": "supply_drop", "x": ev.x, "y": ev.y})
                elif ev.kind == "lockdown":
                    self.lockdown_active = True
        else:
            ev.active_timer -= dt
            if ev.kind == "blackout":
                self.blackout_alpha = min(190.0, self.blackout_alpha + dt * 260.0)
            elif ev.kind == "lockdown":
                self.lockdown_active = True
            if ev.active_timer <= 0.0:
                self.lockdown_active = False
                self.current = None
        return signals
