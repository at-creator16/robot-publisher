"""Procedural, original chiptune bed + 8-bit SFX (no samples, no licensing issues)."""
import numpy as np

SR = 44100


def _note(n):  # MIDI -> Hz
    return 440.0 * 2 ** ((n - 69) / 12)


def _pulse(f, dur, duty=0.25, vol=1.0):
    t = np.arange(int(dur * SR)) / SR
    w = np.where((t * f) % 1.0 < duty, 1.0, -1.0)
    env = np.minimum(1, t / 0.005) * np.exp(-t * 6)
    return (w * env * vol).astype(np.float32)


def _tri(f, dur, vol=1.0):
    t = np.arange(int(dur * SR)) / SR
    w = 2 * np.abs(2 * ((t * f) % 1.0) - 1) - 1
    env = np.minimum(1, t / 0.005) * np.minimum(1, (dur - t) / 0.02)
    return (w * env * vol).astype(np.float32)


def _noise(dur, vol=1.0, decay=40, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(int(dur * SR)) / SR
    return (rng.uniform(-1, 1, len(t)) * np.exp(-t * decay) * vol).astype(np.float32)


def _add(buf, sig, at):
    i = int(at * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i]


def chiptune(duration, bpm=112, seed=1):
    """Upbeat loop: arpeggiated pulse lead, triangle bass, noise drums."""
    buf = np.zeros(int(duration * SR) + SR, np.float32)
    beat = 60 / bpm
    step = beat / 4
    # i - vi - IV - V style in C major, voiced as roots
    # seed picks the key, the progression and the melody, so every episode gets its own bed
    rng = np.random.default_rng(seed)
    key = int(rng.integers(-3, 4))
    progs = [
        [(60, [0, 4, 7]), (57, [0, 3, 7]), (53, [0, 4, 7]), (55, [0, 4, 7])],   # I vi IV V
        [(60, [0, 4, 7]), (55, [0, 4, 7]), (57, [0, 3, 7]), (53, [0, 4, 7])],   # I V vi IV
        [(57, [0, 3, 7]), (53, [0, 4, 7]), (60, [0, 4, 7]), (55, [0, 4, 7])],   # vi IV I V
        [(60, [0, 4, 7]), (53, [0, 4, 7]), (55, [0, 4, 7]), (53, [0, 4, 7])],   # I IV V IV
    ]
    prog = [(r + key, c) for r, c in progs[int(rng.integers(len(progs)))]]
    scale = [0, 2, 4, 7, 9]
    melody = [int(rng.choice(scale)) if rng.random() > 0.15 else -1 for _ in range(16)]
    bar = 0; t = 0.0
    while t < duration:
        root, chord = prog[bar % 4]
        for s in range(16):
            ts = t + s * step
            # arp
            n = root + 12 + chord[s % 3] + (12 if s % 6 == 5 else 0)
            _add(buf, _pulse(_note(n), step * 0.9, 0.125, 0.10), ts)
            # bass on 8ths
            if s % 2 == 0:
                bn = root - 12 + (7 if s % 8 == 4 else 0)
                _add(buf, _tri(_note(bn), step * 1.8, 0.22), ts)
            # drums
            if s % 4 == 0:
                _add(buf, _tri(_note(36) * np.exp(-0.0), 0.08, 0.35) * np.linspace(1, 0, int(0.08 * SR)).astype(np.float32), ts)
            if s % 8 == 4:
                _add(buf, _noise(0.12, 0.18, 22, seed + s), ts)
            if s % 2 == 1:
                _add(buf, _noise(0.03, 0.05, 120, seed + s + 99), ts)
        # light lead melody every other bar pair
        if (bar // 2) % 2 == 1:
            for i in range(8):
                m = melody[(bar * 8 + i) % len(melody)]
                if m >= 0:
                    _add(buf, _pulse(_note(root + 24 + m) if m < 12 else _note(72 + m), beat / 2 * 0.95, 0.5, 0.05), t + i * beat / 2)
        bar += 1; t += 16 * step
    buf = buf[: int(duration * SR)]
    fade = int(1.5 * SR)
    buf[-fade:] *= np.linspace(1, 0, fade)
    return buf / (np.max(np.abs(buf)) + 1e-9)


def sfx_blip(up=True):
    seq = [72, 76, 79, 84] if up else [84, 79, 76, 72]
    return np.concatenate([_pulse(_note(n), 0.035, 0.5, 0.5) for n in seq])


def sfx_ding():
    t = np.arange(int(1.2 * SR)) / SR
    s = (np.sin(2 * np.pi * 1568 * t) * 0.6 + np.sin(2 * np.pi * 3136 * t) * 0.25) * np.exp(-t * 4)
    return np.sign(s) * np.abs(s) ** 0.8 * 0.5  # slightly crunchy


def sfx_whoosh(dur=0.25):
    n = _noise(dur, 0.3, 8, 7)
    return n * np.linspace(0, 1, len(n)) ** 0.5
