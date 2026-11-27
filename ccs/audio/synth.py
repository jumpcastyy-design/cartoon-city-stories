"""Música e efeitos sonoros 100% sintetizados pelo próprio sistema (sem direitos de terceiros).

Tudo é determinístico (seed fixa) e guardado em cache.
"""
import zlib

import numpy as np

from ..config import CACHE_DIR, SAMPLE_RATE as SR
from .tts import read_wav, write_wav

MUSIC_DIR = CACHE_DIR / "music"
MUSIC_DIR.mkdir(parents=True, exist_ok=True)

NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}


def hz(name, octave):
    return 440.0 * 2 ** ((NOTE[name] + 12 * (octave + 1) - 69) / 12)


def chord(root, quality, octave=3):
    iv = {"m": [0, 3, 7], "M": [0, 4, 7], "m7": [0, 3, 7, 10], "M7": [0, 4, 7, 11], "sus": [0, 5, 7],
          "dim": [0, 3, 6]}[quality]
    base = NOTE[root] + 12 * (octave + 1)
    return [440.0 * 2 ** ((base + i - 69) / 12) for i in iv]


def t_axis(dur):
    return np.arange(int(dur * SR)) / SR


def adsr(n, a=0.01, d=0.1, s=0.7, r=0.2):
    env = np.ones(n) * s
    A, D, R = int(a * SR), int(d * SR), int(r * SR)
    A, D, R = min(A, n), min(D, max(0, n - A)), min(R, n)
    env[:A] = np.linspace(0, 1, A, endpoint=False) if A else env[:A]
    env[A:A + D] = np.linspace(1, s, D, endpoint=False) if D else env[A:A + D]
    if R:
        env[-R:] *= np.linspace(1, 0, R)
    return env


def fft_filter(x, lo=None, hi=None):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = np.ones_like(f)
    if lo:
        m *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4)
    if hi:
        m *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * m, len(x))


def reverb(x, size=1.6, mix=0.25, seed=1):
    rng = np.random.default_rng(seed)
    n = int(size * SR)
    ir = rng.standard_normal(n) * np.exp(-np.linspace(0, 7, n))
    ir = fft_filter(ir, hi=6000)
    ir /= np.abs(ir).sum() ** 0.5 * 6
    L = len(x) + n
    y = np.fft.irfft(np.fft.rfft(x, L) * np.fft.rfft(ir, L), L)[:len(x)]
    return x * (1 - mix) + y * mix


# ------------------------------------------------------------------ instrumentos
def pluck(f, dur, bright=1.0):
    t = t_axis(dur)
    y = np.zeros_like(t)
    for k in range(1, 9):
        y += (1 / k ** 1.2) * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (2.5 + k * 1.4 / bright))
    return y * adsr(len(t), 0.003, 0.05, 1.0, 0.05)


def piano(f, dur):
    t = t_axis(dur)
    y = np.zeros_like(t)
    for k, a in enumerate([1, 0.5, 0.28, 0.15, 0.08], 1):
        y += a * np.sin(2 * np.pi * f * k * t * (1 + 0.0004 * k * k)) * np.exp(-t * (1.6 + k * 0.7))
    return y * adsr(len(t), 0.004, 0.1, 1.0, 0.15)


def pad(freqs, dur, bright=0.5):
    t = t_axis(dur)
    y = np.zeros_like(t)
    for f in freqs:
        for det in (-0.25, 0.0, 0.27):
            ff = f * 2 ** (det / 12)
            for k in range(1, 5):
                y += (bright ** (k - 1)) / k * np.sin(2 * np.pi * ff * k * t + det * 3)
    y /= max(1, len(freqs) * 3)
    return y * adsr(len(t), min(0.8, dur / 3), 0.2, 0.9, min(0.9, dur / 3))


def bass(f, dur):
    t = t_axis(dur)
    y = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)
    return y * adsr(len(t), 0.01, 0.15, 0.6, 0.08)


def kick(dur=0.35):
    t = t_axis(dur)
    f = 50 + 90 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def hat(dur=0.08, seed=0):
    rng = np.random.default_rng(seed)
    t = t_axis(dur)
    return fft_filter(rng.standard_normal(len(t)), lo=6000) * np.exp(-t * 60) * 0.5


def place(buf, x, start):
    i = int(start * SR)
    if i >= len(buf):
        return
    n = min(len(x), len(buf) - i)
    buf[i:i + n] += x[:n]


