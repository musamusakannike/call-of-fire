"""Utility/FSM Bot AI with personalities, squad coordination, human-like aim, and F3 debug overlay."""

from __future__ import annotations

import json
import math
import random
from typing import Any
import pygame

from call_of_fire.ai.pathfinding import astar_path
from call_of_fire.ai.perception import SoundEvent, angle_diff_deg, can_see_target, hear_nearest_sound
from call_of_fire.core.resources import resource_path

_AI_DATA: dict[str, Any] | None = None


def load_ai_profiles() -> dict[str, Any]:
    global _AI_DATA
    if _AI_DATA is None:
        _AI_DATA = json.loads(
            resource_path("data", "ai_profiles.json").read_text(encoding="utf-8")
        )
    return _AI_DATA


class SquadCoordinator:
    """Prevents friendly bots from piling onto the exact same tactical tile."""

    def __init__(self) -> None:
        self.claimed_spots: dict[str, tuple[float, float]] = {}

    def claim(self, bot_id: str, x: float, y: float) -> None:
        self.claimed_spots[bot_id] = (x, y)

    def release(self, bot_id: str) -> None:
        self.claimed_spots.pop(bot_id, None)

    def is_crowded(self, bot_id: str, x: float, y: float, min_sep: float = 96.0) -> bool:
        for oid, (ox, oy) in self.claimed_spots.items():
            if oid == bot_id:
                continue
            if math.hypot(ox - x, oy - y) < min_sep:
                return True
        return False


