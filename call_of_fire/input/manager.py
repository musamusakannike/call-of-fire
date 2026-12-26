"""Input manager with physical scancodes, mouse, gamepad hot-plug, rebinding & profiles."""

from __future__ import annotations

import copy
import math
from typing import Any
import pygame

ACTIONS = (
    "move_up",
    "move_down",
    "move_left",
    "move_right",
    "aim_up",
    "aim_down",
    "aim_left",
    "aim_right",
    "fire",
    "reload",
    "dash",
    "grenade",
    "melee",
    "overclock",
    "next_weapon",
    "prev_weapon",
    "interact",
    "pause",
)

ACTION_LABELS = {
    "move_up": "Move Up",
    "move_down": "Move Down",
    "move_left": "Move Left",
    "move_right": "Move Right",
    "aim_up": "Aim Up (KB/Pad)",
    "aim_down": "Aim Down (KB/Pad)",
    "aim_left": "Aim Left (KB/Pad)",
    "aim_right": "Aim Right (KB/Pad)",
    "fire": "Fire",
    "reload": "Reload",
    "dash": "Dash",
    "grenade": "Throw Grenade",
    "melee": "Melee Strike",
    "overclock": "Overclock",
    "next_weapon": "Next Weapon",
    "prev_weapon": "Prev Weapon",
    "interact": "Interact",
    "pause": "Pause",
}


def _sc(code: int) -> dict[str, Any]:
    return {"type": "scancode", "code": int(code)}


def _mb(button: int) -> dict[str, Any]:
    return {"type": "mouse", "button": int(button)}


def _gb(button: int) -> dict[str, Any]:
    return {"type": "joy_button", "button": int(button)}


def _ga(axis: int, direction: int) -> dict[str, Any]:
    return {"type": "joy_axis", "axis": int(axis), "dir": 1 if direction >= 0 else -1}


def default_player_bindings(player_idx: int) -> dict[str, dict[str, Any]]:
    """Return physical-scancode / mouse / gamepad defaults for players 0..3."""
    if player_idx == 0:
        return {
            "move_up": _sc(pygame.KSCAN_W),
            "move_down": _sc(pygame.KSCAN_S),
            "move_left": _sc(pygame.KSCAN_A),
            "move_right": _sc(pygame.KSCAN_D),
            "aim_up": _sc(pygame.KSCAN_UP),
            "aim_down": _sc(pygame.KSCAN_DOWN),
            "aim_left": _sc(pygame.KSCAN_LEFT),
            "aim_right": _sc(pygame.KSCAN_RIGHT),
            "fire": _mb(1),
            "reload": _sc(pygame.KSCAN_R),
            "dash": _sc(pygame.KSCAN_SPACE),
            "grenade": _sc(pygame.KSCAN_G),
            "melee": _sc(pygame.KSCAN_V),
            "overclock": _sc(pygame.KSCAN_Q),
            "next_weapon": _sc(pygame.KSCAN_E),
            "prev_weapon": _sc(pygame.KSCAN_TAB),
            "interact": _sc(pygame.KSCAN_F),
            "pause": _sc(pygame.KSCAN_ESCAPE),
        }
    elif player_idx == 1:
        # Keyboard-only P2 defaults (IJKL move, arrow aim) + works with gamepad if attached
        return {
            "move_up": _sc(pygame.KSCAN_I),
            "move_down": _sc(pygame.KSCAN_K),
            "move_left": _sc(pygame.KSCAN_J),
            "move_right": _sc(pygame.KSCAN_L),
            "aim_up": _sc(pygame.KSCAN_UP),
            "aim_down": _sc(pygame.KSCAN_DOWN),
            "aim_left": _sc(pygame.KSCAN_LEFT),
            "aim_right": _sc(pygame.KSCAN_RIGHT),
            "fire": _sc(pygame.KSCAN_RCTRL),
            "reload": _sc(pygame.KSCAN_O),
            "dash": _sc(pygame.KSCAN_RSHIFT),
            "grenade": _sc(pygame.KSCAN_U),
            "melee": _sc(pygame.KSCAN_M),
            "overclock": _sc(pygame.KSCAN_P),
            "next_weapon": _sc(pygame.KSCAN_RIGHTBRACKET),
            "prev_weapon": _sc(pygame.KSCAN_LEFTBRACKET),
            "interact": _sc(pygame.KSCAN_RETURN),
            "pause": _sc(pygame.KSCAN_BACKSPACE),
        }
    else:
        # Gamepad-first defaults for P3 and P4
        return {
            "move_up": _ga(1, -1),
            "move_down": _ga(1, 1),
            "move_left": _ga(0, -1),
            "move_right": _ga(0, 1),
            "aim_up": _ga(3, -1),
            "aim_down": _ga(3, 1),
            "aim_left": _ga(2, -1),
            "aim_right": _ga(2, 1),
            "fire": _ga(5, 1),
            "reload": _gb(2),
            "dash": _gb(0),
            "grenade": _gb(5),
            "melee": _gb(1),
            "overclock": _gb(3),
            "next_weapon": _gb(4),
            "prev_weapon": _ga(4, 1),
            "interact": _gb(0),
            "pause": _gb(7),
        }


