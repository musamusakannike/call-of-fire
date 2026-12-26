"""Readable tactical HUD: health, ammo, dash, grenades, Overclock, objective, minimap, threat arrows."""

from __future__ import annotations

import math
from typing import Any
import pygame

from call_of_fire.core.config import (
    TEAM_STYLES,
    UI_ACCENT,
    UI_ACCENT_BRIGHT,
    UI_BORDER,
    UI_CYAN,
    UI_DANGER,
    UI_PANEL,
    UI_SUCCESS,
    UI_TEXT,
    UI_TEXT_DIM,
)
from call_of_fire.core.resources import AssetManager


def draw_team_marker(
    surface: pygame.Surface,
    x: float,
    y: float,
    team: int,
    size: int = 7,
    colorblind: bool = True,
) -> None:
    """Draw color-blind-safe team marker using both distinct shape and palette."""
    style = TEAM_STYLES.get(team, TEAM_STYLES[99])
    col = style["color"]
    shape = style["shape"] if colorblind else "circle"
    ix, iy = int(x), int(y)

    if shape == "diamond":
        pts = [(ix, iy - size), (ix + size, iy), (ix, iy + size), (ix - size, iy)]
        pygame.draw.polygon(surface, col, pts)
        pygame.draw.polygon(surface, (10, 14, 20), pts, 2)
    elif shape == "triangle":
        pts = [(ix, iy - size), (ix + size, iy + size), (ix - size, iy + size)]
        pygame.draw.polygon(surface, col, pts)
        pygame.draw.polygon(surface, (10, 14, 20), pts, 2)
    elif shape == "square":
        r = pygame.Rect(ix - size + 1, iy - size + 1, (size - 1) * 2, (size - 1) * 2)
        pygame.draw.rect(surface, col, r)
        pygame.draw.rect(surface, (10, 14, 20), r, 2)
    else:
        pygame.draw.circle(surface, col, (ix, iy), size)
        pygame.draw.circle(surface, (10, 14, 20), (ix, iy), size, 2)


