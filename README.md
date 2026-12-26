# CALL OF FIRE

A complete, tactical top-down shooter built in Python with `pygame-ce`, featuring Kenney CC0 vector artwork, original looping OGG soundtracks, tactical bot AI, Story Campaign (3 acts, 12 levels + tutorial, 3 multi-phase bosses), Endless Survival, Versus AI, and 2–4 player Local Multiplayer (with optional 2P split screen).

## Signature Twists
1. **Echoes**: Periodically and on death, a temporal ghost replays your last 10 seconds of movement and fire—solving pressure-switch puzzles and drawing fire in Story mode, or hunting you as a Corrupted Echo in Endless mode.
2. **Overclock**: Kill streaks charge the Overclock meter. Activate it (`Q`) to slow enemies and boost weapon power—but holding it past 3.5 seconds drains your health.
3. **Living Arena**: Power blackouts, sector lockdowns, toxic gas leaks, and supply drops dynamically reshape the fight, always with a readable countdown warning.

## Running From Source

Requires **Python 3.12.x** (tested on Python 3.12.16).

```bash
pip install -r requirements-dev.txt

# 1. Download & verify Kenney.nl CC0 assets (generates CREDITS.md)
python3 tools/fetch_assets.py

# 2. Generate original looping OGG music, synthesized SFX, and app icons
python3 tools/make_music.py
python3 tools/make_sfx.py
python3 tools/make_icon.py

# 3. Launch CALL OF FIRE
python3 main.py
```

## Controls (Default)

All actions are rebindable per player (`Settings & Controls -> Controls & Rebind`) for keyboard (stored by physical scancode for AZERTY/QWERTZ/Dvorak support), mouse buttons, and gamepad buttons/axes, with conflict detection (Swap or Cancel), saved profiles, and `Escape` to cancel capture.

| Action | Player 1 (KB+Mouse) | Player 2 (Keyboard) | Gamepad (P1–P4) |
| --- | --- | --- | --- |
| Move | `W A S D` | `I J K L` | Left Stick |
| Aim | Mouse Cursor | Arrow Keys (+ Aim Assist) | Right Stick |
| Fire | Left Click (`LMB`) | `Right Ctrl` | Right Trigger (`RT`) |
| Dash | `Space` | `Right Shift` | `A` / Cross |
| Reload | `R` | `O` | `X` / Square |
| Grenade | `G` | `U` | `RB` |
| Melee | `V` | `M` | `B` / Circle |
| Overclock | `Q` | `P` | `Y` / Triangle |
| Switch Weapon | `E` / `Tab` / `1–5` / Wheel | `[` / `]` | `LB` / `LT` |
| AI Debug Overlay | `F3` | `F3` | — |
| Pause | `Escape` | `Backspace` | `Start` |

> **Local Multiplayer Keyboard Note**: Many standard keyboards have 2–6 key rollover (NKRO limits) and may drop simultaneous key presses when multiple people share one keyboard. Plugging in USB/Bluetooth gamepads is recommended for 2–4 local players; controllers hot-plug automatically.

## Testing

```bash
python3 -m pytest -v
```

## Building Packaged Releases Locally

PyInstaller builds for the current host OS/architecture:

```bash
pyinstaller --clean --noconfirm call_of_fire.spec
```

- **Linux**: `dist/CallOfFire/CallOfFire`
- **Windows**: `dist\CallOfFire\CallOfFire.exe`
- **macOS**: `dist/CallOfFire.app`

Multi-platform release builds (macOS arm64, macOS x86_64, Windows x64, Linux x64) are automated via `.github/workflows/release.yml` when pushing a version tag (`git tag v1.0.0 && git push --tags`).

## Opening Unsigned Builds (macOS & Windows)

Until code-signing certificates are configured in CI:

- **macOS (Gatekeeper)**:
  1. Unzip `CallOfFire-macos-arm64.zip` (Apple Silicon) or `CallOfFire-macos-x86_64.zip` (Intel).
  2. Either right-click `CallOfFire.app` → **Open** → **Open**, or clear the quarantine attribute in Terminal:
     ```bash
     xattr -cr /path/to/CallOfFire.app
     ```
- **Windows (SmartScreen)**:
  1. Extract `CallOfFire-windows-x64.zip` and double-click `CallOfFire.exe`.
  2. On the SmartScreen prompt, click **More info** → **Run anyway**.

### Where Signing & Notarization Go Later
In `.github/workflows/release.yml`, see the `# --- SIGNING & NOTARIZATION HOOK ---` comment right after the `Build with PyInstaller` step:
- **macOS**: Import your Developer ID Application certificate into a temporary keychain, run `codesign --deep --force --options runtime --sign "$APPLE_IDENTITY" dist/CallOfFire.app`, submit with `xcrun notarytool submit ... --wait`, and run `xcrun stapler staple dist/CallOfFire.app` before zipping.
- **Windows**: Import your Authenticode certificate and sign `dist\CallOfFire\CallOfFire.exe` with `signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256` before `Compress-Archive`.

## Troubleshooting
- **No audio on headless/minimal Linux**: Ensure `libsdl2-2.0-0` and PulseAudio/PipeWire or ALSA are active; the game degrades gracefully if no audio device is found.
- **Corrupt save file**: Save data lives in your OS user data directory (`~/.local/share/CallOfFire`, `~/Library/Application Support/CallOfFire`, or `%APPDATA%\CallOfFire`). Corrupt files are automatically quarantined and recovered from `save.json.bak` or clean defaults.
- **Crash logs**: Unhandled exceptions are written to `crash.log` in the same user data directory.
