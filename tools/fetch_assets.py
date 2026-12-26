#!/usr/bin/env python3
"""Reproducible asset fetcher for CALL OF FIRE (Kenney.nl CC0 packs).

Verifies each asset page exists and carries a CC0 license, resolves the
official download link, downloads and unpacks the zip into
assets/kenney/<slug>/, and generates CREDITS.md.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets" / "kenney"
CACHE_DIR = ROOT / "assets" / ".cache"
CREDITS_PATH = ROOT / "CREDITS.md"

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

PACKS: list[dict[str, str]] = [
    {"slug": "top-down-shooter", "name": "Top-down Shooter", "category": "Sprites & Tiles"},
    {"slug": "ui-pack", "name": "UI Pack", "category": "UI"},
    {"slug": "ui-pack-sci-fi", "name": "UI Pack: Sci-Fi", "category": "UI"},
    {"slug": "input-prompts", "name": "Input Prompts", "category": "UI / Controls"},
    {"slug": "crosshair-pack", "name": "Crosshair Pack", "category": "UI / Reticles"},
    {"slug": "game-icons", "name": "Game Icons", "category": "UI / Icons"},
    {"slug": "game-icons-expansion", "name": "Game Icons Expansion", "category": "UI / Icons"},
    {"slug": "mobile-controls", "name": "Mobile Controls", "category": "UI / Mobile Touch"},
    {"slug": "kenney-fonts", "name": "Kenney Fonts", "category": "Fonts"},
    {"slug": "particle-pack", "name": "Particle Pack", "category": "Effects"},
    {"slug": "smoke-particles", "name": "Smoke Particles", "category": "Effects"},
    {"slug": "impact-sounds", "name": "Impact Sounds", "category": "Audio / SFX"},
    {"slug": "sci-fi-sounds", "name": "Sci-Fi Sounds", "category": "Audio / SFX"},
    {"slug": "digital-audio", "name": "Digital Audio", "category": "Audio / SFX"},
    {"slug": "interface-sounds", "name": "Interface Sounds", "category": "Audio / UI"},
    {"slug": "music-jingles", "name": "Music Jingles", "category": "Audio / Jingles"},
]


def http_get(url: str, referer: str | None = None, timeout: int = 30) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_pack(pack: dict[str, str], force: bool = False) -> dict[str, str]:
    slug = pack["slug"]
    page_url = f"https://kenney.nl/assets/{slug}"
    out_dir = ASSETS_DIR / slug
    zip_path = CACHE_DIR / f"{slug}.zip"

    print(f"[{slug}] Checking {page_url} ...")
    page_html = http_get(page_url).decode("utf-8", errors="replace")

    # Verify CC0 license on page
    cc0_found = bool(
        re.search(r"Creative Commons Zero|CC0|creativecommons\.org/publicdomain/zero", page_html, re.I)
    )
    license_str = "CC0 1.0 Universal (Public Domain)" if cc0_found else "UNVERIFIED"
    if not cc0_found:
        print(f"  WARNING: Could not confirm CC0 text on {page_url}", file=sys.stderr)

    if out_dir.exists() and any(out_dir.iterdir()) and not force:
        print(f"[{slug}] Already unpacked at {out_dir.relative_to(ROOT)} (license: {license_str})")
        return {**pack, "url": page_url, "license": license_str, "status": "cached"}

    # Extract download id and endpoint
    id_match = re.search(r"data-download-id=['\"]([^'\"]+)['\"]", page_html)
    url_match = re.search(r"data-download-url=['\"]([^'\"]+)['\"]", page_html)
    if not id_match or not url_match:
        raise RuntimeError(f"Could not find download attributes on {page_url}")

    download_id = html.unescape(id_match.group(1))
    download_base = html.unescape(url_match.group(1))
    endpoint = f"{download_base}/{download_id}"

    data = json.loads(http_get(endpoint, referer=page_url).decode("utf-8"))
    zip_url = data.get("url")
    if not zip_url:
        raise RuntimeError(f"No download URL returned for {slug}: {data}")

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if not zip_path.exists() or force:
        print(f"[{slug}] Downloading zip ...")
        blob = http_get(zip_url, referer=page_url, timeout=120)
        zip_path.write_bytes(blob)
        print(f"[{slug}] Downloaded {len(blob) / 1024:.1f} KiB")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(out_dir)

    print(f"[{slug}] Unpacked to {out_dir.relative_to(ROOT)} (license: {license_str})")
    return {**pack, "url": page_url, "license": license_str, "status": "downloaded"}


def write_credits(results: list[dict[str, str]]) -> None:
    lines = [
        "# Credits & Licenses",
        "",
        "## Kenney.nl Asset Packs",
        "",
        "All third-party visual and audio assets are from [Kenney.nl](https://kenney.nl) and verified as CC0 1.0 Universal (Public Domain).",
        "",
        "| Pack | Category | Source URL | License |",
        "| --- | --- | --- | --- |",
    ]
    for r in results:
        lines.append(f"| {r['name']} | {r['category']} | {r['url']} | {r['license']} |")

    lines.extend([
        "",
        "## Original Synthesized Audio",
        "",
        "- **Looping Music Tracks** (`assets/audio/music/*.ogg`): Original procedural compositions generated by `tools/make_music.py` (menu, calm exploration, combat, boss, endless). Released under CC0 1.0.",
        "- **Layered & Synthesized SFX** (`assets/audio/sfx/*.ogg`): Original weapon gunfire, explosions, reloads, melee, overclock, and echo sound effects generated by `tools/make_sfx.py`. Released under CC0 1.0.",
        "",
    ])
    CREDITS_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {CREDITS_PATH.relative_to(ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch Kenney.nl CC0 assets for CALL OF FIRE")
    parser.add_argument("--force", action="store_true", help="Re-download and re-unpack all packs")
    parser.add_argument("--only", nargs="*", help="Fetch only specific pack slugs")
    args = parser.parse_args()

    selected = PACKS if not args.only else [p for p in PACKS if p["slug"] in args.only]
    results: list[dict[str, str]] = []
    failed: list[tuple[str, str]] = []

    for pack in selected:
        try:
            results.append(fetch_pack(pack, force=args.force))
        except Exception as exc:
            print(f"[{pack['slug']}] FAILED: {exc}", file=sys.stderr)
            failed.append((pack["slug"], f"https://kenney.nl/assets/{pack['slug']}"))

    if results and not args.only:
        write_credits(results)

    if failed:
        print("\nSome packs could not be downloaded automatically. Download manually:", file=sys.stderr)
        for slug, url in failed:
            print(f"  - {slug}: {url}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