class HUDRenderer:
    """Scales cleanly from 1280x720 to 4K and ultrawide viewports."""

    def __init__(self, assets: AssetManager) -> None:
        self.assets = assets

    def render(
        self,
        surface: pygame.Surface,
        players: list[Any],
        enemies: list[Any],
        level_map: Any,
        camera: Any,
        objective_text: str,
        mode_banner: str,
        arena_director: Any,
        settings: dict[str, Any],
        input_mgr: Any,
        boss: Any | None = None,
        score_text: str = "",
        dialogue: dict[str, str] | None = None,
        viewport: pygame.Rect | None = None,
    ) -> None:
        vp = viewport or surface.get_rect()
        scale = max(0.85, min(1.5, vp.height / 720.0)) * float(settings.get("text_scale", 1.0))
        font_sm = self.assets.get_font(int(13 * scale))
        font_md = self.assets.get_font(int(16 * scale))
        font_lg = self.assets.get_font(int(20 * scale), "title")

        primary = players[0] if players else None

        # 1. Low-health red vignette warning
        if primary and primary.alive and primary.hp < primary.max_hp * 0.30:
            pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() * 0.01)
            alpha = int((1.0 - primary.hp / (primary.max_hp * 0.30)) * (85 + 55 * pulse))
            if settings.get("reduced_motion", False):
                alpha = min(alpha, 70)
            vig = pygame.Surface((vp.width, vp.height), pygame.SRCALPHA)
            border = max(18, int(34 * scale))
            pygame.draw.rect(vig, (220, 30, 40, alpha), vig.get_rect(), border)
            surface.blit(vig, vp.topleft)

        # 2. Top-left Objective & Mode Panel
        pad = int(14 * scale)
        t_mode = font_sm.render(mode_banner, True, UI_ACCENT)
        t_obj = font_md.render(objective_text, True, UI_TEXT)
        obj_w = min(max(int(360 * scale), max(t_mode.get_width(), t_obj.get_width()) + 28), vp.width // 2 - 20)
        obj_h = int(60 * scale)
        obj_rect = pygame.Rect(vp.left + pad, vp.top + pad, obj_w, obj_h)
        self._draw_panel(surface, obj_rect)
        surface.blit(t_mode, (obj_rect.left + 12, obj_rect.top + 8))
        surface.blit(t_obj, (obj_rect.left + 12, obj_rect.top + int(28 * scale)))

        if score_text:
            sc_surf = font_md.render(score_text, True, UI_CYAN)
            sc_rect = pygame.Rect(
                vp.centerx - sc_surf.get_width() // 2 - 14,
                vp.top + pad,
                sc_surf.get_width() + 28,
                int(34 * scale),
            )
            self._draw_panel(surface, sc_rect)
            surface.blit(sc_surf, (sc_rect.left + 14, sc_rect.top + 6))

        # 3. Living Arena warning banner (top-center below score)
        if arena_director and arena_director.current is not None:
            ev = arena_director.current
            if ev.warning_timer > 0:
                msg = f"WARNING: {ev.label} IN {ev.warning_timer:0.1f}s"
                col = UI_ACCENT_BRIGHT if ev.kind == "supply_drop" else UI_DANGER
            else:
                msg = f"ACTIVE: {ev.label} ({ev.active_timer:0.1f}s)"
                col = UI_CYAN if ev.kind == "supply_drop" else UI_DANGER
            w_surf = font_md.render(msg, True, col)
            bw = w_surf.get_width() + 30
            br = pygame.Rect(vp.centerx - bw // 2, vp.top + pad + int(42 * scale), bw, int(32 * scale))
            self._draw_panel(surface, br, border_color=col)
            surface.blit(w_surf, (br.left + 15, br.top + 6))

        # 4. Boss HP Bar (top-center)
        if boss and boss.alive:
            bw = min(int(480 * scale), vp.width - 260)
            bh = int(26 * scale)
            bx = vp.centerx - bw // 2
            by = vp.top + pad + int(80 * scale)
            pygame.draw.rect(surface, (18, 22, 30), (bx, by, bw, bh), border_radius=6)
            frac = max(0.0, boss.hp / max(1.0, boss.max_hp))
            pygame.draw.rect(surface, UI_DANGER, (bx + 2, by + 2, int((bw - 4) * frac), bh - 4), border_radius=4)
            pygame.draw.rect(surface, UI_ACCENT, (bx, by, bw, bh), 2, border_radius=6)
            lbl = font_sm.render(f"{boss.name}  PHASE {boss.boss_phase}/3", True, UI_TEXT)
            surface.blit(lbl, (bx + (bw - lbl.get_width()) // 2, by + 4))

        # 5. Minimap (top-right)
        mm_size = int(144 * scale)
        mm_rect = pygame.Rect(vp.right - mm_size - pad, vp.top + pad, mm_size, mm_size)
        self._draw_minimap(surface, mm_rect, level_map, players, enemies, settings)

        # 6. Bottom-left Player Status Cards (supports 1..4 local players cleanly)
        card_w = int(285 * scale) if len(players) <= 2 else int(225 * scale)
        card_h = int(112 * scale)
        for idx, p in enumerate(players):
            cx = vp.left + pad + idx * (card_w + int(10 * scale))
            cy = vp.bottom - card_h - pad
            if cx + card_w > vp.right - int(220 * scale) and len(players) == 1:
                cx = vp.left + pad
            rect = pygame.Rect(cx, cy, card_w, card_h)
            self._draw_player_card(surface, rect, p, font_sm, font_md, input_mgr, settings)

        # 7. Bottom-right Weapon & Tactical Prompts (for primary player)
        if primary:
            w_w = int(245 * scale)
            w_h = int(112 * scale)
            w_rect = pygame.Rect(vp.right - w_w - pad, vp.bottom - w_h - pad, w_w, w_h)
            self._draw_weapon_panel(surface, w_rect, primary, font_sm, font_md, font_lg, input_mgr)

        # 8. Off-screen threat arrows
        if primary and primary.alive:
            self._draw_threat_arrows(surface, vp, primary, enemies, camera)

        # 9. Story dialogue banner (skippable)
        if dialogue:
            dw = min(int(760 * scale), vp.width - 80)
            dh = int(92 * scale)
            dr = pygame.Rect(vp.centerx - dw // 2, vp.bottom - card_h - dh - pad * 2, dw, dh)
            self._draw_panel(surface, dr, border_color=UI_CYAN)
            spk = font_md.render(dialogue.get("speaker", "COMMAND"), True, UI_ACCENT_BRIGHT)
            txt = font_sm.render(dialogue.get("text", ""), True, UI_TEXT)
            skip_key = input_mgr.prompt_for(0, "interact") if input_mgr else "F"
            hint = font_sm.render(f"[{skip_key} / ENTER] Skip", True, UI_TEXT_DIM)
            surface.blit(spk, (dr.left + 16, dr.top + 10))
            surface.blit(txt, (dr.left + 16, dr.top + int(36 * scale)))
            surface.blit(hint, (dr.right - hint.get_width() - 14, dr.bottom - hint.get_height() - 8))

    def _draw_panel(
        self, surface: pygame.Surface, rect: pygame.Rect, border_color: tuple[int, int, int] = UI_BORDER
    ) -> None:
        panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        pygame.draw.rect(panel, (*UI_PANEL, 218), panel.get_rect(), border_radius=8)
        pygame.draw.rect(panel, (*border_color, 240), panel.get_rect(), 2, border_radius=8)
        surface.blit(panel, rect.topleft)

    def _draw_player_card(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        player: Any,
        font_sm: pygame.font.Font,
        font_md: pygame.font.Font,
        input_mgr: Any,
        settings: dict[str, Any],
    ) -> None:
        border = UI_CYAN if player.overclock_active else UI_BORDER
        self._draw_panel(surface, rect, border_color=border)
        draw_team_marker(
            surface,
            rect.left + 16,
            rect.top + 16,
            player.team,
            size=6,
            colorblind=bool(settings.get("colorblind_markers", True)),
        )
        name_surf = font_sm.render(
            f"P{player.player_index + 1} {player.name}" if player.player_index >= 0 else player.name,
            True,
            UI_TEXT,
        )
        surface.blit(name_surf, (rect.left + 28, rect.top + 8))

        # HP bar
        bx, by, bw, bh = rect.left + 12, rect.top + 30, rect.width - 24, 16
        pygame.draw.rect(surface, (15, 20, 28), (bx, by, bw, bh), border_radius=4)
        hp_frac = max(0.0, player.hp / max(1.0, player.max_hp))
        hp_col = UI_SUCCESS if hp_frac > 0.5 else (UI_ACCENT if hp_frac > 0.25 else UI_DANGER)
        pygame.draw.rect(surface, hp_col, (bx + 2, by + 2, int((bw - 4) * hp_frac), bh - 4), border_radius=3)
        hp_txt = font_sm.render(f"HP {int(player.hp)}/{int(player.max_hp)}", True, UI_TEXT)
        surface.blit(hp_txt, (bx + 6, by))

        # Overclock bar
        oy = by + 22
        pygame.draw.rect(surface, (15, 20, 28), (bx, oy, bw, 14), border_radius=4)
        oc_frac = max(0.0, min(1.0, player.overclock_meter / 100.0))
        oc_col = (255, 80, 180) if player.overclock_hold_time > 3.5 else UI_CYAN
        pygame.draw.rect(surface, oc_col, (bx + 2, oy + 2, int((bw - 4) * oc_frac), 10), border_radius=3)
        oc_key = input_mgr.prompt_for(max(0, player.player_index), "overclock") if input_mgr else "Q"
        oc_lbl = "OVERCLOCK DRAIN!" if player.overclock_hold_time > 3.5 else f"OVERCLOCK [{oc_key}] {int(player.overclock_meter)}%"
        surface.blit(font_sm.render(oc_lbl, True, UI_TEXT), (bx + 4, oy - 1))

        # Dash & Grenade row
        dy = oy + 22
        dash_ready = player.dash_cooldown <= 0.0
        dash_key = input_mgr.prompt_for(max(0, player.player_index), "dash") if input_mgr else "SPACE"
        gren_key = input_mgr.prompt_for(max(0, player.player_index), "grenade") if input_mgr else "G"
        d_txt = font_sm.render(
            f"DASH [{dash_key}]: {'READY' if dash_ready else f'{player.dash_cooldown:.1f}s'}",
            True,
            UI_SUCCESS if dash_ready else UI_TEXT_DIM,
        )
        g_txt = font_sm.render(f"GREN [{gren_key}]: {player.grenades}", True, UI_ACCENT_BRIGHT)
        surface.blit(d_txt, (bx, dy))
        surface.blit(g_txt, (bx, dy + 17))

    def _draw_weapon_panel(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        player: Any,
        font_sm: pygame.font.Font,
        font_md: pygame.font.Font,
        font_lg: pygame.font.Font,
        input_mgr: Any,
    ) -> None:
        self._draw_panel(surface, rect)
        slot = player.current_slot
        wname = font_md.render(slot.spec.name, True, UI_ACCENT_BRIGHT)
        surface.blit(wname, (rect.left + 12, rect.top + 10))

        if player.reload_timer > 0.0:
            ammo_str = f"RELOADING {player.reload_timer:.1f}s"
            col = UI_ACCENT
        else:
            res_str = "INF" if slot.spec.infinite_reserve else str(slot.reserve)
            ammo_str = f"{slot.mag} / {res_str}"
            col = UI_DANGER if slot.mag == 0 else UI_TEXT
        surface.blit(font_lg.render(ammo_str, True, col), (rect.left + 12, rect.top + 34))

        p_idx = max(0, player.player_index)
        r_key = input_mgr.prompt_for(p_idx, "reload") if input_mgr else "R"
        n_key = input_mgr.prompt_for(p_idx, "next_weapon") if input_mgr else "E"
        m_key = input_mgr.prompt_for(p_idx, "melee") if input_mgr else "V"
        hints = font_sm.render(f"[{r_key}] Reload  [{n_key}] Next  [{m_key}] Melee", True, UI_TEXT_DIM)
        surface.blit(hints, (rect.left + 12, rect.bottom - 24))

    def _draw_minimap(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        level_map: Any,
        players: list[Any],
        enemies: list[Any],
        settings: dict[str, Any],
    ) -> None:
        self._draw_panel(surface, rect)
        inner = rect.inflate(-10, -10)
        sx = inner.width / max(1.0, level_map.width)
        sy = inner.height / max(1.0, level_map.height)

        # Draw walls
        ts = level_map.tile_size
        tw = max(2, int(math.ceil(ts * sx)))
        th = max(2, int(math.ceil(ts * sy)))
        for r in range(level_map.rows):
            for c in range(level_map.cols):
                if level_map.solid_mask[r][c]:
                    pygame.draw.rect(
                        surface,
                        (70, 88, 112),
                        (inner.left + int(c * ts * sx), inner.top + int(r * ts * sy), tw, th),
                    )

        # Goal zone
        if level_map.goal_zone:
            gx, gy, _ = level_map.goal_zone
            pygame.draw.circle(
                surface, UI_SUCCESS, (inner.left + int(gx * sx), inner.top + int(gy * sy)), 5, 2
            )

        # Enemies
        for e in enemies:
            if not e.alive:
                continue
            ex = inner.left + int(e.x * sx)
            ey = inner.top + int(e.y * sy)
            col = UI_ACCENT_BRIGHT if e.is_boss else UI_DANGER
            pygame.draw.circle(surface, col, (ex, ey), 4 if e.is_boss else 3)

        # Players
        for p in players:
            if not p.alive:
                continue
            px = inner.left + int(p.x * sx)
            py = inner.top + int(p.y * sy)
            col = TEAM_STYLES.get(p.team, TEAM_STYLES[0])["color"]
            pygame.draw.circle(surface, col, (px, py), 4)

    def _draw_threat_arrows(
        self,
        surface: pygame.Surface,
        vp: pygame.Rect,
        player: Any,
        enemies: list[Any],
        camera: Any,
    ) -> None:
        margin = 34
        for e in enemies:
            if not e.alive or e.team == player.team:
                continue
            sx, sy = camera.world_to_screen(e.x, e.y)
            sx += vp.left
            sy += vp.top
            if vp.inflate(-20, -20).collidepoint(sx, sy):
                continue
            dx = sx - vp.centerx
            dy = sy - vp.centery
            dist = math.hypot(dx, dy)
            if dist < 1.0:
                continue
            ang = math.atan2(dy, dx)
            # Clamp to viewport edge
            hw = vp.width * 0.5 - margin
            hh = vp.height * 0.5 - margin
            scale = min(hw / max(abs(math.cos(ang)), 1e-4), hh / max(abs(math.sin(ang)), 1e-4))
            ax = vp.centerx + math.cos(ang) * scale
            ay = vp.centery + math.sin(ang) * scale

            tip = (ax + math.cos(ang) * 10, ay + math.sin(ang) * 10)
            left = (ax + math.cos(ang + 2.4) * 9, ay + math.sin(ang + 2.4) * 9)
            right = (ax + math.cos(ang - 2.4) * 9, ay + math.sin(ang - 2.4) * 9)
            col = UI_ACCENT_BRIGHT if e.is_boss else UI_DANGER
            pygame.draw.polygon(surface, col, [tip, left, right])
