"""Core GameplayScene supporting Story, Endless, Versus AI, and 2-4P Local Multiplayer."""

from __future__ import annotations

import json
import math
import random
from typing import Any
import pygame

from call_of_fire.ai.controller import BotController, SquadCoordinator
from call_of_fire.ai.perception import SoundEvent
from call_of_fire.core.camera import Camera
from call_of_fire.core.config import (
    TEAM_STYLES,
    UI_ACCENT,
    UI_ACCENT_BRIGHT,
    UI_CYAN,
    UI_DANGER,
    UI_SUCCESS,
    UI_TEXT,
)
from call_of_fire.core.resources import resource_path
from call_of_fire.core.spatial import ObjectPool, SpatialHash
from call_of_fire.entities.actors import Actor, EchoFrame
from call_of_fire.entities.effects import Decal, FloatingNumber, Particle, Tracer
from call_of_fire.entities.projectiles import Grenade, Projectile
from call_of_fire.entities.props import PROP_DEFAULTS, EscortVIP, Pickup, Prop
from call_of_fire.levels.arena_events import LivingArenaDirector
from call_of_fire.levels.map_data import LevelMap, load_level
from call_of_fire.scenes.base import Scene
from call_of_fire.ui.hud import HUDRenderer, draw_team_marker
from call_of_fire.weapons.system import load_weapon_specs

PLAYER_SPRITES = ("soldier", "man_blue", "woman_green", "survivor")
BOT_SPRITES = ("hitman", "robot", "man_brown", "man_old", "zombie")
PERSONALITIES = ("rusher", "sniper", "ambusher", "support", "coward")
ELITE_MODS = ("VAMPIRIC", "JUGGERNAUT", "HASTE", "EXPLOSIVE")


