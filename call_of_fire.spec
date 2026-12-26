# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for CALL OF FIRE (macOS .app, Windows, Linux)."""

from pathlib import Path
import sys

ROOT = Path(SPECPATH)

# Bundle only runtime-needed asset directories (keeps release archives lean)
datas = [
    (str(ROOT / "data"), "data"),
    (str(ROOT / "CREDITS.md"), "."),
    (str(ROOT / "assets" / "audio"), "assets/audio"),
    (str(ROOT / "assets" / "icon"), "assets/icon"),
    (str(ROOT / "assets" / "kenney" / "top-down-shooter" / "PNG"), "assets/kenney/top-down-shooter/PNG"),
    (str(ROOT / "assets" / "kenney" / "crosshair-pack" / "PNG" / "Outline"), "assets/kenney/crosshair-pack/PNG/Outline"),
    (str(ROOT / "assets" / "kenney" / "kenney-fonts" / "Fonts"), "assets/kenney/kenney-fonts/Fonts"),
    (str(ROOT / "assets" / "kenney" / "particle-pack" / "PNG (Transparent)"), "assets/kenney/particle-pack/PNG (Transparent)"),
    (str(ROOT / "assets" / "kenney" / "smoke-particles" / "PNG"), "assets/kenney/smoke-particles/PNG"),
    (str(ROOT / "assets" / "kenney" / "game-icons" / "PNG" / "White" / "1x"), "assets/kenney/game-icons/PNG/White/1x"),
    (str(ROOT / "assets" / "kenney" / "impact-sounds" / "Audio"), "assets/kenney/impact-sounds/Audio"),
    (str(ROOT / "assets" / "kenney" / "sci-fi-sounds" / "Audio"), "assets/kenney/sci-fi-sounds/Audio"),
    (str(ROOT / "assets" / "kenney" / "interface-sounds" / "Audio"), "assets/kenney/interface-sounds/Audio"),
    (str(ROOT / "assets" / "kenney" / "music-jingles" / "Audio"), "assets/kenney/music-jingles/Audio"),
]

if sys.platform == "darwin":
    icon_file = str(ROOT / "assets" / "icon" / "call_of_fire.icns")
elif sys.platform == "win32":
    icon_file = str(ROOT / "assets" / "icon" / "call_of_fire.ico")
else:
    icon_file = str(ROOT / "assets" / "icon" / "call_of_fire.png")

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "PIL", "soundfile"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CallOfFire",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=icon_file,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="CallOfFire",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="CallOfFire.app",
        icon=icon_file,
        bundle_identifier="com.calloffire.game",
        info_plist={
            "NSHighResolutionCapable": True,
            "CFBundleShortVersionString": "1.0.0",
        },
    )