def default_gamepad_bindings() -> dict[str, dict[str, Any]]:
    return default_player_bindings(2)


def binding_equals(a: dict[str, Any] | None, b: dict[str, Any] | None) -> bool:
    if not a or not b:
        return False
    return a == b


def format_binding(binding: dict[str, Any] | None) -> str:
    if not binding:
        return "UNBOUND"
    btype = binding.get("type")
    if btype == "scancode":
        sc = int(binding.get("code", 0))
        try:
            # Map physical scancode to readable name
            key = pygame.key.key_code(pygame.key.name(sc)) if False else sc
            # Scan common scancodes for clean display
            name = _SCANCODE_NAMES.get(sc)
            if name:
                return name
            return f"KEY#{sc}"
        except Exception:
            return f"KEY#{sc}"
    if btype == "mouse":
        btn = int(binding.get("button", 1))
        return {1: "LMB", 2: "MMB", 3: "RMB", 4: "MB4", 5: "MB5"}.get(btn, f"MOUSE{btn}")
    if btype == "joy_button":
        btn = int(binding.get("button", 0))
        return {0: "PAD A", 1: "PAD B", 2: "PAD X", 3: "PAD Y", 4: "LB", 5: "RB", 6: "BACK", 7: "START"}.get(
            btn, f"BTN {btn}"
        )
    if btype == "joy_axis":
        axis = int(binding.get("axis", 0))
        d = "+" if int(binding.get("dir", 1)) >= 0 else "-"
        axis_names = {0: "LS X", 1: "LS Y", 2: "RS X", 3: "RS Y", 4: "LT", 5: "RT"}
        return f"{axis_names.get(axis, f'AX{axis}')}{d}"
    return "?"


def _build_scancode_names() -> dict[int, str]:
    table: dict[int, str] = {}
    for attr in dir(pygame):
        if attr.startswith("KSCAN_"):
            val = getattr(pygame, attr)
            if isinstance(val, int):
                label = attr[6:].replace("_", " ")
                table[val] = label
    return table


_SCANCODE_NAMES = _build_scancode_names()


class PlayerInputState:
    """Per-frame snapshot of one player's resolved input."""

    def __init__(self) -> None:
        self.move_x = 0.0
        self.move_y = 0.0
        self.aim_x = 0.0
        self.aim_y = 0.0
        self.use_mouse_aim = False
        self.mouse_screen_pos = (0.0, 0.0)
        self.fire = False
        self.fire_pressed = False
        self.reload = False
        self.dash = False
        self.grenade = False
        self.melee = False
        self.overclock = False
        self.next_weapon = False
        self.prev_weapon = False
        self.interact = False
        self.pause = False
        self.weapon_slot: int | None = None