# ------------------------------------------------------------------ faixas
TRACKS = {
    #          bpm  progressão                                              estilo
    "mystery": (68, [("A", "m"), ("F", "M"), ("D", "m"), ("E", "M")], "mystery"),
    "tension": (88, [("D", "m"), ("D", "m"), ("A#", "M"), ("A", "M")], "tension"),
    "warm":    (84, [("C", "M"), ("G", "M"), ("A", "m"), ("F", "M")], "warm"),
    "city":    (100, [("F", "M7"), ("A", "m"), ("A#", "M"), ("C", "M")], "city"),
    "funny":   (118, [("C", "M"), ("F", "M"), ("G", "M"), ("C", "M")], "funny"),
    "sad":     (64, [("A", "m"), ("F", "M"), ("C", "M"), ("G", "M")], "sad"),
    "hope":    (76, [("F", "M"), ("C", "M"), ("G", "M"), ("A", "m")], "hope"),
}


def render_track(name):
    """Renderiza um loop (4 acordes × 2 compassos) e guarda em cache."""
    p = MUSIC_DIR / f"{name}_v2.wav"
    if p.exists():
        return read_wav(p)
    bpm, prog, style = TRACKS[name]
    beat = 60 / bpm
    bar = beat * 4
    dur = bar * 2 * len(prog)
    buf = np.zeros(int(dur * SR) + SR)
    rng = np.random.default_rng(zlib.crc32(name.encode()) % 1000)
    for ci, (root, q) in enumerate(prog):
        t0 = ci * bar * 2
        notes = chord(root, q, 3)
        hi = chord(root, q, 4)
        if style in ("mystery", "tension", "sad", "hope", "warm"):
            place(buf, pad(notes, bar * 2 + 0.6, 0.35 if style != "warm" else 0.5) * 0.28, t0)
        if style == "mystery":
            for k in range(8):
                if rng.random() < 0.75:
                    place(buf, pluck(hi[k % len(hi)] * (2 if k % 4 == 3 else 1), 1.6) * 0.16, t0 + k * beat)
            place(buf, bass(notes[0] / 2, bar * 2) * 0.22, t0)
        elif style == "tension":
            for k in range(16):
                place(buf, bass(notes[0] / 2, beat * 0.45) * (0.28 if k % 2 == 0 else 0.16), t0 + k * beat / 2)
            if ci % 2 == 1:
                place(buf, pluck(hi[0] * 2 ** (1 / 12) * 2, 2.0, 0.6) * 0.07, t0 + bar)
        elif style == "warm":
            for k in range(16):
                strum = sum(pluck(f, 0.9) for f in hi) / len(hi)
                place(buf, strum * (0.2 if k % 2 == 0 else 0.11), t0 + k * beat / 2)
            place(buf, bass(notes[0] / 2, bar * 2) * 0.2, t0)
        elif style == "city":
            for k in range(8):
                place(buf, kick() * 0.22, t0 + k * beat)
                place(buf, hat(seed=k) * 0.18, t0 + k * beat + beat / 2)
                place(buf, bass(notes[k % 2 * 2] / 2, beat * 0.8) * 0.24, t0 + k * beat)
            for k in range(16):
                if rng.random() < 0.5:
                    place(buf, pluck(hi[rng.integers(0, len(hi))] * 2, 0.5) * 0.09, t0 + k * beat / 2)
            place(buf, pad(notes, bar * 2 + 0.4, 0.3) * 0.12, t0)
        elif style == "funny":
            for k in range(16):
                f = (hi + [hi[0] * 2])[k % 4]
                place(buf, pluck(f, 0.25, 2.0) * 0.18, t0 + k * beat / 2)
                if k % 2 == 0:
                    place(buf, bass(notes[0] / 2 * (1.5 if k % 4 == 2 else 1), beat * 0.35) * 0.22, t0 + k * beat / 2)
        elif style in ("sad", "hope"):
            for k in range(8):
                place(buf, piano(hi[(k * 2) % len(hi)], 2.0) * 0.16, t0 + k * beat)
            place(buf, bass(notes[0] / 2, bar * 2) * 0.14, t0)
    buf = buf[:int(dur * SR)]
    buf = reverb(buf, 2.2, 0.3, seed=3)
    buf /= max(1e-6, np.abs(buf).max()) / 0.8
    # crossfade do fim para o início (loop sem clique)
    xf = int(0.5 * SR)
    buf[:xf] = buf[:xf] * np.linspace(0, 1, xf) + buf[-xf:] * np.linspace(1, 0, xf)
    buf = buf[:-xf]
    write_wav(p, buf)
    return buf