class BotController:
    """Human-like tactical bot AI with amortized updates and strict perception."""

    STATES = (
        "patrol",
        "investigate",
        "chase",
        "take_cover",
        "flank",
        "suppress",
        "retreat",
        "heal",
        "reload",
        "loot",
    )

    def __init__(
        self,
        actor: Any,
        difficulty: str = "Normal",
        personality: str = "rusher",
        squad: SquadCoordinator | None = None,
        slot_index: int = 0,
    ) -> None:
        self.actor = actor
        self.difficulty_name = difficulty
        self.personality_name = personality
        profiles = load_ai_profiles()
        self.diff = profiles["difficulties"].get(difficulty, profiles["difficulties"]["Normal"])
        self.pers = profiles["personalities"].get(personality, profiles["personalities"]["rusher"])
        self.squad = squad or SquadCoordinator()
        self.slot_index = slot_index

        self.state = "patrol"
        self.target: Any | None = None
        self.has_los = False
        self.last_known_pos: tuple[float, float] | None = None
        self.memory_timer = 0.0

        # Human-like reaction & aim settling
        self.reaction_timer = 0.0
        self.aim_focus_time = 0.0
        self.current_aim_error = float(self.diff["aim_error_initial_deg"])
        self.burst_timer = 0.0
        self.mistake_timer = 0.0
        self.flank_side = 1 if random.random() < 0.5 else -1

        # Pathing & stuck recovery
        self.path: list[tuple[float, float]] = []
        self.repath_timer = random.uniform(0.05, 0.35)
        self.patrol_point: tuple[float, float] | None = None
        self._stuck_pos = (actor.x, actor.y)
        self._stuck_timer = 0.0
        self._unstuck_dir: tuple[float, float] | None = None
        self._unstuck_timer = 0.0

        # Output intents consumed by gameplay scene
        self.move_x = 0.0
        self.move_y = 0.0
        self.want_fire = False
        self.want_reload = False
        self.want_dash = False
        self.want_grenade = False
        self.want_melee = False

    def update(
        self,
        dt: float,
        frame_index: int,
        level_map: Any,
        actors: list[Any],
        pickups: list[Any],
        projectiles: list[Any],
        sounds: list[SoundEvent],
        closed_door_rects: list[pygame.FRect] | None = None,
        actor_hash: Any | None = None,
    ) -> None:
        a = self.actor
        if not a.alive:
            self.squad.release(a.id)
            return

        self.want_fire = False
        self.want_reload = False
        self.want_dash = False
        self.want_grenade = False
        self.want_melee = False

        # Spread expensive perception & pathfinding across frames (mod 4)
        do_heavy = ((frame_index + self.slot_index) % 4) == 0

        if do_heavy:
            self._update_perception(level_map, actors, sounds, closed_door_rects)
            self._choose_state(level_map, pickups)

        if self.memory_timer > 0.0:
            self.memory_timer = max(0.0, self.memory_timer - dt)
            if self.memory_timer == 0.0 and not self.has_los:
                self.last_known_pos = None

        # Stuck detection & recovery
        self._stuck_timer += dt
        if self._stuck_timer >= 0.7:
            moved = math.hypot(a.x - self._stuck_pos[0], a.y - self._stuck_pos[1])
            self._stuck_pos = (a.x, a.y)
            self._stuck_timer = 0.0
            if moved < 14.0 and (abs(self.move_x) > 0.1 or abs(self.move_y) > 0.1):
                ang = random.uniform(0.0, math.tau)
                self._unstuck_dir = (math.cos(ang), math.sin(ang))
                self._unstuck_timer = 0.45
                self.path.clear()
                self.patrol_point = None

        if self._unstuck_timer > 0.0 and self._unstuck_dir is not None:
            self._unstuck_timer -= dt
            self.move_x, self.move_y = self._unstuck_dir
            return

        # Dodge incoming projectiles
        if a.dash_cooldown <= 0.0 and random.random() < self.diff["dodge_chance"] * dt * 2.5:
            for proj in projectiles:
                if not proj.alive or proj.team == a.team:
                    continue
                if math.hypot(proj.x - a.x, proj.y - a.y) < 130.0:
                    # Dash perpendicular to projectile velocity
                    pmag = math.hypot(proj.vx, proj.vy) or 1.0
                    self.move_x = -proj.vy / pmag * self.flank_side
                    self.move_y = proj.vx / pmag * self.flank_side
                    self.want_dash = True
                    break

        # Execute state steering + pathing
        self.repath_timer -= dt
        goal = self._compute_goal(level_map, pickups)
        if goal is not None:
            if self.repath_timer <= 0.0 and do_heavy:
                self.repath_timer = random.uniform(0.45, 0.85)
                self.path = astar_path(level_map, (a.x, a.y), goal, max_expansions=320)
                self.squad.claim(a.id, goal[0], goal[1])
            self._follow_path(goal, actors, actor_hash)
        else:
            self.move_x = 0.0
            self.move_y = 0.0

        # Aiming & firing
        self._update_combat(dt, level_map)

    def _update_perception(
        self,
        level_map: Any,
        actors: list[Any],
        sounds: list[SoundEvent],
        closed_door_rects: list[pygame.FRect] | None,
    ) -> None:
        a = self.actor
        best_target = None
        best_dist = 1e9
        v_range = float(self.diff["vision_range"])
        v_fov = float(self.diff["vision_fov_deg"])

        for other in actors:
            if not other.alive or other.id == a.id or other.team == a.team:
                continue
            d = math.hypot(other.x - a.x, other.y - a.y)
            if d < best_dist and can_see_target(a, other, level_map, v_range, v_fov, closed_door_rects):
                best_dist = d
                best_target = other

        if best_target is not None:
            if self.target is None or not self.has_los:
                self.reaction_timer = float(self.diff["reaction_time"])
                self.aim_focus_time = 0.0
            self.target = best_target
            self.has_los = True
            self.last_known_pos = (best_target.x, best_target.y)
            self.memory_timer = 5.5
        else:
            self.has_los = False
            # Listen for gunshots / footsteps if we don't have LOS
            heard = hear_nearest_sound(a, sounds, float(self.diff["hearing_range"]))
            if heard is not None:
                self.last_known_pos = (heard.x, heard.y)
                self.memory_timer = max(self.memory_timer, 4.0)

    def _choose_state(self, level_map: Any, pickups: list[Any]) -> None:
        a = self.actor
        hp_frac = a.hp / max(1.0, a.max_hp)

        if a.reload_timer > 0.0 or a.current_slot.mag == 0:
            if a.current_slot.can_reload():
                self.want_reload = True
                self.state = "reload"
                return

        if hp_frac < self.pers["retreat_hp_frac"]:
            # Look for nearby medkit
            if any(p.alive and p.kind == "medkit" for p in pickups):
                self.state = "heal"
            else:
                self.state = "retreat"
            return

        if self.has_los and self.target is not None:
            dist = math.hypot(self.target.x - a.x, self.target.y - a.y)
            pref = self.pers["preferred_dist"]
            if dist < pref * 0.65 and self.pers["cover_bias"] > 0.5:
                self.state = "take_cover"
            elif random.random() < self.pers["flank_bias"] * 0.35:
                self.state = "flank"
            elif random.random() < self.pers["suppress_bias"] * 0.30 and dist > 200:
                self.state = "suppress"
            else:
                self.state = "chase"
        elif self.last_known_pos is not None:
            self.state = "investigate"
        else:
            # Opportunistic loot if low ammo/grenades
            if a.grenades < 1 and any(p.alive and p.kind in ("ammo", "grenade") for p in pickups):
                self.state = "loot"
            else:
                self.state = "patrol"

    def _compute_goal(self, level_map: Any, pickups: list[Any]) -> tuple[float, float] | None:
        a = self.actor
        if self.state in ("heal", "loot"):
            want_kinds = ("medkit",) if self.state == "heal" else ("ammo", "grenade", "overclock")
            best_p = None
            best_d = 1e9
            for p in pickups:
                if p.alive and p.kind in want_kinds:
                    d = math.hypot(p.x - a.x, p.y - a.y)
                    if d < best_d:
                        best_d = d
                        best_p = p
            if best_p is not None:
                return (best_p.x, best_p.y)

        if self.state in ("retreat", "take_cover", "reload") and self.last_known_pos is not None:
            # Move away from threat toward a walkable spot behind cover
            dx = a.x - self.last_known_pos[0]
            dy = a.y - self.last_known_pos[1]
            mag = math.hypot(dx, dy) or 1.0
            gx = max(64.0, min(level_map.width - 64.0, a.x + (dx / mag) * 220.0))
            gy = max(64.0, min(level_map.height - 64.0, a.y + (dy / mag) * 220.0))
            return (gx, gy)

        if self.state == "flank" and self.last_known_pos is not None:
            tx, ty = self.last_known_pos
            ang = math.atan2(a.y - ty, a.x - tx) + self.flank_side * 1.15
            rad = self.pers["preferred_dist"]
            gx = max(64.0, min(level_map.width - 64.0, tx + math.cos(ang) * rad))
            gy = max(64.0, min(level_map.height - 64.0, ty + math.sin(ang) * rad))
            return (gx, gy)

        if self.state in ("chase", "suppress") and self.last_known_pos is not None:
            tx, ty = self.last_known_pos
            ang = math.atan2(a.y - ty, a.x - tx)
            # Spread squad mates around target angle
            offset_ang = ang + ((self.slot_index % 5) - 2) * 0.35
            rad = self.pers["preferred_dist"]
            gx = max(64.0, min(level_map.width - 64.0, tx + math.cos(offset_ang) * rad))
            gy = max(64.0, min(level_map.height - 64.0, ty + math.sin(offset_ang) * rad))
            return (gx, gy)

        if self.state == "investigate" and self.last_known_pos is not None:
            if math.hypot(self.last_known_pos[0] - a.x, self.last_known_pos[1] - a.y) < 48.0:
                self.last_known_pos = None
                self.state = "patrol"
            else:
                return self.last_known_pos

        # Patrol random walkable tile
        if self.patrol_point is None or math.hypot(self.patrol_point[0] - a.x, self.patrol_point[1] - a.y) < 56.0:
            for _ in range(12):
                c = random.randint(1, level_map.cols - 2)
                r = random.randint(1, level_map.rows - 2)
                if not level_map.is_solid_tile(c, r):
                    wx = (c + 0.5) * level_map.tile_size
                    wy = (r + 0.5) * level_map.tile_size
                    if not self.squad.is_crowded(a.id, wx, wy):
                        self.patrol_point = (wx, wy)
                        break
        return self.patrol_point

    def _follow_path(self, goal: tuple[float, float], actors: list[Any], actor_hash: Any | None = None) -> None:
        a = self.actor
        while self.path and math.hypot(self.path[0][0] - a.x, self.path[0][1] - a.y) < 34.0:
            self.path.pop(0)

        target_pt = self.path[0] if self.path else goal
        dx = target_pt[0] - a.x
        dy = target_pt[1] - a.y
        dist = math.hypot(dx, dy)
        if dist < 12.0:
            self.move_x, self.move_y = 0.0, 0.0
            return
        mx, my = dx / dist, dy / dist

        # Local avoidance from nearby actors via SpatialHash so bots don't stack
        neighbors = actor_hash.query_radius(a.x, a.y, 56.0) if actor_hash is not None else actors
        for other in neighbors:
            if not other.alive or other.id == a.id:
                continue
            odx = a.x - other.x
            ody = a.y - other.y
            od = math.hypot(odx, ody)
            if 1.0 < od < 52.0:
                push = (52.0 - od) / 52.0
                mx += (odx / od) * push * 1.15
                my += (ody / od) * push * 1.15

        mag = math.hypot(mx, my)
        if mag > 1e-4:
            self.move_x = mx / mag
            self.move_y = my / mag
        else:
            self.move_x, self.move_y = 0.0, 0.0

    def _update_combat(self, dt: float, level_map: Any) -> None:
        a = self.actor
        if self.has_los and self.target is not None and self.target.alive:
            if self.reaction_timer > 0.0:
                self.reaction_timer = max(0.0, self.reaction_timer - dt)
            self.aim_focus_time += dt

            # Target leading based on projectile speed and difficulty lead_factor
            t = self.target
            dist = math.hypot(t.x - a.x, t.y - a.y)
            pspd = max(200.0, a.current_weapon.proj_speed)
            lead_t = (dist / pspd) * float(self.diff["lead_factor"])
            aim_x = t.x + t.vx * lead_t
            aim_y = t.y + t.vy * lead_t
            desired_ang = math.degrees(math.atan2(aim_y - a.y, aim_x - a.x))

            # Aim error settles smoothly over time
            init_err = float(self.diff["aim_error_initial_deg"])
            settled = float(self.diff["aim_error_settled_deg"])
            rate = float(self.diff["aim_settle_rate"])
            self.current_aim_error = settled + (init_err - settled) * math.exp(-rate * self.aim_focus_time)

            # Occasional human-like mistake (brief aim slip)
            if self.mistake_timer > 0.0:
                self.mistake_timer -= dt
                jitter = random.uniform(-self.current_aim_error * 2.0, self.current_aim_error * 2.0)
            else:
                if random.random() < float(self.diff["mistake_rate"]) * dt:
                    self.mistake_timer = 0.35
                jitter = random.uniform(-self.current_aim_error, self.current_aim_error)

            diff_ang = angle_diff_deg(a.angle_deg, desired_ang + jitter * 0.25)
            turn_speed = 380.0 * dt
            a.angle_deg = (a.angle_deg + max(-turn_speed, min(turn_speed, diff_ang))) % 360.0

            if self.reaction_timer <= 0.0 and abs(angle_diff_deg(a.angle_deg, desired_ang)) < 22.0:
                if dist < 64.0 and a.melee_cooldown <= 0.0:
                    self.want_melee = True
                elif (
                    a.grenades > 0
                    and a.grenade_cooldown <= 0.0
                    and 160.0 < dist < 440.0
                    and random.random() < float(self.diff["grenade_chance"]) * dt * 0.5
                ):
                    self.want_grenade = True
                else:
                    self.burst_timer -= dt
                    if self.burst_timer <= 0.0:
                        self.want_fire = True
                        if random.random() < 0.06:
                            self.burst_timer = float(self.diff["fire_burst_pause"])
        else:
            # Look along movement direction or toward last known position
            if self.last_known_pos is not None:
                desired = math.degrees(
                    math.atan2(self.last_known_pos[1] - a.y, self.last_known_pos[0] - a.x)
                )
            elif abs(self.move_x) > 0.05 or abs(self.move_y) > 0.05:
                desired = math.degrees(math.atan2(self.move_y, self.move_x))
            else:
                desired = a.angle_deg
            diff_ang = angle_diff_deg(a.angle_deg, desired)
            a.angle_deg = (a.angle_deg + max(-240.0 * dt, min(240.0 * dt, diff_ang))) % 360.0

    def draw_debug(self, surface: pygame.Surface, camera: Any, font: pygame.font.Font) -> None:
        """F3 Debug Overlay: draw vision cone, A* path, last-known position, and state label."""
        a = self.actor
        if not a.alive:
            return
        sx, sy = camera.world_to_screen(a.x, a.y)
        v_range = float(self.diff["vision_range"]) * camera.zoom
        half_fov = math.radians(float(self.diff["vision_fov_deg"]) * 0.5)
        ang = math.radians(a.angle_deg)

        # Vision cone rays
        cone_col = (255, 80, 80) if self.has_los else (80, 220, 255)
        p1 = (sx + math.cos(ang - half_fov) * v_range, sy + math.sin(ang - half_fov) * v_range)
        p2 = (sx + math.cos(ang + half_fov) * v_range, sy + math.sin(ang + half_fov) * v_range)
        pygame.draw.line(surface, cone_col, (sx, sy), p1, 1)
        pygame.draw.line(surface, cone_col, (sx, sy), p2, 1)

        # Path polyline
        if self.path:
            pts = [(sx, sy)] + [camera.world_to_screen(wx, wy) for wx, wy in self.path]
            if len(pts) >= 2:
                pygame.draw.lines(surface, (120, 255, 140), False, pts, 2)

        # Last known position
        if self.last_known_pos:
            lx, ly = camera.world_to_screen(*self.last_known_pos)
            pygame.draw.circle(surface, (255, 210, 60), (int(lx), int(ly)), 6, 2)

        # State + personality label
        lbl = font.render(f"{self.personality_name}:{self.state}", True, (255, 255, 180))
        surface.blit(lbl, (int(sx - lbl.get_width() // 2), int(sy - 34)))
