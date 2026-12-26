"""Data-driven weapon definitions and per-actor weapon inventory."""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

from call_of_fire.core.resources import resource_path

WEAPON_ORDER = ("pistol", "smg", "shotgun", "rifle", "rocket")


@dataclass(frozen=True)
class WeaponSpec:
    id: str
    name: str
    pose: str
    damage: float
    fire_rate: float
    auto: bool
    pellets: int
    spread_deg: float
    recoil: float
    reload_time: float
    mag_size: int
    reserve_max: int
    infinite_reserve: bool
    proj_speed: float
    proj_range: float
    knockback: float
    shake: float
    sfx: str
    tracer_color: tuple[int, int, int]
    explosive: bool
    blast_radius: float
    melee: bool


_SPECS_CACHE: dict[str, WeaponSpec] | None = None


def load_weapon_specs() -> dict[str, WeaponSpec]:
    global _SPECS_CACHE
    if _SPECS_CACHE is not None:
        return _SPECS_CACHE
    raw: dict[str, Any] = json.loads(
        resource_path("data", "weapons.json").read_text(encoding="utf-8")
    )
    specs: dict[str, WeaponSpec] = {}
    for wid, d in raw.items():
        specs[wid] = WeaponSpec(
            id=d["id"],
            name=d["name"],
            pose=d["pose"],
            damage=float(d["damage"]),
            fire_rate=float(d["fire_rate"]),
            auto=bool(d["auto"]),
            pellets=int(d["pellets"]),
            spread_deg=float(d["spread_deg"]),
            recoil=float(d["recoil"]),
            reload_time=float(d["reload_time"]),
            mag_size=int(d["mag_size"]),
            reserve_max=int(d["reserve_max"]),
            infinite_reserve=bool(d["infinite_reserve"]),
            proj_speed=float(d["proj_speed"]),
            proj_range=float(d["proj_range"]),
            knockback=float(d["knockback"]),
            shake=float(d["shake"]),
            sfx=d["sfx"],
            tracer_color=tuple(d["tracer_color"]),
            explosive=bool(d["explosive"]),
            blast_radius=float(d["blast_radius"]),
            melee=bool(d["melee"]),
        )
    _SPECS_CACHE = specs
    return specs


class WeaponSlot:
    """Mutable magazine & reserve ammo state for one owned weapon."""

    def __init__(self, spec: WeaponSpec) -> None:
        self.spec = spec
        self.mag = spec.mag_size
        self.reserve = spec.reserve_max

    def can_reload(self) -> bool:
        if self.mag >= self.spec.mag_size:
            return False
        return self.spec.infinite_reserve or self.reserve > 0

    def finish_reload(self) -> None:
        need = self.spec.mag_size - self.mag
        if need <= 0:
            return
        if self.spec.infinite_reserve:
            self.mag = self.spec.mag_size
        else:
            take = min(need, self.reserve)
            self.mag += take
            self.reserve -= take

    def add_ammo(self, amount: int) -> None:
        if not self.spec.infinite_reserve:
            self.reserve = min(self.spec.reserve_max, self.reserve + amount)
