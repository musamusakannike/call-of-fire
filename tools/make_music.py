#!/usr/bin/env python3
"""Procedural looping OGG music generator for CALL OF FIRE.

Generates 5 seamless looping tactical-action soundtracks in OGG Vorbis:
  - menu.ogg
  - calm.ogg
  - combat.ogg
  - boss.ogg
  - endless.ogg
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "audio" / "music"
SR = 44100


def midi_to_hz(note: float) -> float:
    return 440.0 * (2.0 ** ((note - 69.0) / 12.0))


def saw_wave(phase: np.ndarray) -> np.ndarray:
    return 2.0 * (phase / (2.0 * np.pi) - np.floor(0.5 + phase / (2.0 * np.pi)))


def square_wave(phase: np.ndarray, duty: float = 0.5) -> np.ndarray:
    frac = (phase / (2.0 * np.pi)) % 1.0
    return np.where(frac < duty, 1.0, -1.0)


def lowpass_simple(x: np.ndarray, cutoff_hz: float) -> np.ndarray:
    """Fast 1-pole IIR lowpass using vectorized FFT filter for clean musical tone."""
    n = len(x)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    spec = np.fft.rfft(x)
    # Smooth 2nd-order Butterworth-like rolloff
    gain = 1.0 / np.sqrt(1.0 + (freqs / max(cutoff_hz, 20.0)) ** 4)
    return np.fft.irfft(spec * gain, n=n)


def synth_note(
    freq: float,
    dur: float,
    wave: str = "saw",
    attack: float = 0.01,
    release: float = 0.08,
    cutoff: float = 2400.0,
    detune: float = 0.004,
) -> np.ndarray:
    n = max(1, int(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    p1 = 2.0 * np.pi * freq * t
    p2 = 2.0 * np.pi * freq * (1.0 + detune) * t
    if wave == "saw":
        sig = 0.55 * saw_wave(p1) + 0.45 * saw_wave(p2)
    elif wave == "square":
        sig = 0.6 * square_wave(p1, 0.35) + 0.4 * square_wave(p2, 0.5)
    elif wave == "sub":
        sig = 0.75 * np.sin(p1) + 0.25 * np.sin(2.0 * p1)
    else:
        sig = 0.7 * np.sin(p1) + 0.3 * np.sin(p2)

    # ADSR-like envelope
    env = np.ones(n, dtype=np.float64)
    a_n = min(n, max(1, int(attack * SR)))
    r_n = min(n, max(1, int(release * SR)))
    env[:a_n] = np.linspace(0.0, 1.0, a_n)
    env[-r_n:] *= np.linspace(1.0, 0.0, r_n)
    sig *= env
    if cutoff < 16000.0:
        sig = lowpass_simple(sig, cutoff)
    return sig


def synth_kick(dur: float = 0.18, punch: float = 150.0) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    freq = 44.0 + punch * np.exp(-t * 32.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / SR
    env = np.exp(-t * 18.0)
    click = np.exp(-t * 180.0) * 0.4
    return np.tanh((np.sin(phase) * env + click) * 1.6) * 0.85


def synth_snare(dur: float = 0.14, rng: np.random.Generator | None = None) -> np.ndarray:
    rng = rng or np.random.default_rng(42)
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n) * np.exp(-t * 22.0)
    body = np.sin(2.0 * np.pi * 185.0 * t) * np.exp(-t * 30.0)
    sig = lowpass_simple(noise, 5500.0) * 0.65 + body * 0.55
    return np.tanh(sig * 1.4) * 0.75


def synth_hat(dur: float = 0.045, open_hat: bool = False, rng: np.random.Generator | None = None) -> np.ndarray:
    rng = rng or np.random.default_rng(7)
    n = int((0.12 if open_hat else dur) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n)
    # Highpass via subtracting lowpass
    hp = noise - lowpass_simple(noise, 6500.0)
    decay = 16.0 if open_hat else 65.0
    return hp * np.exp(-t * decay) * 0.35


def mix_at(buf: np.ndarray, sig: np.ndarray, start_sample: int, gain_l: float, gain_r: float) -> None:
    total = buf.shape[0]
    n = len(sig)
    if start_sample >= total:
        return
    end = min(total, start_sample + n)
    seg = sig[: end - start_sample]
    buf[start_sample:end, 0] += seg * gain_l
    buf[start_sample:end, 1] += seg * gain_r
    # Wrap tail seamlessly to start for clean looping
    rem = (start_sample + n) - total
    if rem > 0:
        tail = sig[end - start_sample : end - start_sample + min(rem, total)]
        buf[: len(tail), 0] += tail * gain_l
        buf[: len(tail), 1] += tail * gain_r


def generate_track(
    name: str,
    bpm: float,
    bars: int,
    bass_prog: list[int],
    arp_notes: list[int],
    lead_pattern: list[tuple[int, int, float]],
    drum_mode: str,
    seed: int,
    pad_cutoff: float = 900.0,
) -> None:
    rng = np.random.default_rng(seed)
    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 4.0  # 16th note
    total_steps = bars * 16
    total_samples = int(round(total_steps * step_sec * SR))
    buf = np.zeros((total_samples, 2), dtype=np.float64)

    kick = synth_kick(0.20, 170.0 if drum_mode in ("boss", "combat") else 135.0)
    snare = synth_snare(0.15, rng)
    hat_c = synth_hat(0.04, False, rng)
    hat_o = synth_hat(0.11, True, rng)

    # 1. Pad chords per bar
    for bar in range(bars):
        root = bass_prog[bar % len(bass_prog)]
        bar_start = int(bar * 16 * step_sec * SR)
        bar_dur = 16 * step_sec
        for offset, pan in [(0, 0.5), (7, 0.35), (12, 0.65), (15, 0.5)]:
            pad = synth_note(
                midi_to_hz(root + offset),
                bar_dur * 1.02,
                wave="saw",
                attack=0.18,
                release=0.25,
                cutoff=pad_cutoff,
                detune=0.006,
            )
            mix_at(buf, pad, bar_start, 0.08 * (1.0 - pan * 0.4), 0.08 * (0.6 + pan * 0.4))

    # 2. Driving 16th/8th bassline
    for step in range(total_steps):
        bar = step // 16
        s_in_bar = step % 16
        root = bass_prog[bar % len(bass_prog)]
        pos = int(step * step_sec * SR)

        play_bass = False
        note = root - 12
        dur = step_sec * 1.6
        if drum_mode == "calm":
            play_bass = s_in_bar in (0, 6, 10)
            dur = step_sec * 3.0
        elif drum_mode == "menu":
            play_bass = s_in_bar in (0, 3, 6, 8, 12, 14)
        elif drum_mode == "boss":
            play_bass = True
            if s_in_bar in (3, 7, 11, 15):
                note = root
            dur = step_sec * 0.85
        else:
            play_bass = (step % 2 == 0) or (s_in_bar in (7, 15))
            if s_in_bar in (6, 14):
                note = root
            dur = step_sec * 1.15

        if play_bass:
            b_sig = synth_note(
                midi_to_hz(note),
                dur,
                wave="saw" if drum_mode in ("combat", "boss", "endless") else "sub",
                attack=0.005,
                release=0.04,
                cutoff=1400.0 if drum_mode == "boss" else 900.0,
            )
            gain = 0.24 if drum_mode in ("combat", "boss", "endless") else 0.19
            mix_at(buf, b_sig, pos, gain, gain)

        # 3. Arpeggio texture
        if arp_notes and (drum_mode != "calm" or s_in_bar % 4 == 0):
            if drum_mode in ("combat", "endless", "boss") or (s_in_bar % 2 == 0):
                arp_midi = root + 12 + arp_notes[step % len(arp_notes)]
                a_sig = synth_note(
                    midi_to_hz(arp_midi),
                    step_sec * 0.9,
                    wave="square",
                    attack=0.004,
                    release=0.05,
                    cutoff=2200.0 if drum_mode != "calm" else 1100.0,
                )
                pan = 0.35 if (step % 2 == 0) else 0.65
                ag = 0.08 if drum_mode != "calm" else 0.055
                mix_at(buf, a_sig, pos, ag * pan, ag * (1.0 - pan))

        # 4. Drums
        if drum_mode == "calm":
            if s_in_bar == 0:
                mix_at(buf, kick, pos, 0.35, 0.35)
            if s_in_bar in (4, 12):
                mix_at(buf, hat_c, pos, 0.18, 0.22)
        elif drum_mode == "menu":
            if s_in_bar in (0, 10):
                mix_at(buf, kick, pos, 0.55, 0.55)
            if s_in_bar in (4, 12):
                mix_at(buf, snare, pos, 0.32, 0.32)
            if s_in_bar % 2 == 0:
                mix_at(buf, hat_c, pos, 0.20, 0.24)
        elif drum_mode == "boss":
            if s_in_bar in (0, 3, 6, 8, 10, 14):
                mix_at(buf, kick, pos, 0.72, 0.72)
            if s_in_bar in (4, 12):
                mix_at(buf, snare, pos, 0.60, 0.60)
            mix_at(buf, hat_o if s_in_bar % 4 == 2 else hat_c, pos, 0.28, 0.24)
        else:  # combat / endless
            if s_in_bar in (0, 6, 8, 14):
                mix_at(buf, kick, pos, 0.66, 0.66)
            if s_in_bar in (4, 12):
                mix_at(buf, snare, pos, 0.52, 0.52)
            if s_in_bar % 2 == 0:
                mix_at(buf, hat_o if s_in_bar == 14 else hat_c, pos, 0.26, 0.22)

    # 5. Lead melody
    for step_idx, midi_note, dur_steps in lead_pattern:
        if step_idx >= total_steps:
            continue
        pos = int(step_idx * step_sec * SR)
        l_sig = synth_note(
            midi_to_hz(midi_note),
            dur_steps * step_sec,
            wave="saw",
            attack=0.012,
            release=0.08,
            cutoff=3200.0 if drum_mode != "calm" else 1600.0,
            detune=0.005,
        )
        mix_at(buf, l_sig, pos, 0.16, 0.19)

    # Soft master limiter & normalize to -2 dB
    peak = np.max(np.abs(buf))
    if peak > 0:
        buf = np.tanh(buf / peak * 1.25) * 0.78

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{name}.ogg"
    sf.write(str(out_path), buf.astype(np.float32), SR, format="OGG", subtype="VORBIS")
    print(f"Generated {out_path.relative_to(ROOT)} ({total_samples / SR:.1f}s)")


def main() -> None:
    # Menu: Dark heroic tactical synth (D minor, 112 BPM, 8 bars)
    generate_track(
        "menu",
        bpm=112.0,
        bars=8,
        bass_prog=[50, 50, 46, 48, 50, 50, 45, 48],
        arp_notes=[0, 3, 7, 10, 7, 3, 0, 7],
        lead_pattern=[
            (0, 62, 6), (6, 65, 4), (10, 69, 6),
            (16, 67, 6), (22, 65, 4), (26, 62, 6),
            (32, 70, 6), (38, 69, 4), (42, 65, 6),
            (48, 67, 8), (56, 69, 8),
            (64, 74, 6), (70, 72, 4), (74, 69, 6),
            (80, 70, 6), (86, 69, 4), (90, 65, 6),
            (96, 64, 6), (102, 67, 4), (106, 69, 6),
            (112, 62, 14),
        ],
        drum_mode="menu",
        seed=101,
        pad_cutoff=850.0,
    )

    # Calm exploration: Tense covert pulse (E minor, 100 BPM, 8 bars)
    generate_track(
        "calm",
        bpm=100.0,
        bars=8,
        bass_prog=[40, 40, 43, 42, 40, 40, 45, 47],
        arp_notes=[0, 7, 12, 15],
        lead_pattern=[
            (4, 64, 8), (20, 67, 8), (36, 66, 8), (52, 62, 8),
            (68, 71, 8), (84, 69, 8), (100, 67, 8), (116, 64, 10),
        ],
        drum_mode="calm",
        seed=202,
        pad_cutoff=650.0,
    )

    # Combat: High-energy tactical firefight (E minor, 132 BPM, 8 bars)
    generate_track(
        "combat",
        bpm=132.0,
        bars=8,
        bass_prog=[40, 40, 43, 45, 40, 40, 47, 45],
        arp_notes=[0, 3, 7, 12, 7, 3, 10, 7],
        lead_pattern=[
            (0, 64, 3), (4, 67, 3), (8, 71, 4), (12, 72, 4),
            (16, 71, 3), (20, 67, 3), (24, 64, 6),
            (32, 67, 3), (36, 71, 3), (40, 74, 4), (44, 72, 4),
            (48, 71, 6), (56, 69, 6),
            (64, 76, 4), (68, 74, 4), (72, 71, 4), (76, 72, 4),
            (80, 74, 6), (88, 71, 6),
            (96, 69, 4), (100, 71, 4), (104, 67, 4), (108, 66, 4),
            (112, 64, 12),
        ],
        drum_mode="combat",
        seed=303,
        pad_cutoff=1200.0,
    )

    # Boss: Relentless heavy industrial boss theme (C# minor, 144 BPM, 8 bars)
    generate_track(
        "boss",
        bpm=144.0,
        bars=8,
        bass_prog=[37, 37, 38, 37, 40, 42, 44, 37],
        arp_notes=[0, 1, 7, 12, 13, 7, 1, 0],
        lead_pattern=[
            (0, 61, 4), (4, 62, 4), (8, 68, 6), (14, 67, 2),
            (16, 68, 4), (20, 64, 4), (24, 61, 8),
            (32, 68, 4), (36, 70, 4), (40, 73, 6), (46, 72, 2),
            (48, 73, 8), (56, 68, 8),
            (64, 76, 4), (68, 75, 4), (72, 73, 4), (76, 70, 4),
            (80, 73, 6), (88, 68, 6),
            (96, 67, 4), (100, 68, 4), (104, 64, 4), (108, 62, 4),
            (112, 61, 14),
        ],
        drum_mode="boss",
        seed=404,
        pad_cutoff=1500.0,
    )

    # Endless: Relentless arcade synth-rock (F minor, 138 BPM, 8 bars)
    generate_track(
        "endless",
        bpm=138.0,
        bars=8,
        bass_prog=[41, 41, 44, 46, 41, 41, 48, 46],
        arp_notes=[0, 3, 7, 10, 12, 10, 7, 3],
        lead_pattern=[
            (0, 65, 3), (3, 68, 3), (6, 72, 4), (10, 75, 6),
            (16, 72, 3), (19, 70, 3), (22, 68, 4), (26, 65, 6),
            (32, 70, 4), (36, 72, 4), (40, 75, 4), (44, 77, 4),
            (48, 75, 6), (56, 72, 6),
            (64, 77, 4), (68, 75, 4), (72, 72, 4), (76, 70, 4),
            (80, 72, 6), (88, 68, 6),
            (96, 70, 4), (100, 68, 4), (104, 65, 4), (108, 63, 4),
            (112, 65, 14),
        ],
        drum_mode="combat",
        seed=505,
        pad_cutoff=1300.0,
    )


if __name__ == "__main__":
    main()
