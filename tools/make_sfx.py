#!/usr/bin/env python3
"""Synthesize punchy weapon & gameplay SFX missing from Kenney packs.

Exports OGG Vorbis files into assets/audio/sfx/.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "audio" / "sfx"
SR = 44100


def lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    n = len(x)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    spec = np.fft.rfft(x)
    gain = 1.0 / np.sqrt(1.0 + (freqs / max(cutoff, 20.0)) ** 4)
    return np.fft.irfft(spec * gain, n=n)


def bandpass(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return lowpass(x, hi) - lowpass(x, lo)


def save_sfx(name: str, sig: np.ndarray) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    peak = np.max(np.abs(sig))
    if peak > 0:
        sig = np.tanh(sig / peak * 1.2) * 0.88
    out_path = OUT_DIR / f"{name}.ogg"
    sf.write(str(out_path), sig.astype(np.float32), SR, format="OGG", subtype="VORBIS")


def main() -> None:
    rng = np.random.default_rng(1337)

    # 1. Pistol: crisp crack + short punch
    t = np.arange(int(0.16 * SR)) / SR
    punch = np.sin(2 * np.pi * (190 * np.exp(-t * 35) + 55) * t) * np.exp(-t * 35)
    crack = bandpass(rng.standard_normal(len(t)), 700, 6500) * np.exp(-t * 40)
    save_sfx("pistol", punch * 0.9 + crack * 0.85)

    # 2. SMG: tight rapid snap
    t = np.arange(int(0.11 * SR)) / SR
    punch = np.sin(2 * np.pi * (240 * np.exp(-t * 48) + 70) * t) * np.exp(-t * 45)
    crack = bandpass(rng.standard_normal(len(t)), 1100, 8000) * np.exp(-t * 52)
    save_sfx("smg", punch * 0.75 + crack * 0.9)

    # 3. Shotgun: massive chest-thump + wide roaring blast + subtle pump click
    t = np.arange(int(0.42 * SR)) / SR
    sub = np.sin(2 * np.pi * (130 * np.exp(-t * 16) + 38) * t) * np.exp(-t * 12)
    blast = lowpass(rng.standard_normal(len(t)), 4200) * np.exp(-t * 11)
    transient = rng.standard_normal(len(t)) * np.exp(-t * 95)
    # Subtle mechanical pump at t=0.22s
    pump = np.zeros_like(t)
    p0 = int(0.22 * SR)
    p1 = min(len(t), p0 + int(0.06 * SR))
    tp = np.arange(p1 - p0) / SR
    pump[p0:p1] = bandpass(rng.standard_normal(p1 - p0), 1500, 5000) * np.exp(-tp * 55) * 0.35
    save_sfx("shotgun", sub * 1.2 + blast * 1.1 + transient * 0.9 + pump)

    # 4. Assault Rifle: sharp supersonic bark + mid body
    t = np.arange(int(0.20 * SR)) / SR
    body = np.sin(2 * np.pi * (170 * np.exp(-t * 28) + 60) * t) * np.exp(-t * 26)
    crack = bandpass(rng.standard_normal(len(t)), 900, 7500) * np.exp(-t * 28)
    tail = lowpass(rng.standard_normal(len(t)), 1800) * np.exp(-t * 16) * 0.45
    save_sfx("rifle", body * 0.95 + crack * 1.0 + tail)

    # 5. Rocket Launch: ignition thump + pressurized whoosh
    t = np.arange(int(0.45 * SR)) / SR
    thump = np.sin(2 * np.pi * (110 * np.exp(-t * 18) + 42) * t) * np.exp(-t * 14)
    whoosh_env = np.sin(np.minimum(1.0, t / 0.08) * np.pi * 0.5) * np.exp(-t * 5.0)
    whoosh = bandpass(rng.standard_normal(len(t)), 350, 3200) * whoosh_env
    save_sfx("rocket_launch", thump * 0.9 + whoosh * 1.1)

    # 6. Explosion: deep sub-bass boom + crumbling debris
    t = np.arange(int(0.85 * SR)) / SR
    boom = np.sin(2 * np.pi * (95 * np.exp(-t * 8) + 28) * t) * np.exp(-t * 4.5)
    rumble = lowpass(rng.standard_normal(len(t)), 900) * np.exp(-t * 4.0)
    shrapnel = bandpass(rng.standard_normal(len(t)), 1200, 6000) * np.exp(-t * 14.0) * 0.7
    save_sfx("explosion", boom * 1.3 + rumble * 1.2 + shrapnel)

    # 7. Melee swoosh: fast filtered air whip
    t = np.arange(int(0.18 * SR)) / SR
    env = np.sin(np.pi * t / 0.18) ** 1.5
    swoosh = bandpass(rng.standard_normal(len(t)), 400, 2600) * env
    save_sfx("melee", swoosh * 1.1)

    # 8. Reload: two crisp mechanical clicks (mag out + slide rack)
    t = np.arange(int(0.32 * SR)) / SR
    sig = np.zeros_like(t)
    for start, freq in [(0.02, 2200), (0.17, 3100), (0.21, 1800)]:
        i0 = int(start * SR)
        i1 = min(len(t), i0 + int(0.035 * SR))
        dt = np.arange(i1 - i0) / SR
        c = (np.sin(2 * np.pi * freq * dt) * 0.4 + bandpass(rng.standard_normal(i1 - i0), 1500, 6000) * 0.8) * np.exp(-dt * 95)
        sig[i0:i1] += c
    save_sfx("reload", sig)

    # 9. Dash: crisp tactical jet burst
    t = np.arange(int(0.20 * SR)) / SR
    sweep = np.sin(2 * np.pi * (420 * np.exp(-t * 10) + 120) * t) * np.exp(-t * 14) * 0.4
    air = bandpass(rng.standard_normal(len(t)), 800, 5000) * np.exp(-t * 16)
    save_sfx("dash", sweep + air * 0.9)

    # 10. Overclock activate: time-dilation bass drop + rising harmonic shimmer
    t = np.arange(int(0.55 * SR)) / SR
    drop = np.sin(2 * np.pi * (180 * np.exp(-t * 5) + 45) * t) * np.exp(-t * 3.5)
    shimmer = np.sin(2 * np.pi * (520 + 680 * t) * t) * np.exp(-t * 4.0) * 0.45
    save_sfx("overclock_on", drop * 1.1 + shimmer)

    # 11. Overclock deactivate
    t = np.arange(int(0.30 * SR)) / SR
    rev = np.sin(2 * np.pi * (140 + 360 * t) * t) * np.exp(-t * 7.0) * 0.7
    save_sfx("overclock_off", rev)

    # 12. Echo spawn: ethereal dual-tone phase chime
    t = np.arange(int(0.45 * SR)) / SR
    tone = (np.sin(2 * np.pi * 660 * t) + 0.6 * np.sin(2 * np.pi * 990 * t)) * np.exp(-t * 6.0)
    wobble = 0.7 + 0.3 * np.sin(2 * np.pi * 14 * t)
    save_sfx("echo_spawn", tone * wobble)

    # 13. Arena hazard alarm: 2-pulse klaxon
    t = np.arange(int(0.60 * SR)) / SR
    gate = ((t < 0.22) | ((t > 0.30) & (t < 0.52))).astype(np.float64)
    freq = 640.0 + 180.0 * np.sin(2 * np.pi * 4.0 * t)
    klaxon = np.tanh(np.sin(2 * np.pi * np.cumsum(freq) / SR) * 2.2) * gate * 0.65
    save_sfx("alarm", klaxon)

    # 14. Empty trigger click
    t = np.arange(int(0.05 * SR)) / SR
    click = bandpass(rng.standard_normal(len(t)), 2500, 7000) * np.exp(-t * 140)
    save_sfx("empty_click", click)

    # 15. Pickup chime
    t = np.arange(int(0.22 * SR)) / SR
    f = np.where(t < 0.09, 587.33, 880.0)
    p = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 12.0)
    save_sfx("pickup", p)

    print(f"Generated 15 synthesized SFX files in {OUT_DIR.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
