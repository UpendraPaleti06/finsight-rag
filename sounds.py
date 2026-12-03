# sounds.py - bull and bear sound effects, made with maths (no recordings, so no copyright issues).
#   Bull: galloping hooves, a snort, then a deep bellow whose pitch RISES (an upward trend).
#   Bear: a rough, rumbling growl whose pitch FALLS (a downward trend), with heavy footsteps.
import io
import wave

import numpy as np

RATE = 22050          # samples per second
BULL_LENGTH, BEAR_LENGTH = 7.0, 8.0   # seconds, the same as the animations


def _lowpass(signal, cutoff):
    """Keep only sounds below `cutoff` Hz (makes noise sound like breath instead of hiss)."""
    spectrum = np.fft.rfft(signal)
    freqs = np.fft.rfftfreq(len(signal), 1 / RATE)
    spectrum[freqs > cutoff] = 0
    return np.fft.irfft(spectrum, len(signal))


def _envelope(n, attack, release):
    """Fade in over `attack` seconds and out over `release` seconds."""
    env = np.ones(n)
    a, r = int(attack * RATE), int(release * RATE)
    env[:a] = np.linspace(0, 1, a)
    env[-r:] = np.linspace(1, 0, r)
    return env


def _voice(duration, start_hz, end_hz, roughness, rng):
    """A deep animal voice: a buzzy tone sliding from start_hz to end_hz, made rough by wobbling its loudness."""
    t = np.arange(int(duration * RATE)) / RATE
    pitch = np.linspace(start_hz, end_hz, len(t)) * (1 + 0.03 * np.sin(2 * np.pi * 5 * t))   # slow vibrato
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    tone = sum(np.sin(k * phase) / k for k in range(1, 12))                                   # rich, buzzy
    wobble = 0.6 + 0.4 * np.sin(2 * np.pi * roughness * t + rng.uniform(0, 6))               # growly texture
    breath = _lowpass(rng.normal(0, 1, len(t)), 900) * 0.6
    return (tone * wobble + breath) * _envelope(len(t), 0.08, 0.25)


def _thumps(times, pitch, rng, length):
    """Heavy footsteps or hooves: short low 'thud' sounds at the given times."""
    out = np.zeros(int(length * RATE))
    t = np.arange(int(0.12 * RATE)) / RATE
    thud = np.sin(2 * np.pi * pitch * t) * np.exp(-t * 35) + _lowpass(rng.normal(0, 1, len(t)), 400) * np.exp(-t * 60)
    for when in times:
        i = int(when * RATE)
        out[i:i + len(thud)] += thud[: len(out) - i]
    return out


def _to_wav(signal):
    signal = signal / (np.abs(signal).max() + 1e-9) * 0.85
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((signal * 32767).astype(np.int16).tobytes())
    return buffer.getvalue()


def bull():
    rng = np.random.default_rng(7)
    total = np.zeros(int(BULL_LENGTH * RATE))
    gallop = [s + d for s in np.arange(0.0, BULL_LENGTH - 0.3, 0.42) for d in (0, 0.1, 0.2)]   # da-da-dum, da-da-dum
    total += _thumps(gallop, 80, rng, BULL_LENGTH) * 0.9
    snort = _lowpass(rng.normal(0, 1, int(0.3 * RATE)), 1500) * _envelope(int(0.3 * RATE), 0.02, 0.2)
    total[int(0.1 * RATE): int(0.1 * RATE) + len(snort)] += snort * 0.8
    for when, low, high in ((0.7, 95, 130), (3.0, 105, 150), (5.2, 115, 170)):   # three bellows, each higher: up we go
        bellow = _voice(1.6, low, high, roughness=22, rng=rng)
        total[int(when * RATE): int(when * RATE) + len(bellow)] += bellow * 0.7
    return _to_wav(total * _envelope(len(total), 0.01, 0.3))


def bear():
    rng = np.random.default_rng(11)
    total = np.zeros(int(BEAR_LENGTH * RATE))
    total += _thumps(np.arange(0.05, BEAR_LENGTH - 0.3, 0.7), 55, rng, BEAR_LENGTH) * 0.9   # slow, heavy steps
    growl = _voice(7.2, 85, 40, roughness=31, rng=rng)                               # long falling growl: down we go
    total[int(0.15 * RATE): int(0.15 * RATE) + len(growl)] += growl
    return _to_wav(total * _envelope(len(total), 0.01, 0.3))


if __name__ == "__main__":
    for name, make in (("bull", bull), ("bear", bear)):
        data = make()
        with open(f"{name}.wav", "wb") as f:   # saved in the current folder, so you can listen to it
            f.write(data)
        print(name, len(data), "bytes")