def music_bed(segments, total):
    """segments: [(t_start, t_end, track)] → faixa contínua com crossfades."""
    out = np.zeros(int(total * SR) + 1)
    xf = int(1.2 * SR)
    for i, (a, b, name) in enumerate(segments):
        loop = render_track(name)
        a_i, b_i = int(a * SR), min(len(out), int(b * SR) + (xf if i + 1 < len(segments) else 0))
        n = b_i - a_i
        if n <= 0:
            continue
        reps = int(np.ceil(n / len(loop))) + 1
        seg = np.tile(loop, reps)[:n].copy()
        if i > 0:
            seg[:xf] *= np.linspace(0, 1, min(xf, n))[:len(seg[:xf])]
        if i + 1 < len(segments):
            k = min(xf, n)
            seg[-k:] *= np.linspace(1, 0, k)
        out[a_i:b_i] += seg
    fi = int(0.6 * SR)
    out[:fi] *= np.linspace(0, 1, fi)
    fo = int(2.0 * SR)
    out[-fo:] *= np.linspace(1, 0, fo)
    return out


# ------------------------------------------------------------------ efeitos sonoros
def _noise(dur, seed=0):
    return np.random.default_rng(seed).standard_normal(int(dur * SR))


def sfx(name, dur_hint=2.0):
    t = None
    if name == "impact":
        t = t_axis(1.8)
        f = 40 + 80 * np.exp(-t * 8)
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
        y += fft_filter(_noise(1.8, 1), hi=900) * np.exp(-t * 10) * 0.6
        return reverb(y, 2.0, 0.35) * 0.9
    if name == "whoosh":
        t = t_axis(0.5)
        n = _noise(0.5, 2)
        y = fft_filter(n, lo=500, hi=5000) * np.sin(np.pi * t / 0.5) ** 2
        return y * 0.35
    if name == "bus_leave":
        t = t_axis(3.0)
        y = fft_filter(_noise(3.0, 3), hi=220) * 1.5 + 0.3 * np.sin(2 * np.pi * (60 + 15 * t) * t)
        y += fft_filter(_noise(3.0, 4), lo=3000) * 0.08 * np.exp(-t * 3)
        return y * np.linspace(1, 0, len(t)) ** 1.5 * 0.5
    if name == "keys":
        out = np.zeros(int(0.9 * SR))
        rng = np.random.default_rng(5)
        for k in range(7):
            tt = t_axis(0.25)
            f = rng.uniform(3000, 6500)
            ping = sum(np.sin(2 * np.pi * f * m * tt) / m for m in (1, 2.76, 5.4)) * np.exp(-tt * 28)
            place(out, ping * 0.12, rng.uniform(0, 0.6))
        return out
    if name == "paper":
        t = t_axis(0.7)
        y = fft_filter(_noise(0.7, 6), lo=1500, hi=8000) * (np.abs(np.sin(t * 40)) ** 6) * np.sin(np.pi * t / 0.7)
        return y * 0.5
    if name in ("city", "crowd"):
        d = max(2.0, dur_hint)
        t = t_axis(d)
        y = fft_filter(_noise(d, 7), hi=600 if name == "city" else 1200, lo=80) * 0.4
        y *= 0.7 + 0.3 * np.sin(2 * np.pi * 0.2 * t)
        if name == "city":
            y += 0.05 * np.sin(2 * np.pi * 95 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.13 * t))
        return y * np.minimum(1, np.minimum(t / 0.6, (d - t) / 0.6)) * 0.45
    if name == "boing":
        t = t_axis(0.7)
        f = 180 + 300 * np.exp(-t * 4) + 25 * np.sin(2 * np.pi * 14 * t)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4) * 0.4
    if name == "birds":
        out = np.zeros(int(2.6 * SR))
        rng = np.random.default_rng(8)
        for k in range(6):
            tt = t_axis(0.12)
            f0 = rng.uniform(2600, 4200)
            f = f0 + 900 * np.sin(np.pi * tt / 0.12)
            place(out, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / 0.12) * 0.08, rng.uniform(0, 2.3))
        return out
    if name == "wind":
        d = max(2.0, dur_hint)
        t = t_axis(d)
        y = fft_filter(_noise(d, 9), lo=150, hi=900) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.25 * t + 1))
        return y * np.minimum(1, np.minimum(t / 0.8, (d - t) / 0.8)) * 0.35
    if name in ("sting", "low_sting"):
        d = 2.2
        t = t_axis(d)
        base = 220 if name == "sting" else 73
        y = sum(np.sin(2 * np.pi * base * r * t + r) for r in (1, 2 ** (1 / 12), 1.5, 2 ** (6 / 12)))
        y *= np.exp(-t * 1.6) * (1 - np.exp(-t * 60))
        return reverb(y * 0.16, 2.0, 0.4)
    if name == "footsteps":
        out = np.zeros(int(max(1.5, min(dur_hint, 3)) * SR))
        for k in range(int(len(out) / SR / 0.45)):
            tt = t_axis(0.12)
            step = fft_filter(_noise(0.12, 10 + k), hi=700) * np.exp(-tt * 40)
            place(out, step * 0.5, k * 0.45)
        return out
    if name == "unlock":
        out = np.zeros(int(0.8 * SR))
        for k, d in enumerate((0.0, 0.35)):
            tt = t_axis(0.08)
            click = fft_filter(_noise(0.08, 20 + k), lo=1500) * np.exp(-tt * 70)
            place(out, click * 0.6, d)
        return out
    if name == "door_creak":
        t = t_axis(1.6)
        f = 320 + 120 * np.sin(2 * np.pi * 0.7 * t) + 40 * np.sin(2 * np.pi * 9 * t)
        ph = np.cumsum(f) / SR
        y = np.sign(np.sin(2 * np.pi * ph)) * 0.5 + np.sin(4 * np.pi * ph) * 0.3
        y = fft_filter(y, lo=300, hi=2500) * np.sin(np.pi * t / 1.6) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * t))
        return reverb(y * 0.18, 1.2, 0.3)
    if name == "room_tone":
        d = max(2.0, dur_hint)
        return fft_filter(_noise(d, 11), hi=300) * 0.05
    if name == "riser":
        t = t_axis(2.2)
        f = 200 * 2 ** (t * 1.6)
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.15 + fft_filter(_noise(2.2, 12), lo=1000) * 0.12
        return y * (t / 2.2) ** 2
    if name == "heartbeat":
        out = np.zeros(int(2.4 * SR))
        for k in range(2):
            for d, a in ((0, 1.0), (0.24, 0.7)):
                tt = t_axis(0.25)
                th = np.sin(2 * np.pi * 50 * tt) * np.exp(-tt * 18)
                place(out, th * a * 0.8, k * 1.0 + d)
        return out
    if name == "knock":
        out = np.zeros(int(1.2 * SR))
        for k in range(3):
            tt = t_axis(0.18)
            kn = (np.sin(2 * np.pi * 180 * tt) + fft_filter(_noise(0.18, 30 + k), hi=1500)) * np.exp(-tt * 35)
            place(out, kn * 0.5, k * 0.22)
        return reverb(out, 0.6, 0.2)
    if name == "owl":
        out = np.zeros(int(2.0 * SR))
        for d in (0.0, 0.55):
            tt = t_axis(0.45)
            f = 380 + 30 * np.sin(np.pi * tt / 0.45)
            place(out, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / 0.45) * 0.18, d)
        return reverb(out, 1.5, 0.35)
    if name == "pop":
        tt = t_axis(0.15)
        f = 600 + 900 * np.exp(-tt * 40)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 30) * 0.35
    if name in ("ding", "cash"):
        tt = t_axis(1.5)
        y = sum(np.sin(2 * np.pi * 1320 * r * tt) / (i + 1) for i, r in enumerate((1, 2.76, 5.4))) * np.exp(-tt * 3)
        return y * 0.2
    if name == "phone_buzz":
        out = np.zeros(int(1.4 * SR))
        for d in (0, 0.6):
            tt = t_axis(0.4)
            place(out, np.sign(np.sin(2 * np.pi * 150 * tt)) * 0.12, d)
        return fft_filter(out, hi=1200)
    if name == "rain":
        d = max(2.0, dur_hint)
        return fft_filter(_noise(d, 13), lo=2000) * 0.15
    if name == "clock_tick":
        out = np.zeros(int(max(2.0, dur_hint) * SR))
        for k in range(int(len(out) / SR)):
            tt = t_axis(0.05)
            place(out, fft_filter(_noise(0.05, 40 + k), lo=2000) * np.exp(-tt * 90) * 0.5, k * 1.0)
        return out
    if name == "laugh_kid":
        return sfx("pop") * 0.6
    return np.zeros(int(0.2 * SR))
