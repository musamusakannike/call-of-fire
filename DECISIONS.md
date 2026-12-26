# CALL OF FIRE — Design & Engineering Decisions

This document logs all major architectural, visual, audio, gameplay, and release decisions made during development.

## 1. Engine & Toolchain
- **Python 3.12 + pygame-ce 2.5.3**: Chosen for superior SDL2 performance, `FRect`/`Vector2` speed, modern gamepad hot-plug events (`JOYDEVICEADDED`/`JOYDEVICEREMOVED`), and active community maintenance over legacy `pygame`.
- **Fixed-Timestep Simulation (`dt = 1/60s`)**: Simulation runs on a deterministic fixed accumulator (capped at `0.05s` per frame to prevent spiral-of-death), cleanly separated from rendering.
- **Resource Path Helper (`call_of_fire/core/resources.py`)**: All assets and data files load through `resource_path(...)`, which transparently resolves `sys._MEIPASS` under PyInstaller bundles and the repo root when running from source.

## 2. Visual Style & Asset Pipeline
- **Consistent Vector Style**: Uses Kenney's `top-down-shooter` vector sprites paired with `ui-pack-sci-fi` / `ui-pack`, `crosshair-pack`, `game-icons`, `input-prompts`, `kenney-fonts`, `particle-pack`, and `smoke-particles`. No pixel-art packs are mixed in.
- **Reproducible Fetching (`tools/fetch_assets.py`)**: Queries each Kenney asset page, verifies the CC0 license text, resolves the `/download-link/<id>` endpoint, caches zips in `assets/.cache/`, unpacks to `assets/kenney/<slug>/`, and generates `CREDITS.md`.
- **Cached Rotations & Pre-Converted Surfaces**: Sprites are converted with `.convert_alpha()` once at load time, and rotated variants are quantized (every 3 degrees) and LRU-cached to maintain 60 FPS with 100+ entities.

## 3. Audio Pipeline
- **Original Looping OGG Music (`tools/make_music.py`)**: Synthesized programmatically using `numpy` and exported as OGG Vorbis via `soundfile` (`menu`, `calm`, `combat`, `boss`, `endless`), with seamless loop boundaries and dynamic intensity crossfading.
- **Kenney Jingles & Layered/Synthesized SFX (`tools/make_sfx.py`)**: Kenney's `music-jingles` are used for victory, defeat, and level transitions. Kenney's `impact-sounds`, `sci-fi-sounds`, `digital-audio`, and `interface-sounds` provide UI, impact, and sci-fi cues; punchy gunfire (shotgun, rifle, SMG, pistol, rocket launch, explosion, reload, melee swoosh, overclock pulse, echo warp) are synthesized/layered as OGG files so every weapon has distinct weight.

## 4. Architecture & Performance
- **Modular Package Layout**: `call_of_fire/{core,scenes,entities,ai,weapons,levels,ui,audio,input,save}/`, with `main.py` as a thin entrypoint.
- **Spatial Hashing & Object Pooling**: Projectiles and particles use object pools; entity-vs-entity and projectile-vs-entity queries use a uniform grid spatial hash (`cell_size = 128 px`) to hit 60 FPS with 100 enemies and 500 projectiles.
- **Data-Driven Design**: Weapons (`data/weapons.json`), AI profiles (`data/ai_profiles.json`), upgrades (`data/upgrades.json`), and all Story / Versus / Endless maps (`data/levels/*.json`) are stored in JSON data files.
- **Save System**: Stored in the OS user data directory (`~/.local/share/CallOfFire`, `~/Library/Application Support/CallOfFire`, `%APPDATA%/CallOfFire`) with schema versioning, atomic temp-file + `os.replace` writes, and automatic backup/recovery on corrupt JSON.

## 5. Controls & Local Multiplayer
- **Physical Scancodes**: Keyboard bindings store SDL scancodes (`event.scancode`) so WASD works identically on AZERTY, QWERTZ, Dvorak, and Colemak layouts, with human-readable key labels rendered dynamically.
- **Single-Mouse + Multi-Player Strategy**: Player 1 defaults to Keyboard + Mouse; Players 2–4 default to Gamepads (with hot-plugging) or Keyboard-only layouts with dedicated aim keys and optional aim assist. The Controls screen explicitly notes keyboard rollover (NKRO) limitations when multiple players share one keyboard.
- **Shared Dynamic Camera & 2P Split Screen**: Local multiplayer uses a smooth zoom-to-fit shared camera by default, with an optional horizontal/vertical split-screen toggle for 2-player matches.