class GameplayScene(Scene):
    """Unified simulation & renderer for all gameplay modes."""

    is_gameplay = True

    def __init__(
        self,
        app: Any,
        mode: str = "story",
        level_path: str = "data/levels/test_arena.json",
        num_players: int = 1,
        num_bots: int = 4,
        difficulty: str | None = None,
        team_mode: bool = False,
        score_limit: int = 15,
        time_limit: float = 180.0,
        seed: int | None = None,
        split_screen: bool | None = None,
    ) -> None:
        super().__init__(app)
        self.mode = mode  # story, endless, versus, mp_dm, mp_tdm, mp_koth, coop_story, coop_endless
        self.level_path = level_path
        self.num_players = max(0, min(4, num_players))
        self.num_bots = max(0, min(100, num_bots))
        self.difficulty = difficulty or str(app.settings.get("difficulty", "Normal"))
        self.team_mode = team_mode or mode in ("mp_tdm", "story", "coop_story", "endless", "coop_endless")
        self.score_limit = score_limit
        self.time_limit = time_limit
        self.seed = seed if seed is not None else random.randint(10000, 999999)
        self.rng = random.Random(self.seed)
        self.split_screen = (
            bool(app.settings.get("split_screen_2p", False))
            if split_screen is None
            else split_screen
        )

        self.level_map: LevelMap = load_level(level_path)
        self.level_surface: pygame.Surface | None = None

        self.camera = Camera(app.width, app.height)
        self.camera_p2 = Camera(app.width // 2, app.height)
        self.hud = HUDRenderer(app.assets)

        self.actors: list[Actor] = []
        self.players: list[Actor] = []
        self.props: list[Prop] = []
        self.pickups: list[Pickup] = []
        self.grenades: list[Grenade] = []
        self.decals: list[Decal] = []
        self.tracers: list[Tracer] = []
        self.damage_nums: list[FloatingNumber] = []
        self.sounds: list[SoundEvent] = []
        self.vip: EscortVIP | None = None
        self.boss: Actor | None = None

        self.proj_pool: ObjectPool[Projectile] = ObjectPool(Projectile, prealloc=256)
        self.part_pool: ObjectPool[Particle] = ObjectPool(Particle, prealloc=256)
        self.actor_hash: SpatialHash[Actor] = SpatialHash(128.0)

        self.squad_coordinators: dict[int, SquadCoordinator] = {}
        self.arena_director = LivingArenaDirector(
            self.level_map.width,
            self.level_map.height,
            enabled=self.level_map.arena_events_enabled,
        )

        # Simulation state
        self.frame_index = 0
        self.elapsed = 0.0
        self.hit_stop_timer = 0.0
        self.debug_overlay = False
        self.match_over = False
        self.victory = False
        self.result_summary = ""
        self.total_kills = 0
        self.total_score = 0

        # Story dialogue & checkpoints
        self.dialogue_queue: list[dict[str, str]] = list(self.level_map.dialogue)
        self.active_dialogue: dict[str, str] | None = (
            self.dialogue_queue.pop(0) if self.dialogue_queue else None
        )
        self.active_checkpoint: tuple[float, float] = self.level_map.player_spawns[0]
        self.hold_progress = 0.0
        self.echo_interval_timer = self.level_map.echo_interval

        # KOTH state
        self.koth_scores: dict[int, float] = {0: 0.0, 1: 0.0, 2: 0.0, 3: 0.0}

        # Endless AI Director state
        self.endless_wave = 1
        self.endless_relief_timer = 0.0
        self.endless_to_spawn = 0
        self.endless_spawn_timer = 0.0
        self.upgrade_pool = json.loads(
            resource_path("data", "upgrades.json").read_text(encoding="utf-8")
        )
        self.pending_upgrade = False

        self._setup_world()

    def on_enter(self) -> None:
        self.level_surface = self.level_map.build_surface(self.app.assets)
        if self.mode in ("endless", "coop_endless"):
            self.app.audio.play_music("endless")
        elif self.boss is not None:
            self.app.audio.play_music("boss")
        else:
            self.app.audio.play_music(self.level_map.music, self.level_map.combat_music)

    def on_resize(self, width: int, height: int) -> None:
        self.camera.resize(width, height)
        self.camera_p2.resize(max(1, width // 2), height)

    def _squad_for(self, team: int) -> SquadCoordinator:
        sq = self.squad_coordinators.get(team)
        if sq is None:
            sq = SquadCoordinator()
            self.squad_coordinators[team] = sq
        return sq

    def _setup_world(self) -> None:
        ts = self.level_map.tile_size

        # 1. Props (destructible cover, shiftable furniture, barrels, doors, switches, bushes)
        for idx, pd in enumerate(self.level_map.props_data):
            wx = (float(pd["col"]) + 0.5) * ts
            wy = (float(pd["row"]) + 0.5) * ts
            kind = pd["kind"]
            d_tile, d_w, d_h, d_hp, d_solid, d_push, d_mass, d_dest = PROP_DEFAULTS.get(
                kind, PROP_DEFAULTS["crate"]
            )
            self.props.append(
                Prop(
                    prop_id=pd.get("id", f"prop_{idx}"),
                    kind=kind,
                    x=wx,
                    y=wy,
                    w=float(pd.get("w", d_w)),
                    h=float(pd.get("h", d_h)),
                    hp=float(pd.get("hp", d_hp)),
                    max_hp=float(pd.get("hp", d_hp)),
                    solid=bool(pd.get("solid", d_solid)),
                    pushable=bool(pd.get("pushable", d_push)),
                    mass=float(pd.get("mass", d_mass)),
                    destructible=bool(pd.get("destructible", d_dest)),
                    angle=float(pd.get("angle", 0.0)),
                    tile_key=str(pd.get("tile", d_tile)),
                    locked_by=pd.get("locked_by", ""),
                    target_id=pd.get("target_id", ""),
                    orientation=pd.get("orientation", "h"),
                )
            )

        # 2. Pickups
        for pk in self.level_map.pickups_data:
            self.pickups.append(
                Pickup(
                    kind=pk["kind"],
                    x=(pk["col"] + 0.5) * ts,
                    y=(pk["row"] + 0.5) * ts,
                    value=float(pk.get("value", 35.0)),
                )
            )

        # 3. Players
        for p_idx in range(self.num_players):
            sp = self.level_map.player_spawns[p_idx % len(self.level_map.player_spawns)]
            if self.mode in ("mp_dm", "mp_koth"):
                team = p_idx
            elif self.mode == "mp_tdm":
                team = p_idx % 2
            else:
                team = 0
            p = Actor(
                actor_id=f"player_{p_idx}",
                x=sp[0],
                y=sp[1],
                team=team,
                is_player=True,
                player_index=p_idx,
                char_sprite=PLAYER_SPRITES[p_idx % len(PLAYER_SPRITES)],
                max_hp=120.0 if self.mode in ("story", "coop_story", "endless", "coop_endless") else 100.0,
                speed=295.0,
                name=f"ALPHA-{p_idx + 1}",
            )
            self.players.append(p)
            self.actors.append(p)

        # 4. VIP (Story escort objective)
        if self.level_map.vip_data:
            vd = self.level_map.vip_data
            wps = [((w[0] + 0.5) * ts, (w[1] + 0.5) * ts) for w in vd.get("waypoints", [])]
            self.vip = EscortVIP(
                x=(vd["col"] + 0.5) * ts,
                y=(vd["row"] + 0.5) * ts,
                waypoints=wps,
            )

        # 5. Enemies / Bots
        if self.mode in ("story", "coop_story"):
            for i, ed in enumerate(self.level_map.enemy_spawns):
                self._spawn_bot(
                    bot_id=f"enemy_{i}",
                    x=(ed["col"] + 0.5) * ts,
                    y=(ed["row"] + 0.5) * ts,
                    team=99,
                    personality=ed.get("personality", PERSONALITIES[i % len(PERSONALITIES)]),
                    weapon_id=ed.get("weapon", "pistol"),
                    sprite=ed.get("sprite", BOT_SPRITES[i % len(BOT_SPRITES)]),
                    hp=float(ed.get("hp", 75.0)),
                    slot_idx=i,
                )
            if self.level_map.boss_data:
                bd = self.level_map.boss_data
                boss = self._spawn_bot(
                    bot_id="boss_0",
                    x=(bd["col"] + 0.5) * ts,
                    y=(bd["row"] + 0.5) * ts,
                    team=99,
                    personality="rusher",
                    weapon_id=bd.get("weapon", "rifle"),
                    sprite=bd.get("sprite", "robot"),
                    hp=float(bd.get("hp", 650.0)),
                    slot_idx=99,
                    is_boss=True,
                    name=bd.get("name", "WARDEN MK-IV"),
                )
                boss.radius = 26.0
                self.boss = boss
        elif self.mode in ("endless", "coop_endless"):
            self._start_endless_wave(1)
        else:
            # Versus AI or Local MP with bots filling slots
            spawns = list(self.level_map.player_spawns) + [
                ((e["col"] + 0.5) * ts, (e["row"] + 0.5) * ts)
                for e in self.level_map.enemy_spawns
            ]
            if not spawns:
                spawns = [(self.level_map.width * 0.5, self.level_map.height * 0.5)]
            for i in range(self.num_bots):
                sp = spawns[(self.num_players + i) % len(spawns)]
                if self.team_mode:
                    team = (self.num_players + i) % 2
                else:
                    team = 10 + i
                w_id = ("pistol", "smg", "shotgun", "rifle")[i % 4]
                self._spawn_bot(
                    bot_id=f"bot_{i}",
                    x=sp[0],
                    y=sp[1],
                    team=team,
                    personality=PERSONALITIES[i % len(PERSONALITIES)],
                    weapon_id=w_id,
                    sprite=BOT_SPRITES[i % len(BOT_SPRITES)],
                    hp=100.0,
                    slot_idx=i,
                    name=f"BOT-{i + 1}",
                )

        if self.players:
            self.camera.snap_to(self.players[0].x, self.players[0].y)
            if len(self.players) > 1:
                self.camera_p2.snap_to(self.players[1].x, self.players[1].y)
        else:
            self.camera.snap_to(self.level_map.width * 0.5, self.level_map.height * 0.5)

    def _spawn_bot(
        self,
        bot_id: str,
        x: float,
        y: float,
        team: int,
        personality: str,
        weapon_id: str,
        sprite: str,
        hp: float,
        slot_idx: int,
        is_boss: bool = False,
        name: str = "HOSTILE",
        elite_mod: str | None = None,
    ) -> Actor:
        if elite_mod == "JUGGERNAUT":
            hp *= 1.85
        bot = Actor(
            actor_id=bot_id,
            x=x,
            y=y,
            team=team,
            is_player=False,
            char_sprite=sprite,
            max_hp=hp,
            speed=245.0 if not is_boss else 210.0,
            name=f"[{elite_mod}] {name}" if elite_mod else name,
            is_boss=is_boss,
            elite_mod=elite_mod,
        )
        if elite_mod == "HASTE":
            bot.speed_mult = 1.32
            bot.fire_rate_mult = 1.25
        elif elite_mod == "VAMPIRIC":
            bot.life_steal = 12.0
        bot.select_weapon_by_id(weapon_id)
        bot.ai_controller = BotController(
            bot,
            difficulty=self.difficulty,
            personality=personality,
            squad=self._squad_for(team),
            slot_index=slot_idx,
        )
        self.actors.append(bot)
        return bot

    def _start_endless_wave(self, wave: int) -> None:
        self.endless_wave = wave
        # AI Director scales pressure with wave count & inserts relief window
        self.endless_to_spawn = 4 + wave * 2 + (len(self.players) - 1) * 2
        self.endless_spawn_timer = 0.6
        # Every 3rd wave spawns a mini-boss
        if wave % 3 == 0:
            sx, sy = self._pick_far_spawn()
            mb = self._spawn_bot(
                bot_id=f"miniboss_w{wave}",
                x=sx,
                y=sy,
                team=99,
                personality="rusher",
                weapon_id="rocket" if wave >= 6 else "shotgun",
                sprite="robot",
                hp=300.0 + wave * 45.0,
                slot_idx=wave,
                is_boss=True,
                name=f"APEX ENFORCER W{wave}",
            )
            mb.radius = 24.0
            self.boss = mb
        # Spawn a corrupted echo on wave 2+
        if wave >= 2 and self.players and len(self.players[0].echo_history) > 25:
            self._spawn_echo(self.players[0], corrupted=True)

    def _pick_far_spawn(self) -> tuple[float, float]:
        ts = self.level_map.tile_size
        best = (self.level_map.width * 0.5, self.level_map.height * 0.5)
        best_d = -1.0
        for _ in range(16):
            c = self.rng.randint(1, self.level_map.cols - 2)
            r = self.rng.randint(1, self.level_map.rows - 2)
            if self.level_map.is_solid_tile(c, r):
                continue
            wx, wy = (c + 0.5) * ts, (r + 0.5) * ts
            d = min(
                (math.hypot(wx - p.x, wy - p.y) for p in self.players if p.alive),
                default=500.0,
            )
            if d > best_d:
                best_d = d
                best = (wx, wy)
        return best

    def _spawn_echo(self, source: Actor, corrupted: bool = False) -> None:
        if len(source.echo_history) < 10:
            return
        frames = list(source.echo_history)
        f0 = frames[0]
        team = 99 if corrupted else source.team
        echo = Actor(
            actor_id=f"echo_{self.frame_index}_{source.id}",
            x=f0.x,
            y=f0.y,
            team=team,
            is_player=False,
            char_sprite=source.char_sprite,
            max_hp=65.0 if corrupted else 85.0,
            speed=source.speed,
            name="CORRUPTED ECHO" if corrupted else "ECHO GHOST",
            is_echo=True,
            corrupted_echo=corrupted,
        )
        echo.echo_playback = frames
        echo.echo_playback_idx = 0
        echo.echo_ttl = 10.0
        self.actors.append(echo)
        self.app.audio.play_sfx("echo_spawn", (echo.x, echo.y), (source.x, source.y))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F3:
                self.debug_overlay = not self.debug_overlay
            elif self.active_dialogue and event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_f):
                self._advance_dialogue()
            elif event.key == pygame.K_ESCAPE:
                self._open_pause()

    def _advance_dialogue(self) -> None:
        if self.dialogue_queue:
            self.active_dialogue = self.dialogue_queue.pop(0)
        else:
            self.active_dialogue = None
        self.app.audio.play_sfx("ui_click")

    def _open_pause(self) -> None:
        if self.app._pause_factory:
            self.app.input.clear_held()
            self.app.push_scene(self.app._pause_factory(self.app, "PAUSED"))

    def apply_endless_upgrade(self, upgrade: dict[str, Any]) -> None:
        stat = upgrade["stat"]
        delta = float(upgrade["delta"])
        for p in self.players:
            if stat == "max_hp":
                p.max_hp += delta
                p.hp = p.max_hp
            elif stat == "grenades":
                p.max_grenades += int(delta)
                p.grenades = p.max_grenades
                for slot in p.weapons:
                    slot.reserve = slot.spec.reserve_max
            elif stat == "overclock":
                p.add_overclock(delta)
            elif stat == "damage_mult":
                p.damage_mult += delta
            elif stat == "fire_rate_mult":
                p.fire_rate_mult += delta
            elif stat == "speed_mult":
                p.speed_mult += delta
            elif stat == "reload_mult":
                p.reload_mult += delta
            elif stat == "life_steal":
                p.life_steal += delta
        self.pending_upgrade = False
        self._start_endless_wave(self.endless_wave + 1)

    def update(self, dt: float) -> None:
        if self.match_over or self.pending_upgrade:
            return

        self.frame_index += 1
        self.elapsed += dt

        # Hit-stop micro-freeze for impact juice (unless reduced motion)
        if self.hit_stop_timer > 0.0:
            self.hit_stop_timer = max(0.0, self.hit_stop_timer - dt)
            return

        # Overclock slows enemies & enemy projectiles
        any_oc = any(p.alive and p.overclock_active for p in self.players)
        enemy_dt = dt * (0.42 if any_oc else 1.0)

        # Expire AI sound events
        self.sounds = [s for s in self.sounds if (setattr(s, "ttl", s.ttl - dt) or True) and s.ttl > 0.0]

        # Living Arena events
        for sig in self.arena_director.update(dt):
            if sig["type"] == "warning":
                self.app.audio.play_sfx("alarm")
            elif sig["type"] == "supply_drop":
                sx, sy = sig["x"], sig["y"]
                self.pickups.append(Pickup("medkit", sx - 24, sy, 45.0))
                self.pickups.append(Pickup("ammo", sx + 24, sy, 40.0))
                self.pickups.append(Pickup("overclock", sx, sy + 24, 35.0))
                self.app.audio.play_sfx("pickup")

        # Update props (switches, doors, traps, lockdowns)
        solid_prop_rects: list[pygame.FRect] = []
        closed_door_rects: list[pygame.FRect] = []
        active_switches: set[str] = set()

        for pr in self.props:
            if not pr.alive:
                continue
            if pr.hit_flash > 0.0:
                pr.hit_flash = max(0.0, pr.hit_flash - dt)
            if pr.cooldown > 0.0:
                pr.cooldown = max(0.0, pr.cooldown - dt)
            if pr.kind == "switch":
                pr.pressed = any(
                    a.alive and math.hypot(a.x - pr.x, a.y - pr.y) < 34.0
                    for a in self.actors
                    if a.is_player or (a.is_echo and not a.corrupted_echo)
                )
                if pr.pressed and pr.target_id:
                    active_switches.add(pr.target_id)

        for pr in self.props:
            if not pr.alive:
                continue
            if pr.kind == "door":
                if self.arena_director.lockdown_active:
                    pr.is_open = False
                elif pr.locked_by:
                    pr.is_open = pr.prop_id in active_switches
                else:
                    # Auto-open when actor approaches
                    near = any(
                        a.alive and math.hypot(a.x - pr.x, a.y - pr.y) < 68.0
                        for a in self.actors
                    )
                    if near != pr.is_open:
                        self.app.audio.play_sfx("door_open" if near else "door_close")
                    pr.is_open = near
                pr.solid = not pr.is_open
                if pr.solid:
                    r = pygame.FRect(pr.x - pr.w * 0.5, pr.y - pr.h * 0.5, pr.w, pr.h)
                    solid_prop_rects.append(r)
                    closed_door_rects.append(r)
            elif pr.solid:
                solid_prop_rects.append(
                    pygame.FRect(pr.x - pr.w * 0.5, pr.y - pr.h * 0.5, pr.w, pr.h)
                )
            elif pr.kind == "trap" and pr.cooldown <= 0.0:
                for a in self.actors:
                    if a.alive and math.hypot(a.x - pr.x, a.y - pr.y) < 28.0:
                        self._damage_actor(a, 24.0, None, 0.0, 0.0)
                        pr.cooldown = 1.6
                        self.app.audio.play_sfx("impact_metal", (pr.x, pr.y), self._listener_pos())
                        break

        # Periodic Echo in Story mode (helps solve puzzles & draw fire)
        if self.mode in ("story", "coop_story") and self.players:
            self.echo_interval_timer -= dt
            if self.echo_interval_timer <= 0.0:
                self.echo_interval_timer = self.level_map.echo_interval
                if self.players[0].alive and len(self.players[0].echo_history) > 30:
                    self._spawn_echo(self.players[0], corrupted=False)

        # Rebuild Actor SpatialHash
        self.actor_hash.clear()
        for a in self.actors:
            if a.alive:
                self.actor_hash.insert(a, a.x, a.y, a.radius)

        # Update Players
        for p in self.players:
            self._update_player(p, dt, solid_prop_rects)

        # Update Bots, Bosses, and Echoes
        for a in list(self.actors):
            if a.is_player:
                continue
            if a.is_echo:
                self._update_echo(a, dt if not a.corrupted_echo else enemy_dt)
            elif a.alive:
                self._update_bot(a, enemy_dt, solid_prop_rects, closed_door_rects)
            elif self.mode in ("versus", "mp_dm", "mp_tdm", "mp_koth"):
                a.respawn_timer -= dt
                if a.respawn_timer <= 0.0:
                    self._respawn_actor(a)

        # Shiftable prop physics (actors pushing chairs/tables/crates/barrels + sliding friction)
        self._update_shiftable_props(dt)

        # Remove dead echoes
        self.actors = [a for a in self.actors if not (a.is_echo and not a.alive)]

        # Gas leak damage
        for gx, gy, gr, _ in self.arena_director.gas_zones:
            for a in self.actors:
                if a.alive and math.hypot(a.x - gx, a.y - gy) < gr:
                    a.apply_damage(16.0 * dt, ignore_invuln=True)

        # Update VIP (Escort objective)
        if self.vip and self.vip.alive and not self.vip.reached_goal:
            if self.vip.hit_flash > 0:
                self.vip.hit_flash = max(0.0, self.vip.hit_flash - dt)
            if self.vip.waypoints and self.vip.wp_index < len(self.vip.waypoints):
                # VIP advances when a player is nearby
                near_p = any(
                    p.alive and math.hypot(p.x - self.vip.x, p.y - self.vip.y) < 220.0
                    for p in self.players
                )
                if near_p:
                    wx, wy = self.vip.waypoints[self.vip.wp_index]
                    dx, dy = wx - self.vip.x, wy - self.vip.y
                    d = math.hypot(dx, dy)
                    if d < 22.0:
                        self.vip.wp_index += 1
                        if self.vip.wp_index >= len(self.vip.waypoints):
                            self.vip.reached_goal = True
                    else:
                        self.vip.x += (dx / d) * self.vip.speed * dt
                        self.vip.y += (dy / d) * self.vip.speed * dt

        # Update Projectiles (pooled + spatial hash)
        self._update_projectiles(dt, enemy_dt, any_oc, solid_prop_rects)

        # Update Grenades
        self._update_grenades(dt, solid_prop_rects)

        # Update Pickups
        self._update_pickups(dt)

        # Update Particles, Tracers, Floating Numbers
        self._update_effects(dt)

        # Update Cameras
        self._update_cameras(dt)

        # Music combat intensity crossfade
        in_combat = any(
            not a.is_player and a.alive and a.ai_controller and a.ai_controller.has_los
            for a in self.actors
        )
        self.app.audio.set_combat_intensity(1.0 if (in_combat or len(self.proj_pool) > 4) else 0.15)

        # Check mode win / wave / score conditions
        self._update_objectives(dt)

    def _listener_pos(self) -> tuple[float, float]:
        if self.players:
            return (self.players[0].x, self.players[0].y)
        return (self.camera.x, self.camera.y)

    def _update_player(self, p: Actor, dt: float, solid_rects: list[pygame.FRect]) -> None:
        if not p.alive:
            p.respawn_timer -= dt
            if p.respawn_timer <= 0.0:
                if self.mode in ("versus", "mp_dm", "mp_tdm", "mp_koth"):
                    self._respawn_actor(p)
                elif self.mode in ("story", "coop_story"):
                    # Respawn at checkpoint & spawn death echo!
                    p.x, p.y = self.active_checkpoint
                    p.hp = p.max_hp
                    p.alive = True
                    p.invuln_timer = 1.2
            return

        inp = self.app.input.get_player_state(p.player_index)
        if inp.pause:
            self._open_pause()
            return
        if inp.interact and self.active_dialogue:
            self._advance_dialogue()

        p.update_timers(dt)
        if inp.weapon_slot is not None and inp.weapon_slot < len(p.weapons):
            p.select_weapon(inp.weapon_slot)
        if inp.next_weapon:
            p.select_weapon(p.weapon_idx + 1)
        if inp.prev_weapon:
            p.select_weapon(p.weapon_idx - 1)
        if inp.reload and p.start_reload():
            self.app.audio.play_sfx("reload", (p.x, p.y), self._listener_pos())
        if inp.overclock and p.toggle_overclock():
            self.app.audio.play_sfx(
                "overclock_on" if p.overclock_active else "overclock_off"
            )
        if inp.dash and p.start_dash(inp.move_x, inp.move_y):
            self.app.audio.play_sfx("dash", (p.x, p.y), self._listener_pos())
            self._spawn_burst(p.x, p.y, (110, 225, 255), 8, 160.0)

        p.update_movement(dt, inp.move_x, inp.move_y)
        p.x, p.y, _ = self.level_map.resolve_circle(
            p.x + p.vx * dt, p.y + p.vy * dt, p.radius, solid_rects
        )

        # Footstep sound for AI hearing & audio
        if math.hypot(p.vx, p.vy) > 90.0:
            p.footstep_timer -= dt
            if p.footstep_timer <= 0.0:
                p.footstep_timer = 0.34
                self.sounds.append(SoundEvent(p.x, p.y, 170.0, p.team, "footstep", 0.35))
                self.app.audio.play_sfx("footstep", (p.x, p.y), self._listener_pos(), volume=0.25)

        # Aiming (Mouse for P1, or Stick / Keyboard Aim + optional KB Aim Assist)
        if inp.use_mouse_aim:
            cam = self.camera
            mx, my = inp.mouse_screen_pos
            if self.split_screen and len(self.players) == 2 and p.player_index == 0:
                wx, wy = cam.screen_to_world(mx, my)
            else:
                wx, wy = cam.screen_to_world(mx, my)
            p.angle_deg = math.degrees(math.atan2(wy - p.y, wx - p.x)) % 360.0
        elif abs(inp.aim_x) > 0.05 or abs(inp.aim_y) > 0.05:
            raw_ang = math.degrees(math.atan2(inp.aim_y, inp.aim_x)) % 360.0
            # Optional Aim Assist for keyboard-only players
            if self.app.settings.get("aim_assist_kb", True):
                raw_ang = self._apply_aim_assist(p, raw_ang)
            p.angle_deg = raw_ang
        elif abs(inp.move_x) > 0.1 or abs(inp.move_y) > 0.1:
            p.angle_deg = math.degrees(math.atan2(inp.move_y, inp.move_x)) % 360.0

        fired = False
        if inp.melee:
            self._perform_melee(p)
        if inp.grenade:
            self._throw_grenade(p)
        if inp.fire and (p.current_weapon.auto or inp.fire_pressed):
            fired = self._fire_weapon(p)

        p.record_echo_sample(dt, fired)

        # Checkpoints in story mode
        for cp in self.level_map.checkpoints:
            if math.hypot(p.x - cp[0], p.y - cp[1]) < 64.0:
                self.active_checkpoint = cp

    def _apply_aim_assist(self, player: Actor, raw_ang: float) -> float:
        best_ang = raw_ang
        best_err = 16.0
        for other in self.actors:
            if not other.alive or other.team == player.team:
                continue
            d = math.hypot(other.x - player.x, other.y - player.y)
            if d > 520.0:
                continue
            ang = math.degrees(math.atan2(other.y - player.y, other.x - player.x)) % 360.0
            err = abs((ang - raw_ang + 180.0) % 360.0 - 180.0)
            if err < best_err and self.level_map.has_line_of_sight(player.x, player.y, other.x, other.y):
                best_err = err
                best_ang = ang
        return best_ang

    def _update_bot(
        self,
        bot: Actor,
        dt: float,
        solid_rects: list[pygame.FRect],
        closed_doors: list[pygame.FRect],
    ) -> None:
        bot.update_timers(dt)
        ctrl: BotController | None = bot.ai_controller
        if ctrl is not None:
            ctrl.update(
                dt,
                self.frame_index,
                self.level_map,
                self.actors,
                self.pickups,
                self.proj_pool.active,
                self.sounds,
                closed_doors,
                self.actor_hash,
            )
            if ctrl.want_reload:
                bot.start_reload()
            if ctrl.want_dash:
                bot.start_dash(ctrl.move_x, ctrl.move_y)
            if ctrl.want_melee:
                self._perform_melee(bot)
            if ctrl.want_grenade:
                self._throw_grenade(bot)
            if ctrl.want_fire:
                self._fire_weapon(bot)
            bot.update_movement(dt, ctrl.move_x, ctrl.move_y)

        # Boss multi-phase special attacks
        if bot.is_boss and bot.alive:
            hp_frac = bot.hp / max(1.0, bot.max_hp)
            new_phase = 1 if hp_frac > 0.66 else (2 if hp_frac > 0.33 else 3)
            if new_phase > bot.boss_phase:
                bot.boss_phase = new_phase
                bot.speed_mult = 1.0 + (new_phase - 1) * 0.16
                bot.fire_rate_mult = 1.0 + (new_phase - 1) * 0.25
                self.camera.add_shake(14.0, float(self.app.settings.get("screen_shake", 1.0)))
                self.app.audio.play_sfx("alarm")
                # Radial bullet ring on phase transition
                for k in range(12):
                    ang = (k / 12.0) * math.tau
                    self._spawn_projectile(
                        bot, ang, 460.0, 22.0, 110.0, (255, 90, 60), 650.0, False, 0.0
                    )
            bot.boss_attack_timer += dt
            if bot.boss_attack_timer >= max(2.2, 4.5 - bot.boss_phase * 0.7):
                bot.boss_attack_timer = 0.0
                if bot.boss_phase >= 2:
                    # Spread volley
                    base = math.radians(bot.angle_deg)
                    for off in (-0.25, -0.12, 0.0, 0.12, 0.25):
                        self._spawn_projectile(
                            bot, base + off, 560.0, 20.0, 100.0, (255, 130, 50), 700.0, False, 0.0
                        )

        bot.x, bot.y, _ = self.level_map.resolve_circle(
            bot.x + bot.vx * dt, bot.y + bot.vy * dt, bot.radius, solid_rects
        )

    def _update_echo(self, echo: Actor, dt: float) -> None:
        echo.update_timers(dt)
        echo.echo_ttl -= dt
        if echo.echo_ttl <= 0.0 or echo.echo_playback_idx >= len(echo.echo_playback):
            echo.alive = False
            self._spawn_burst(echo.x, echo.y, (100, 220, 255), 10, 140.0)
            return

        # Advance 30Hz recorded frames
        step = max(1, int(round(dt * 30.0)))
        idx = min(len(echo.echo_playback) - 1, echo.echo_playback_idx)
        frame = echo.echo_playback[idx]
        echo.echo_playback_idx += step

        if echo.corrupted_echo and self.players:
            # Corrupted echo hunts the nearest player while phasing along its ghost path
            target = min(
                (p for p in self.players if p.alive),
                key=lambda p: math.hypot(p.x - echo.x, p.y - echo.y),
                default=None,
            )
            if target:
                dx, dy = target.x - echo.x, target.y - echo.y
                d = math.hypot(dx, dy) or 1.0
                echo.x += (dx / d) * 195.0 * dt
                echo.y += (dy / d) * 195.0 * dt
                echo.angle_deg = math.degrees(math.atan2(dy, dx)) % 360.0
                if frame.firing and echo.fire_cooldown <= 0.0:
                    self._fire_weapon(echo)
            return

        echo.x = frame.x
        echo.y = frame.y
        echo.angle_deg = frame.angle_deg
        if frame.firing and echo.fire_cooldown <= 0.0:
            echo.select_weapon_by_id(frame.weapon_id)
            self._fire_weapon(echo)

    def _fire_weapon(self, actor: Actor) -> bool:
        if actor.fire_cooldown > 0.0 or actor.reload_timer > 0.0 or not actor.alive:
            return False
        slot = actor.current_slot
        spec = slot.spec
        if slot.mag <= 0:
            if not actor.start_reload() and actor.is_player:
                self.app.audio.play_sfx("empty_click")
            return False

        slot.mag -= 1
        oc_rof = 1.38 if actor.overclock_active else 1.0
        actor.fire_cooldown = 1.0 / max(0.2, spec.fire_rate * actor.fire_rate_mult * oc_rof)
        actor.muzzle_flash_timer = 0.06
        actor.recoil_offset = min(8.0, spec.recoil)

        base_rad = math.radians(actor.angle_deg)
        muzzle_x = actor.x + math.cos(base_rad) * (actor.radius + 14.0)
        muzzle_y = actor.y + math.sin(base_rad) * (actor.radius + 14.0)
        oc_dmg = 1.35 if actor.overclock_active else 1.0

        for _ in range(spec.pellets):
            spread = math.radians(random.uniform(-spec.spread_deg, spec.spread_deg))
            ang = base_rad + spread
            self._spawn_projectile(
                actor,
                ang,
                spec.proj_speed,
                spec.damage * actor.damage_mult * oc_dmg,
                spec.knockback,
                spec.tracer_color,
                spec.proj_range,
                spec.explosive,
                spec.blast_radius,
            )

        # Shell casing particle
        shell_ang = base_rad + math.pi * 0.5 + random.uniform(-0.3, 0.3)
        p = self.part_pool.acquire()
        p.reset(
            actor.x,
            actor.y,
            math.cos(shell_ang) * random.uniform(70, 130),
            math.sin(shell_ang) * random.uniform(70, 130),
            0.35,
            3.5,
            (235, 200, 95),
            drag=6.0,
            kind="shell",
        )

        # Screen shake & gunshot sound event for AI hearing
        if actor.is_player:
            self.camera.add_shake(spec.shake, float(self.app.settings.get("screen_shake", 1.0)))
        self.sounds.append(SoundEvent(actor.x, actor.y, 620.0, actor.team, "gunshot", 0.55))
        self.app.audio.play_sfx(spec.sfx, (muzzle_x, muzzle_y), self._listener_pos())

        if slot.mag == 0:
            actor.start_reload()
        return True

    def _spawn_projectile(
        self,
        owner: Actor,
        angle_rad: float,
        speed: float,
        damage: float,
        knockback: float,
        color: tuple[int, int, int],
        max_range: float,
        explosive: bool,
        blast_radius: float,
    ) -> None:
        sx = owner.x + math.cos(angle_rad) * (owner.radius + 10.0)
        sy = owner.y + math.sin(angle_rad) * (owner.radius + 10.0)
        proj = self.proj_pool.acquire()
        proj.reset(
            sx, sy, angle_rad, speed, damage, knockback,
            owner.id, owner.team, color, max_range, explosive, blast_radius,
        )

    def _perform_melee(self, actor: Actor) -> None:
        if actor.melee_cooldown > 0.0 or not actor.alive:
            return
        spec = load_weapon_specs()["melee"]
        actor.melee_cooldown = 1.0 / spec.fire_rate
        actor.melee_swing_timer = 0.16
        self.app.audio.play_sfx("melee", (actor.x, actor.y), self._listener_pos())

        rad = math.radians(actor.angle_deg)
        fx, fy = math.cos(rad), math.sin(rad)
        for other in self.actor_hash.query_radius(actor.x, actor.y, spec.proj_range + 24.0):
            if not other.alive or other.id == actor.id or other.team == actor.team:
                continue
            dx, dy = other.x - actor.x, other.y - actor.y
            d = math.hypot(dx, dy)
            if d <= spec.proj_range + other.radius:
                dot = (dx * fx + dy * fy) / max(d, 1.0)
                if dot > 0.2:
                    self._damage_actor(
                        other,
                        spec.damage * actor.damage_mult,
                        actor,
                        fx * spec.knockback,
                        fy * spec.knockback,
                    )
                    if actor.is_player:
                        self.camera.add_shake(spec.shake, float(self.app.settings.get("screen_shake", 1.0)))

    def _throw_grenade(self, actor: Actor) -> None:
        if actor.grenades <= 0 or actor.grenade_cooldown > 0.0 or not actor.alive:
            return
        actor.grenades -= 1
        actor.grenade_cooldown = 0.85
        rad = math.radians(actor.angle_deg)
        self.grenades.append(
            Grenade(
                x=actor.x + math.cos(rad) * 20.0,
                y=actor.y + math.sin(rad) * 20.0,
                vx=math.cos(rad) * 430.0,
                vy=math.sin(rad) * 430.0,
                owner_id=actor.id,
                team=actor.team,
            )
        )
        self.app.audio.play_sfx("melee", (actor.x, actor.y), self._listener_pos(), volume=0.6)

    def _update_shiftable_props(self, dt: float) -> None:
        """Simulate physical pushing, sliding, wall collisions, and prop-prop bumps for shiftable items."""
        pushables = [pr for pr in self.props if pr.alive and pr.pushable]
        if not pushables:
            return

        # Actors pushing shiftable props when walking into them
        for pr in pushables:
            pr_rad = min(pr.w, pr.h) * 0.48
            for a in self.actor_hash.query_radius(pr.x, pr.y, pr_rad + 26.0):
                if not a.alive or a.is_echo:
                    continue
                dx = pr.x - a.x
                dy = pr.y - a.y
                d = math.hypot(dx, dy)
                min_d = pr_rad + a.radius + 3.0
                if 0.5 < d < min_d:
                    nx, ny = dx / d, dy / d
                    # Only push if actor is moving toward the prop
                    push_dot = a.vx * nx + a.vy * ny
                    if push_dot > 15.0:
                        imp = min(260.0, push_dot * 0.85) / max(0.4, pr.mass)
                        pr.vx += nx * imp * dt * 14.0
                        pr.vy += ny * imp * dt * 14.0
                        # Subtle spin when pushed off-center
                        pr.angle = (pr.angle + (nx * a.vy - ny * a.vx) * 0.002 * dt) % 360.0

        # Prop-to-prop separation so pushed items shove other shiftable items
        for i in range(len(pushables)):
            p1 = pushables[i]
            r1 = min(p1.w, p1.h) * 0.45
            for j in range(i + 1, len(pushables)):
                p2 = pushables[j]
                r2 = min(p2.w, p2.h) * 0.45
                dx = p2.x - p1.x
                dy = p2.y - p1.y
                d = math.hypot(dx, dy)
                if 0.5 < d < (r1 + r2):
                    nx, ny = dx / d, dy / d
                    overlap = (r1 + r2 - d) * 0.5
                    p1.x -= nx * overlap
                    p1.y -= ny * overlap
                    p2.x += nx * overlap
                    p2.y += ny * overlap
                    p2.vx += p1.vx * 0.35
                    p2.vy += p1.vy * 0.35

        # Fixed solid props (kitchen counters, doors, rocks) that pushables must not clip into
        fixed_rects = [
            pygame.FRect(pr.x - pr.w * 0.5, pr.y - pr.h * 0.5, pr.w, pr.h)
            for pr in self.props
            if pr.alive and pr.solid and not pr.pushable
        ]

        drag = math.exp(-7.5 * dt)
        for pr in pushables:
            if abs(pr.vx) < 1.5 and abs(pr.vy) < 1.5:
                pr.vx = 0.0
                pr.vy = 0.0
                continue
            rad = min(pr.w, pr.h) * 0.45
            nx, ny, hit = self.level_map.resolve_circle(
                pr.x + pr.vx * dt, pr.y + pr.vy * dt, rad, fixed_rects
            )
            pr.x, pr.y = nx, ny
            if hit:
                pr.vx *= -0.25
                pr.vy *= -0.25
            pr.vx *= drag
            pr.vy *= drag

    def _explode(self, x: float, y: float, radius: float, damage: float, owner: Actor | None, team: int) -> None:
        self.app.audio.play_sfx("explosion", (x, y), self._listener_pos())
        self.sounds.append(SoundEvent(x, y, 850.0, team, "explosion", 0.8))
        self.camera.add_shake(14.0, float(self.app.settings.get("screen_shake", 1.0)))
        if not self.app.settings.get("reduced_motion", False):
            self.hit_stop_timer = max(self.hit_stop_timer, 0.035)

        if len(self.decals) < 160:
            self.decals.append(Decal("scorch", x, y, random.uniform(0, 360), radius * 0.45))
        self._spawn_burst(x, y, (255, 160, 50), 22, 320.0, kind="explosion")
        self._spawn_burst(x, y, (80, 80, 85), 10, 140.0, kind="smoke")

        for a in self.actor_hash.query_radius(x, y, radius + 24.0):
            if not a.alive:
                continue
            dx, dy = a.x - x, a.y - y
            d = math.hypot(dx, dy)
            if d <= radius + a.radius:
                falloff = max(0.25, 1.0 - d / max(radius, 1.0))
                nx, ny = (dx / d, dy / d) if d > 1.0 else (1.0, 0.0)
                self._damage_actor(a, damage * falloff, owner, nx * 380.0 * falloff, ny * 380.0 * falloff)

        # Blast & damage nearby props (shoves shiftable furniture & chain-detonates barrels!)
        for pr in self.props:
            if not pr.alive:
                continue
            dx, dy = pr.x - x, pr.y - y
            d = math.hypot(dx, dy)
            if d <= radius + 36.0:
                if pr.pushable and d > 1.0:
                    falloff = max(0.2, 1.0 - d / (radius + 36.0))
                    imp = 420.0 * falloff / max(0.4, pr.mass)
                    pr.vx += (dx / d) * imp
                    pr.vy += (dy / d) * imp
                if pr.destructible:
                    self._damage_prop(pr, damage, owner, team)

    def _damage_prop(self, pr: Prop, amount: float, attacker: Actor | None, team: int) -> None:
        if not pr.alive or not pr.destructible:
            return
        pr.hp -= amount
        pr.hit_flash = 0.10
        self.app.audio.play_sfx(
            "impact_metal" if pr.kind in ("barrel", "barrel_metal") else "impact_wood",
            (pr.x, pr.y),
            self._listener_pos(),
            volume=0.55,
        )
        if pr.hp <= 0.0:
            pr.alive = False
            pr.solid = False
            if pr.kind == "barrel":
                self._explode(pr.x, pr.y, 155.0, 130.0, attacker, team)
            else:
                self._spawn_burst(pr.x, pr.y, (185, 135, 80), 12, 180.0)

    def _damage_actor(
        self,
        victim: Actor,
        amount: float,
        attacker: Actor | None,
        kx: float,
        ky: float,
    ) -> None:
        dealt = victim.apply_damage(amount, kx, ky)
        if dealt <= 0.0:
            return

        if self.app.settings.get("damage_numbers", True):
            self.damage_nums.append(
                FloatingNumber(
                    victim.x + random.uniform(-10, 10),
                    victim.y - 22.0,
                    -52.0,
                    str(int(round(dealt))),
                    (255, 225, 95) if (attacker and attacker.is_player) else (255, 95, 95),
                )
            )
        self._spawn_burst(victim.x, victim.y, (220, 55, 55), 5, 160.0, kind="blood")
        self.app.audio.play_sfx("impact_soft", (victim.x, victim.y), self._listener_pos(), volume=0.5)

        if not victim.alive:
            self._on_actor_killed(victim, attacker)

    def _on_actor_killed(self, victim: Actor, attacker: Actor | None) -> None:
        victim.deaths += 1
        victim.respawn_timer = 2.6
        if len(self.decals) < 160:
            self.decals.append(Decal("blood", victim.x, victim.y, 0.0, 16.0, (125, 22, 28)))

        if victim.elite_mod == "EXPLOSIVE":
            self._explode(victim.x, victim.y, 120.0, 65.0, victim, victim.team)

        # Spawn death echo for players!
        if victim.is_player and len(victim.echo_history) > 15:
            self._spawn_echo(victim, corrupted=(self.mode in ("endless", "coop_endless")))

        if attacker is not None and attacker.id != victim.id:
            attacker.kills += 1
            pts = 500 if victim.is_boss else (200 if victim.elite_mod else 100)
            attacker.score += pts
            if attacker.is_player:
                self.total_kills += 1
                self.total_score += pts
                attacker.add_overclock(20.0 if victim.is_boss else 12.0)
                if not self.app.settings.get("reduced_motion", False):
                    self.hit_stop_timer = max(self.hit_stop_timer, 0.025)
            if attacker.life_steal > 0.0:
                attacker.heal(attacker.life_steal)

        # Drop loot occasionally in Story/Endless
        if not victim.is_player and not victim.is_echo and random.random() < 0.28:
            kind = random.choice(("medkit", "ammo", "grenade", "overclock"))
            self.pickups.append(Pickup(kind, victim.x, victim.y))

    def _respawn_actor(self, actor: Actor) -> None:
        actor.x, actor.y = actor.spawn_pos
        actor.vx = actor.vy = 0.0
        actor.hp = actor.max_hp
        actor.alive = True
        actor.invuln_timer = 1.2
        actor.reload_timer = 0.0
        for s in actor.weapons:
            s.mag = s.spec.mag_size

    def _update_projectiles(
        self, dt: float, enemy_dt: float, any_oc: bool, solid_rects: list[pygame.FRect]
    ) -> None:
        actors_by_id = {a.id: a for a in self.actors}
        for proj in self.proj_pool.active:
            if not proj.alive:
                continue
            pdt = dt if proj.team == 0 else enemy_dt
            proj.prev_x, proj.prev_y = proj.x, proj.y
            step_x = proj.vx * pdt
            step_y = proj.vy * pdt
            proj.x += step_x
            proj.y += step_y
            proj.remaining_dist -= math.hypot(step_x, step_y)
            if proj.remaining_dist <= 0.0:
                proj.alive = False
                continue

            # Tracer ribbon
            if len(self.tracers) < 200:
                self.tracers.append(
                    Tracer(proj.prev_x, proj.prev_y, proj.x, proj.y, proj.color, 0.05, 0.05, 3 if proj.explosive else 2)
                )

            # Wall collision
            col, row = self.level_map.world_to_tile(proj.x, proj.y)
            if self.level_map.is_opaque_tile(col, row):
                proj.alive = False
                if proj.explosive:
                    self._explode(proj.x, proj.y, proj.blast_radius, proj.damage, actors_by_id.get(proj.owner_id), proj.team)
                else:
                    self._spawn_burst(proj.x, proj.y, proj.color, 4, 120.0)
                continue

            # Prop collision
            hit_prop = False
            for pr in self.props:
                if not pr.alive or not pr.solid:
                    continue
                if abs(proj.x - pr.x) < pr.w * 0.5 + proj.radius and abs(proj.y - pr.y) < pr.h * 0.5 + proj.radius:
                    proj.alive = False
                    hit_prop = True
                    if proj.explosive:
                        self._explode(proj.x, proj.y, proj.blast_radius, proj.damage, actors_by_id.get(proj.owner_id), proj.team)
                    else:
                        if pr.pushable:
                            pmag = math.hypot(proj.vx, proj.vy) or 1.0
                            imp = min(180.0, proj.knockback * 0.65) / max(0.4, pr.mass)
                            pr.vx += (proj.vx / pmag) * imp
                            pr.vy += (proj.vy / pmag) * imp
                        if pr.destructible:
                            self._damage_prop(pr, proj.damage, actors_by_id.get(proj.owner_id), proj.team)
                        else:
                            self._spawn_burst(proj.x, proj.y, proj.color, 4, 120.0)
                    break
            if hit_prop:
                continue

            # Actor collision via SpatialHash
            for target in self.actor_hash.query_radius(proj.x, proj.y, proj.radius + 26.0):
                if not target.alive or target.id == proj.owner_id or target.team == proj.team:
                    continue
                if math.hypot(target.x - proj.x, target.y - proj.y) <= target.radius + proj.radius:
                    proj.alive = False
                    owner = actors_by_id.get(proj.owner_id)
                    if proj.explosive:
                        self._explode(proj.x, proj.y, proj.blast_radius, proj.damage, owner, proj.team)
                    else:
                        pmag = math.hypot(proj.vx, proj.vy) or 1.0
                        self._damage_actor(
                            target,
                            proj.damage,
                            owner,
                            (proj.vx / pmag) * proj.knockback,
                            (proj.vy / pmag) * proj.knockback,
                        )
                    break

        self.proj_pool.release_where(lambda p: p.alive)

    def _update_grenades(self, dt: float, solid_rects: list[pygame.FRect]) -> None:
        actors_by_id = {a.id: a for a in self.actors}
        alive_g: list[Grenade] = []
        for g in self.grenades:
            g.fuse -= dt
            nx, ny, hit = self.level_map.resolve_circle(g.x + g.vx * dt, g.y + g.vy * dt, 7.0, solid_rects)
            if hit:
                g.vx *= -0.55
                g.vy *= -0.55
            else:
                g.x, g.y = nx, ny
            drag = math.exp(-2.8 * dt)
            g.vx *= drag
            g.vy *= drag
            if g.fuse <= 0.0:
                self._explode(g.x, g.y, g.blast_radius, g.damage, actors_by_id.get(g.owner_id), g.team)
            else:
                alive_g.append(g)
        self.grenades = alive_g

    def _update_pickups(self, dt: float) -> None:
        for pk in self.pickups:
            if not pk.alive:
                continue
            pk.bob_phase += dt * 4.0
            for a in self.actor_hash.query_radius(pk.x, pk.y, 34.0):
                if not a.alive or a.is_echo:
                    continue
                if math.hypot(a.x - pk.x, a.y - pk.y) < a.radius + 16.0:
                    used = False
                    if pk.kind == "medkit" and a.hp < a.max_hp:
                        a.heal(pk.value)
                        used = True
                    elif pk.kind == "ammo":
                        for s in a.weapons:
                            s.add_ammo(s.spec.mag_size * 2)
                        used = True
                    elif pk.kind == "grenade" and a.grenades < a.max_grenades:
                        a.grenades = min(a.max_grenades, a.grenades + 2)
                        used = True
                    elif pk.kind == "overclock" and a.is_player:
                        a.add_overclock(pk.value)
                        used = True
                    if used:
                        pk.alive = False
                        self.app.audio.play_sfx("pickup", (pk.x, pk.y), self._listener_pos())
                        break
        self.pickups = [p for p in self.pickups if p.alive]

    def _spawn_burst(
        self,
        x: float,
        y: float,
        color: tuple[int, int, int],
        count: int,
        speed: float,
        kind: str = "spark",
    ) -> None:
        for _ in range(count):
            ang = random.uniform(0.0, math.tau)
            spd = random.uniform(speed * 0.3, speed)
            p = self.part_pool.acquire()
            p.reset(
                x,
                y,
                math.cos(ang) * spd,
                math.sin(ang) * spd,
                random.uniform(0.18, 0.48),
                random.uniform(3.0, 7.0) if kind != "explosion" else random.uniform(8.0, 18.0),
                color,
                drag=4.5,
                kind=kind,
            )

    def _update_effects(self, dt: float) -> None:
        for p in self.part_pool.active:
            p.life -= dt
            if p.life <= 0.0:
                p.alive = False
                continue
            p.x += p.vx * dt
            p.y += p.vy * dt
            d = math.exp(-p.drag * dt)
            p.vx *= d
            p.vy *= d
        self.part_pool.release_where(lambda p: p.alive)

        self.tracers = [t for t in self.tracers if (setattr(t, "life", t.life - dt) or True) and t.life > 0.0]
        next_nums = []
        for fn in self.damage_nums:
            fn.life -= dt
            fn.y += fn.vy * dt
            if fn.life > 0.0:
                next_nums.append(fn)
        self.damage_nums = next_nums

    def _update_cameras(self, dt: float) -> None:
        bounds = (self.level_map.width, self.level_map.height)
        red = bool(self.app.settings.get("reduced_motion", False))
        alive_players = [p for p in self.players if p.alive]

        if self.split_screen and len(self.players) == 2:
            p1, p2 = self.players[0], self.players[1]
            self.camera.resize(max(1, self.app.width // 2), self.app.height)
            self.camera_p2.resize(max(1, self.app.width - self.app.width // 2), self.app.height)
            a1 = (math.cos(math.radians(p1.angle_deg)) * 75.0, math.sin(math.radians(p1.angle_deg)) * 75.0)
            a2 = (math.cos(math.radians(p2.angle_deg)) * 75.0, math.sin(math.radians(p2.angle_deg)) * 75.0)
            self.camera.update(dt, [(p1.x, p1.y)], a1, bounds, red)
            self.camera_p2.update(dt, [(p2.x, p2.y)], a2, bounds, red)
        else:
            self.camera.resize(self.app.width, self.app.height)
            targets = [(p.x, p.y) for p in alive_players]
            if not targets and self.actors:
                targets = [(self.actors[0].x, self.actors[0].y)]
            aim_off = (0.0, 0.0)
            if len(alive_players) == 1:
                p = alive_players[0]
                rad = math.radians(p.angle_deg)
                aim_off = (math.cos(rad) * 95.0, math.sin(rad) * 95.0)
            self.camera.update(dt, targets, aim_off, bounds, red)

    def _update_objectives(self, dt: float) -> None:
        hostiles = [a for a in self.actors if a.alive and a.team == 99 and not a.is_echo]

        if self.mode in ("story", "coop_story"):
            obj = self.level_map.objective
            if obj == "eliminate":
                if not hostiles:
                    self._finish_match(True, f"SECTOR CLEARED — {self.level_map.name}")
            elif obj == "escort":
                if self.vip and not self.vip.alive:
                    self._finish_match(False, "VIP ELIMINATED")
                elif self.vip and self.vip.reached_goal:
                    self._finish_match(True, "VIP SAFELY EXTRACTED")
            elif obj == "hold":
                if self.level_map.goal_zone:
                    gx, gy, gr = self.level_map.goal_zone
                    inside = any(p.alive and math.hypot(p.x - gx, p.y - gy) <= gr for p in self.players)
                    if inside:
                        self.hold_progress += dt
                    if self.hold_progress >= self.level_map.hold_duration:
                        self._finish_match(True, "PERIMETER HELD")
            elif obj in ("infiltrate", "escape"):
                if self.level_map.goal_zone:
                    gx, gy, gr = self.level_map.goal_zone
                    if any(p.alive and math.hypot(p.x - gx, p.y - gy) <= gr for p in self.players):
                        self._finish_match(True, "OBJECTIVE COMPLETE")

        elif self.mode in ("endless", "coop_endless"):
            if all(not p.alive for p in self.players):
                self.app.save_manager.record_endless_run(
                    self.total_score, self.endless_wave, self.total_kills, self.seed, self.difficulty
                )
                self._finish_match(False, f"FALLEN ON WAVE {self.endless_wave} | SEED {self.seed}")
                return

            if self.endless_to_spawn > 0:
                self.endless_spawn_timer -= dt
                if self.endless_spawn_timer <= 0.0 and len(hostiles) < 28:
                    self.endless_to_spawn -= 1
                    self.endless_spawn_timer = max(0.35, 1.35 - self.endless_wave * 0.06)
                    sx, sy = self._pick_far_spawn()
                    is_elite = self.endless_wave >= 2 and self.rng.random() < min(0.35, 0.1 + self.endless_wave * 0.04)
                    mod = self.rng.choice(ELITE_MODS) if is_elite else None
                    w = self.rng.choice(("pistol", "smg", "shotgun", "rifle"))
                    self._spawn_bot(
                        bot_id=f"endless_{self.endless_wave}_{self.frame_index}",
                        x=sx,
                        y=sy,
                        team=99,
                        personality=self.rng.choice(PERSONALITIES),
                        weapon_id=w,
                        sprite=self.rng.choice(BOT_SPRITES),
                        hp=65.0 + self.endless_wave * 10.0,
                        slot_idx=self.frame_index,
                        elite_mod=mod,
                    )
            elif not hostiles:
                # Wave cleared -> open 1-of-3 upgrade picker!
                self.total_score += self.endless_wave * 250
                self.app.audio.play_jingle("level_up")
                self.pending_upgrade = True
                choices = self.rng.sample(self.upgrade_pool, min(3, len(self.upgrade_pool)))
                from call_of_fire.scenes.overlays import UpgradePickerScene
                self.app.push_scene(UpgradePickerScene(self.app, self, choices))

        elif self.mode in ("versus", "mp_dm", "mp_tdm", "mp_koth"):
            if self.mode == "mp_koth" and self.level_map.goal_zone:
                gx, gy, gr = self.level_map.goal_zone
                for a in self.actors:
                    if a.alive and math.hypot(a.x - gx, a.y - gy) <= gr:
                        self.koth_scores[a.team] = self.koth_scores.get(a.team, 0.0) + dt
                        if self.koth_scores[a.team] >= self.score_limit:
                            won = any(p.team == a.team for p in self.players)
                            self._finish_match(won, f"TEAM {TEAM_STYLES.get(a.team, TEAM_STYLES[0])['name']} WINS KOTH")
                            return
            else:
                # Check kill limit
                if self.team_mode:
                    team_kills: dict[int, int] = {}
                    for a in self.actors:
                        team_kills[a.team] = team_kills.get(a.team, 0) + a.kills
                    for tm, k in team_kills.items():
                        if k >= self.score_limit:
                            won = any(p.team == tm for p in self.players)
                            self._finish_match(won, f"TEAM {TEAM_STYLES.get(tm, TEAM_STYLES[0])['name']} WINS ({k} KILLS)")
                            return
                else:
                    for a in self.actors:
                        if a.kills >= self.score_limit:
                            self._finish_match(a.is_player, f"{a.name} WINS ({a.kills} KILLS)")
                            return

            if self.elapsed >= self.time_limit:
                leader = max(self.actors, key=lambda a: a.kills) if self.actors else None
                won = bool(leader and (leader.is_player or (self.team_mode and leader.team == 0)))
                self._finish_match(won, f"TIME UP — WINNER: {leader.name if leader else 'DRAW'}")

    def _finish_match(self, victory: bool, summary: str) -> None:
        if self.match_over:
            return
        self.match_over = True
        self.victory = victory
        self.result_summary = summary
        self.app.audio.play_jingle("victory" if victory else "defeat")

        stars = 0
        if victory and self.mode in ("story", "coop_story"):
            stars = 1
            if self.elapsed <= self.level_map.par_time:
                stars += 1
            if all(p.deaths == 0 for p in self.players):
                stars += 1
            self.app.save_manager.record_story_clear(
                self.level_map.level_index, self.level_map.id, stars, self.elapsed
            )

        from call_of_fire.scenes.overlays import ResultsScene
        self.app.push_scene(ResultsScene(self.app, self, victory, summary, stars))

    def _objective_string(self) -> str:
        if self.mode in ("endless", "coop_endless"):
            rem = self.endless_to_spawn + sum(1 for a in self.actors if a.alive and a.team == 99 and not a.is_echo)
            return f"WAVE {self.endless_wave} — HOSTILES REMAINING: {rem}  (SEED: {self.seed})"
        if self.mode in ("versus", "mp_dm", "mp_tdm", "mp_koth"):
            rem_t = max(0, int(self.time_limit - self.elapsed))
            return f"FIRST TO {self.score_limit} | TIME {rem_t // 60}:{rem_t % 60:02d}"
        obj = self.level_map.objective
        if obj == "eliminate":
            rem = sum(1 for a in self.actors if a.alive and a.team == 99 and not a.is_echo)
            return f"ELIMINATE ALL HOSTILES ({rem} LEFT)"
        if obj == "escort":
            hp = int(self.vip.hp) if self.vip else 0
            return f"ESCORT VIP TO EXTRACTION (VIP HP: {hp})"
        if obj == "hold":
            return f"HOLD ZONE: {self.hold_progress:.1f}s / {self.level_map.hold_duration:.0f}s"
        if obj == "infiltrate":
            return "INFILTRATE TO TARGET TERMINAL"
        return "REACH THE EXTRACTION ZONE"

    def render(self, surface: pygame.Surface) -> None:
        surface.fill((12, 16, 22))
        if self.level_surface is None:
            self.level_surface = self.level_map.build_surface(self.app.assets)

        if self.split_screen and len(self.players) == 2:
            half = self.app.width // 2
            vp1 = pygame.Rect(0, 0, half, self.app.height)
            vp2 = pygame.Rect(half, 0, self.app.width - half, self.app.height)
            self._render_world_view(surface, self.camera, vp1)
            self._render_world_view(surface, self.camera_p2, vp2)
            pygame.draw.line(surface, UI_ACCENT, (half, 0), (half, self.app.height), 3)
            self.hud.render(
                surface, [self.players[0]], [a for a in self.actors if a.team != self.players[0].team],
                self.level_map, self.camera, self._objective_string(), f"P1 | {self.level_map.name}",
                self.arena_director, self.app.settings, self.app.input, boss=self.boss, viewport=vp1,
            )
            self.hud.render(
                surface, [self.players[1]], [a for a in self.actors if a.team != self.players[1].team],
                self.level_map, self.camera_p2, self._objective_string(), f"P2 | {self.level_map.name}",
                self.arena_director, self.app.settings, self.app.input, boss=self.boss, viewport=vp2,
            )
        else:
            vp = surface.get_rect()
            self._render_world_view(surface, self.camera, vp)
            score_txt = f"SCORE {self.total_score}  |  KILLS {self.total_kills}"
            if self.mode in ("versus", "mp_dm", "mp_tdm", "mp_koth"):
                p_k = self.players[0].kills if self.players else 0
                score_txt = f"KILLS {p_k} / {self.score_limit}"
            self.hud.render(
                surface,
                self.players,
                [a for a in self.actors if not a.is_player],
                self.level_map,
                self.camera,
                self._objective_string(),
                f"{self.mode.upper()} — {self.level_map.name}",
                self.arena_director,
                self.app.settings,
                self.app.input,
                boss=self.boss,
                score_text=score_txt,
                dialogue=self.active_dialogue,
                viewport=vp,
            )

        # Draw Kenney crosshair at mouse position when P1 uses mouse
        if self.players and not self.app.headless:
            mx, my = pygame.mouse.get_pos()
            xh = self.app.assets.get_crosshair(42, 34)
            surface.blit(xh, (mx - xh.get_width() // 2, my - xh.get_height() // 2))

    def _render_world_view(self, surface: pygame.Surface, cam: Camera, vp: pygame.Rect) -> None:
        prev_clip = surface.get_clip()
        surface.set_clip(vp)

        # 1. Blit visible portion of pre-rendered tilemap
        vis = cam.visible_world_rect(64.0)
        src = pygame.Rect(
            max(0, int(vis.left)),
            max(0, int(vis.top)),
            min(self.level_map.width - max(0, int(vis.left)), int(vis.width) + 2),
            min(self.level_map.height - max(0, int(vis.top)), int(vis.height) + 2),
        )
        if src.width > 0 and src.height > 0 and self.level_surface is not None:
            sub = self.level_surface.subsurface(src)
            if abs(cam.zoom - 1.0) > 0.01:
                dw = max(1, int(src.width * cam.zoom))
                dh = max(1, int(src.height * cam.zoom))
                sub = pygame.transform.scale(sub, (dw, dh))
            dx, dy = cam.world_to_screen(src.left, src.top)
            surface.blit(sub, (vp.left + int(dx), vp.top + int(dy)))

        # 2. Goal zone & checkpoints
        if self.level_map.goal_zone:
            gx, gy, gr = self.level_map.goal_zone
            sx, sy = cam.world_to_screen(gx, gy)
            pygame.draw.circle(surface, UI_SUCCESS, (vp.left + int(sx), vp.top + int(sy)), int(gr * cam.zoom), 3)

        # 3. Decals
        for d in self.decals:
            sx, sy = cam.world_to_screen(d.x, d.y)
            r = max(3, int(d.radius * cam.zoom))
            if d.kind == "scorch":
                sc = self.app.assets.get_tile("scorch", max(12, r * 2))
                surface.blit(sc, (vp.left + int(sx) - sc.get_width() // 2, vp.top + int(sy) - sc.get_height() // 2))
            else:
                pygame.draw.circle(surface, d.color, (vp.left + int(sx), vp.top + int(sy)), r)

        # 4. Gas leak hazard zones
        for gx, gy, gr, _ in self.arena_director.gas_zones:
            sx, sy = cam.world_to_screen(gx, gy)
            rr = int(gr * cam.zoom)
            gs = pygame.Surface((rr * 2, rr * 2), pygame.SRCALPHA)
            pygame.draw.circle(gs, (70, 225, 110, 75), (rr, rr), rr)
            pygame.draw.circle(gs, (120, 255, 140, 180), (rr, rr), rr, 3)
            surface.blit(gs, (vp.left + int(sx) - rr, vp.top + int(sy) - rr))

        # 5. Props (furniture, crates, barrels, counters, doors, switches, traps)
        for pr in self.props:
            if not pr.alive or pr.kind in ("bush", "bush_small"):
                continue
            sx, sy = cam.world_to_screen(pr.x, pr.y)
            px, py = vp.left + int(sx), vp.top + int(sy)
            if not vp.inflate(96, 96).collidepoint(px, py):
                continue
            sz = max(12, int(max(pr.w, pr.h) * cam.zoom))
            if pr.kind == "door":
                if not pr.is_open:
                    tk = "door_energy_h" if pr.orientation == "h" else "door_energy_v"
                    tile = self.app.assets.get_tile(tk, sz)
                    surface.blit(tile, (px - tile.get_width() // 2, py - tile.get_height() // 2))
            elif pr.kind == "switch":
                col = UI_SUCCESS if pr.pressed else UI_ACCENT
                pygame.draw.rect(surface, col, (px - sz // 2, py - sz // 2, sz, sz), border_radius=6)
                pygame.draw.rect(surface, (20, 24, 30), (px - sz // 2, py - sz // 2, sz, sz), 2, border_radius=6)
            elif pr.kind == "trap":
                pygame.draw.circle(surface, (220, 75, 50) if pr.cooldown <= 0 else (90, 90, 95), (px, py), sz // 3, 3)
            else:
                # Subtle floor shadow beneath furniture & shiftable cover
                sh_r = max(6, int(sz * 0.42))
                sh_surf = pygame.Surface((sh_r * 2, sh_r * 2), pygame.SRCALPHA)
                pygame.draw.circle(sh_surf, (0, 0, 0, 52), (sh_r, sh_r), sh_r)
                surface.blit(sh_surf, (px - sh_r + 3, py - sh_r + 4))
                tile = self.app.assets.get_tile(pr.tile_key, sz)
                if abs(pr.angle) > 1.0:
                    tile = self.app.assets.get_rotated(tile, pr.angle)
                surface.blit(tile, (px - tile.get_width() // 2, py - tile.get_height() // 2))
                if pr.hit_flash > 0.0:
                    pygame.draw.circle(surface, (255, 255, 255), (px, py), max(6, sz // 3), 2)

        # 6. Pickups
        for pk in self.pickups:
            sx, sy = cam.world_to_screen(pk.x, pk.y + math.sin(pk.bob_phase) * 3.0)
            px, py = vp.left + int(sx), vp.top + int(sy)
            col = {
                "medkit": UI_SUCCESS,
                "ammo": UI_ACCENT_BRIGHT,
                "grenade": (255, 110, 60),
                "overclock": UI_CYAN,
            }.get(pk.kind, UI_TEXT)
            r = max(6, int(12 * cam.zoom))
            pygame.draw.circle(surface, (18, 22, 30), (px, py), r + 2)
            pygame.draw.circle(surface, col, (px, py), r)
            pygame.draw.circle(surface, (255, 255, 255), (px, py), r, 2)

        # 7. VIP
        if self.vip and self.vip.alive:
            sx, sy = cam.world_to_screen(self.vip.x, self.vip.y)
            spr = self.app.assets.get_character("man_old", "stand", cam.zoom)
            surface.blit(spr, (vp.left + int(sx) - spr.get_width() // 2, vp.top + int(sy) - spr.get_height() // 2))
            pygame.draw.circle(surface, UI_SUCCESS, (vp.left + int(sx), vp.top + int(sy)), int(24 * cam.zoom), 2)

        # 8. Actors (Players, Bots, Bosses, Echoes)
        cb = bool(self.app.settings.get("colorblind_markers", True))
        flashes = bool(self.app.settings.get("hit_flashes", True))
        for a in self.actors:
            if not a.alive:
                continue
            sx, sy = cam.world_to_screen(a.x, a.y)
            px, py = vp.left + int(sx), vp.top + int(sy)
            if not vp.inflate(80, 80).collidepoint(px, py):
                continue

            scale = cam.zoom * (1.35 if a.is_boss else 1.0)
            pose = "reload" if a.reload_timer > 0 else a.current_weapon.pose
            base_spr = self.app.assets.get_character(a.char_sprite, pose, scale)
            alpha = 135 if a.is_echo else (180 if a.invuln_timer > 0 else 255)
            rot = self.app.assets.get_rotated(base_spr, a.angle_deg, alpha)
            surface.blit(rot, (px - rot.get_width() // 2, py - rot.get_height() // 2))

            # Echo / Overclock / Hit-flash aura
            if a.is_echo:
                ecol = (255, 65, 120) if a.corrupted_echo else UI_CYAN
                pygame.draw.circle(surface, ecol, (px, py), int(22 * scale), 2)
            elif a.overclock_active:
                pygame.draw.circle(surface, UI_CYAN, (px, py), int(26 * scale), 2)
            if flashes and a.hit_flash_timer > 0.0:
                pygame.draw.circle(surface, (255, 255, 255), (px, py), int(18 * scale), 3)

            # Muzzle flash sprite
            if a.muzzle_flash_timer > 0.0:
                rad = math.radians(a.angle_deg)
                mx = px + math.cos(rad) * (a.radius + 16.0) * cam.zoom
                my = py + math.sin(rad) * (a.radius + 16.0) * cam.zoom
                mf = self.app.assets.get_rotated(self.app.assets.get_muzzle(self.frame_index, int(36 * cam.zoom)), a.angle_deg)
                surface.blit(mf, (int(mx) - mf.get_width() // 2, int(my) - mf.get_height() // 2))

            # Melee slash arc
            if a.melee_swing_timer > 0.0:
                rad = math.radians(a.angle_deg)
                p1 = (px + math.cos(rad - 0.7) * 48 * cam.zoom, py + math.sin(rad - 0.7) * 48 * cam.zoom)
                p2 = (px + math.cos(rad) * 58 * cam.zoom, py + math.sin(rad) * 58 * cam.zoom)
                p3 = (px + math.cos(rad + 0.7) * 48 * cam.zoom, py + math.sin(rad + 0.7) * 48 * cam.zoom)
                pygame.draw.lines(surface, (220, 245, 255), False, [p1, p2, p3], 4)

            # Team marker + enemy HP bar
            draw_team_marker(surface, px, py - int(28 * scale), a.team, size=5, colorblind=cb)
            if not a.is_player and a.hp < a.max_hp:
                bw = int(38 * scale)
                bx, by = px - bw // 2, py - int(38 * scale)
                pygame.draw.rect(surface, (18, 22, 28), (bx, by, bw, 5))
                pygame.draw.rect(surface, UI_DANGER, (bx, by, int(bw * max(0.0, a.hp / a.max_hp)), 5))

        # 8b. Outdoor bush canopies (drawn over actors for foliage cover)
        for pr in self.props:
            if not pr.alive or pr.kind not in ("bush", "bush_small"):
                continue
            sx, sy = cam.world_to_screen(pr.x, pr.y)
            px, py = vp.left + int(sx), vp.top + int(sy)
            if not vp.inflate(96, 96).collidepoint(px, py):
                continue
            sz = max(14, int(max(pr.w, pr.h) * cam.zoom))
            tile = self.app.assets.get_tile(pr.tile_key, sz)
            surface.blit(tile, (px - tile.get_width() // 2, py - tile.get_height() // 2))

        # 9. Tracers, Projectiles, Grenades, Particles
        for tr in self.tracers:
            x1, y1 = cam.world_to_screen(tr.x1, tr.y1)
            x2, y2 = cam.world_to_screen(tr.x2, tr.y2)
            pygame.draw.line(surface, tr.color, (vp.left + x1, vp.top + y1), (vp.left + x2, vp.top + y2), tr.width)

        for proj in self.proj_pool.active:
            sx, sy = cam.world_to_screen(proj.x, proj.y)
            pygame.draw.circle(surface, proj.color, (vp.left + int(sx), vp.top + int(sy)), max(2, int(proj.radius * cam.zoom)))

        for g in self.grenades:
            sx, sy = cam.world_to_screen(g.x, g.y)
            pygame.draw.circle(surface, (255, 95, 50), (vp.left + int(sx), vp.top + int(sy)), max(4, int(6 * cam.zoom)))
            pygame.draw.circle(surface, (255, 240, 140), (vp.left + int(sx), vp.top + int(sy)), max(4, int(6 * cam.zoom)), 1)

        for pt in self.part_pool.active:
            sx, sy = cam.world_to_screen(pt.x, pt.y)
            r = max(1, int(pt.size * (pt.life / pt.max_life) * cam.zoom))
            pygame.draw.circle(surface, pt.color, (vp.left + int(sx), vp.top + int(sy)), r)

        # 10. Floating damage numbers
        if self.app.settings.get("damage_numbers", True):
            f_dmg = self.app.assets.get_font(15)
            for fn in self.damage_nums:
                sx, sy = cam.world_to_screen(fn.x, fn.y)
                s = f_dmg.render(fn.text, True, fn.color)
                surface.blit(s, (vp.left + int(sx) - s.get_width() // 2, vp.top + int(sy)))

        # 11. Blackout darkness overlay (with player flashlight glow)
        if self.arena_director.blackout_alpha > 1.0:
            dark = pygame.Surface((vp.width, vp.height), pygame.SRCALPHA)
            dark.fill((5, 8, 16, int(self.arena_director.blackout_alpha)))
            for p in self.players:
                if p.alive:
                    sx, sy = cam.world_to_screen(p.x, p.y)
                    pygame.draw.circle(dark, (0, 0, 0, 0), (int(sx), int(sy)), int(195 * cam.zoom))
            surface.blit(dark, vp.topleft)

        # 12. F3 AI Debug Overlay
        if self.debug_overlay:
            dfont = self.app.assets.get_font(12)
            for a in self.actors:
                if a.ai_controller is not None:
                    a.ai_controller.draw_debug(surface, cam, dfont)

        surface.set_clip(prev_clip)