class InputManager:
    """Handles physical scancodes, mouse, gamepad hot-plugging, rebinding & profiles."""

    def __init__(self, save_manager: Any | None = None) -> None:
        self.save_manager = save_manager
        self.bindings: list[dict[str, dict[str, Any]]] = [
            default_player_bindings(i) for i in range(4)
        ]
        self.profiles: dict[str, list[dict[str, dict[str, Any]]]] = {}
        self.joysticks: dict[int, pygame.joystick.JoystickType] = {}
        self.player_joy_ids: list[int | None] = [None, None, None, None]
        self.controller_disconnected_flag = False

        # Live physical scancode states (tracked via KEYDOWN/KEYUP event.scancode!)
        self._down_scancodes: set[int] = set()
        self._pressed_scancodes: set[int] = set()
        self._down_mouse: set[int] = set()
        self._pressed_mouse: set[int] = set()
        self._down_joy_btn: dict[int, set[int]] = {}
        self._pressed_joy_btn: dict[int, set[int]] = {}
        self._prev_axis_active: dict[tuple[int, int, int], bool] = {}
        self._wheel_delta = 0
        self._weapon_slot_pressed: int | None = None

        self._load_from_save()
        self._init_joysticks()

    def _load_from_save(self) -> None:
        if not self.save_manager:
            return
        saved = self.save_manager.data.get("controls", {})
        if isinstance(saved, dict):
            for idx in range(4):
                key = f"player_{idx}"
                if isinstance(saved.get(key), dict):
                    merged = default_player_bindings(idx)
                    merged.update(saved[key])
                    self.bindings[idx] = merged
        profs = self.save_manager.data.get("control_profiles", {})
        if isinstance(profs, dict):
            self.profiles = copy.deepcopy(profs)

    def save_bindings(self) -> None:
        if not self.save_manager:
            return
        self.save_manager.data["controls"] = {
            f"player_{i}": copy.deepcopy(self.bindings[i]) for i in range(4)
        }
        self.save_manager.data["control_profiles"] = copy.deepcopy(self.profiles)
        self.save_manager.save()

    def _init_joysticks(self) -> None:
        try:
            if not pygame.joystick.get_init():
                pygame.joystick.init()
            for i in range(pygame.joystick.get_count()):
                joy = pygame.joystick.Joystick(i)
                joy.init()
                iid = joy.get_instance_id()
                self.joysticks[iid] = joy
                self._assign_joystick(iid)
        except Exception:
            pass

    def _assign_joystick(self, instance_id: int) -> None:
        if instance_id in self.player_joy_ids:
            return
        # Assign first unassigned slot (prefer P2..P4 if P1 uses KBM, or P1 if none)
        for slot in (1, 2, 3, 0):
            if self.player_joy_ids[slot] is None:
                self.player_joy_ids[slot] = instance_id
                return

    def begin_frame(self) -> None:
        self._pressed_scancodes.clear()
        self._pressed_mouse.clear()
        for s in self._pressed_joy_btn.values():
            s.clear()
        self._wheel_delta = 0
        self._weapon_slot_pressed = None
        self.controller_disconnected_flag = False

    def process_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            sc = getattr(event, "scancode", 0)
            if sc:
                if sc not in self._down_scancodes:
                    self._pressed_scancodes.add(sc)
                self._down_scancodes.add(sc)
            # Number keys 1..7 quick weapon select for P1
            slot_map = {
                pygame.KSCAN_1: 0, pygame.KSCAN_2: 1, pygame.KSCAN_3: 2,
                pygame.KSCAN_4: 3, pygame.KSCAN_5: 4, pygame.KSCAN_6: 5,
                pygame.KSCAN_7: 6,
            }
            if sc in slot_map:
                self._weapon_slot_pressed = slot_map[sc]
        elif event.type == pygame.KEYUP:
            sc = getattr(event, "scancode", 0)
            self._down_scancodes.discard(sc)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self._down_mouse.add(event.button)
            self._pressed_mouse.add(event.button)
        elif event.type == pygame.MOUSEBUTTONUP:
            self._down_mouse.discard(event.button)
        elif event.type == pygame.MOUSEWHEEL:
            self._wheel_delta += event.y
        elif event.type == pygame.JOYBUTTONDOWN:
            iid = event.instance_id
            self._down_joy_btn.setdefault(iid, set()).add(event.button)
            self._pressed_joy_btn.setdefault(iid, set()).add(event.button)
        elif event.type == pygame.JOYBUTTONUP:
            iid = event.instance_id
            self._down_joy_btn.setdefault(iid, set()).discard(event.button)
        elif event.type == pygame.JOYDEVICEADDED:
            try:
                joy = pygame.joystick.Joystick(event.device_index)
                joy.init()
                iid = joy.get_instance_id()
                self.joysticks[iid] = joy
                self._assign_joystick(iid)
            except Exception:
                pass
        elif event.type == pygame.JOYDEVICEREMOVED:
            iid = event.instance_id
            self.joysticks.pop(iid, None)
            self._down_joy_btn.pop(iid, None)
            for idx in range(4):
                if self.player_joy_ids[idx] == iid:
                    self.player_joy_ids[idx] = None
                    self.controller_disconnected_flag = True

    def clear_held(self) -> None:
        self._down_scancodes.clear()
        self._down_mouse.clear()
        for s in self._down_joy_btn.values():
            s.clear()

    def _is_binding_down(self, player_idx: int, binding: dict[str, Any] | None) -> bool:
        if not binding:
            return False
        btype = binding.get("type")
        if btype == "scancode":
            return int(binding.get("code", -1)) in self._down_scancodes
        if btype == "mouse":
            return int(binding.get("button", -1)) in self._down_mouse
        joy_id = self.player_joy_ids[player_idx]
        if joy_id is None or joy_id not in self.joysticks:
            return False
        if btype == "joy_button":
            return int(binding.get("button", -1)) in self._down_joy_btn.get(joy_id, set())
        if btype == "joy_axis":
            joy = self.joysticks[joy_id]
            ax = int(binding.get("axis", 0))
            if ax < joy.get_numaxes():
                val = joy.get_axis(ax)
                d = int(binding.get("dir", 1))
                return (val > 0.35) if d > 0 else (val < -0.35)
        return False

    def _is_binding_pressed(self, player_idx: int, binding: dict[str, Any] | None) -> bool:
        if not binding:
            return False
        btype = binding.get("type")
        if btype == "scancode":
            return int(binding.get("code", -1)) in self._pressed_scancodes
        if btype == "mouse":
            return int(binding.get("button", -1)) in self._pressed_mouse
        joy_id = self.player_joy_ids[player_idx]
        if joy_id is None or joy_id not in self.joysticks:
            return False
        if btype == "joy_button":
            return int(binding.get("button", -1)) in self._pressed_joy_btn.get(joy_id, set())
        if btype == "joy_axis":
            now = self._is_binding_down(player_idx, binding)
            key = (joy_id, int(binding.get("axis", 0)), int(binding.get("dir", 1)))
            prev = self._prev_axis_active.get(key, False)
            self._prev_axis_active[key] = now
            return now and not prev
        return False

    def get_player_state(self, player_idx: int) -> PlayerInputState:
        st = PlayerInputState()
        b = self.bindings[player_idx]

        mx = (1.0 if self._is_binding_down(player_idx, b.get("move_right")) else 0.0) - (
            1.0 if self._is_binding_down(player_idx, b.get("move_left")) else 0.0
        )
        my = (1.0 if self._is_binding_down(player_idx, b.get("move_down")) else 0.0) - (
            1.0 if self._is_binding_down(player_idx, b.get("move_up")) else 0.0
        )

        # Analog stick override if joystick attached to this player
        joy_id = self.player_joy_ids[player_idx]
        if joy_id is not None and joy_id in self.joysticks:
            joy = self.joysticks[joy_id]
            if joy.get_numaxes() >= 2:
                lx, ly = joy.get_axis(0), joy.get_axis(1)
                if math.hypot(lx, ly) > 0.2:
                    mx, my = lx, ly
            if joy.get_numaxes() >= 4:
                rx, ry = joy.get_axis(2), joy.get_axis(3)
                if math.hypot(rx, ry) > 0.25:
                    st.aim_x, st.aim_y = rx, ry

        mag = math.hypot(mx, my)
        if mag > 1.0:
            mx /= mag
            my /= mag
        st.move_x, st.move_y = mx, my

        # Keyboard aim keys
        ax = (1.0 if self._is_binding_down(player_idx, b.get("aim_right")) else 0.0) - (
            1.0 if self._is_binding_down(player_idx, b.get("aim_left")) else 0.0
        )
        ay = (1.0 if self._is_binding_down(player_idx, b.get("aim_down")) else 0.0) - (
            1.0 if self._is_binding_down(player_idx, b.get("aim_up")) else 0.0
        )
        if ax != 0.0 or ay != 0.0:
            amag = math.hypot(ax, ay)
            st.aim_x, st.aim_y = ax / amag, ay / amag

        # Player 1 uses mouse aim when fire is bound to mouse or no stick/KB aim active
        if player_idx == 0 and st.aim_x == 0.0 and st.aim_y == 0.0:
            st.use_mouse_aim = True
            st.mouse_screen_pos = pygame.mouse.get_pos()

        st.fire = self._is_binding_down(player_idx, b.get("fire"))
        st.fire_pressed = self._is_binding_pressed(player_idx, b.get("fire"))
        st.reload = self._is_binding_pressed(player_idx, b.get("reload"))
        st.dash = self._is_binding_pressed(player_idx, b.get("dash"))
        st.grenade = self._is_binding_pressed(player_idx, b.get("grenade"))
        st.melee = self._is_binding_pressed(player_idx, b.get("melee"))
        st.overclock = self._is_binding_pressed(player_idx, b.get("overclock"))
        st.next_weapon = self._is_binding_pressed(player_idx, b.get("next_weapon")) or (
            player_idx == 0 and self._wheel_delta > 0
        )
        st.prev_weapon = self._is_binding_pressed(player_idx, b.get("prev_weapon")) or (
            player_idx == 0 and self._wheel_delta < 0
        )
        st.interact = self._is_binding_pressed(player_idx, b.get("interact"))
        st.pause = self._is_binding_pressed(player_idx, b.get("pause"))
        if player_idx == 0 and self._weapon_slot_pressed is not None:
            st.weapon_slot = self._weapon_slot_pressed
        return st

    def find_conflict(
        self, player_idx: int, action: str, new_binding: dict[str, Any]
    ) -> tuple[int, str] | None:
        """Return (conflict_player_idx, conflict_action) if new_binding is already bound."""
        for p_idx in range(4):
            for act, b in self.bindings[p_idx].items():
                if p_idx == player_idx and act == action:
                    continue
                if binding_equals(b, new_binding):
                    return (p_idx, act)
        return None

    def rebind(
        self,
        player_idx: int,
        action: str,
        new_binding: dict[str, Any],
        swap_on_conflict: bool = True,
    ) -> tuple[bool, tuple[int, str] | None]:
        """Rebind an action; supports conflict detection with swap or cancel."""
        conflict = self.find_conflict(player_idx, action, new_binding)
        if conflict is not None:
            if not swap_on_conflict:
                return False, conflict
            c_player, c_action = conflict
            old = copy.deepcopy(self.bindings[player_idx].get(action))
            self.bindings[player_idx][action] = copy.deepcopy(new_binding)
            if old is not None:
                self.bindings[c_player][c_action] = old
            self.save_bindings()
            return True, conflict

        self.bindings[player_idx][action] = copy.deepcopy(new_binding)
        self.save_bindings()
        return True, None

    def reset_player(self, player_idx: int) -> None:
        self.bindings[player_idx] = default_player_bindings(player_idx)
        self.save_bindings()

    def reset_all(self) -> None:
        self.bindings = [default_player_bindings(i) for i in range(4)]
        self.save_bindings()

    def save_profile(self, name: str) -> None:
        self.profiles[name] = copy.deepcopy(self.bindings)
        self.save_bindings()

    def load_profile(self, name: str) -> bool:
        if name not in self.profiles:
            return False
        self.bindings = copy.deepcopy(self.profiles[name])
        self.save_bindings()
        return True

    def prompt_for(self, player_idx: int, action: str) -> str:
        return format_binding(self.bindings[player_idx].get(action))

    @staticmethod
    def capture_from_event(event: pygame.event.Event) -> tuple[str, dict[str, Any] | None]:
        """Parse a pygame event during key-capture mode.

        Returns ('cancel', None) on Escape, ('captured', binding) on valid input,
        or ('ignore', None) otherwise.
        """
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE or getattr(event, "scancode", 0) == pygame.KSCAN_ESCAPE:
                return ("cancel", None)
            sc = getattr(event, "scancode", 0)
            if sc:
                return ("captured", _sc(sc))
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button in (1, 2, 3, 4, 5):
                return ("captured", _mb(event.button))
        elif event.type == pygame.JOYBUTTONDOWN:
            return ("captured", _gb(event.button))
        elif event.type == pygame.JOYAXISMOTION:
            if abs(event.value) > 0.65:
                return ("captured", _ga(event.axis, 1 if event.value > 0 else -1))
        return ("ignore", None)
