"""Generic, non-identity isolated word source. No external audio, file sink or playback."""
import json
from pathlib import Path
import numpy as np
from scipy.signal import lfilter
from scale_replay import flow

P = json.loads(Path(__file__).with_name("utter_weights.json").read_text())
FS = P["sample_rate"]


def coefficients(frequency, bandwidth):
    if not 0 < frequency < FS/2 or not 0 < bandwidth < FS/2:
        raise ValueError("invalid pole specification")
    radius = np.exp(-np.pi*bandwidth/FS)
    return np.array([1., -2*radius*np.cos(2*np.pi*frequency/FS), radius**2])


def resonator(x, f, bw):
    a = coefficients(f, bw)
    return lfilter([a.sum()], a, x)


def gate(length, linear=False):
    high, low, clock, steps = P["gate"]
    u = np.linspace(0., 1., length)
    if linear:
        return u
    directions = np.array([high, low])[None, None, :]
    drive = np.broadcast_to(directions, (1, steps, 2))
    b = flow(drive, np.full_like(drive, clock))[0]
    curve = np.r_[0, b[:, 0]-b[:, 1]]
    if not np.all(np.diff(curve) > 0):
        raise ArithmeticError("gate no longer increasing")
    v = np.interp(u, np.linspace(0., 1., steps+1), curve/curve[-1])
    return .5*(v + 1.-v[::-1])


def harmonic(t, base):
    """Finite phase sum with continuous pitch, no stored excitation."""
    f = base*(1+.06*np.sin(np.pi*t)-.11*t)
    phase = np.cumsum(f) * (2*np.pi/FS)
    k = np.arange(1, int(.455*FS/(1.06*base))+1)
    return np.sin(phase[:, None]*k) @ (k.astype(float)**(-P["tilt"]))


def norm(x):
    return x/np.sqrt(np.mean(x*x)+1.e-24)


def render(digit, base, tempo, *, linear=False):
    if type(digit) is not int or not 0 <= digit <= 9:
        raise ValueError("digit must be an integer 0..9")
    if not 80 <= base <= 240 or not .65 <= tempo <= 1.5:
        raise ValueError("controls outside the isolated-word profile")
    word = P["words"][digit]
    boundaries = np.rint(np.cumsum([0, *(s[1] for s in word)]) * (FS/1000/tempo)).astype(int)
    n = boundaries[-1]
    envelope = np.zeros((len(word), n))
    for i in range(len(word)):
        envelope[i, boundaries[i]:boundaries[i+1]] = 1.
    for i, cut in enumerate(boundaries[1:-1]):
        half = min(round(P["transition_ms"]*.0005*FS),
                   (cut-boundaries[i])//2, (boundaries[i+2]-cut)//2)
        v = gate(2*half, linear)
        envelope[i, cut-half:cut+half] = 1-v
        envelope[i+1, cut-half:cut+half] = v
    if np.max(abs(envelope.sum(0)-1)) > 1.e-12 or envelope.min() < -1.e-12:
        raise ArithmeticError("invalid transition partition")
    carrier = harmonic(np.linspace(0., 1., n), base)
    # Use the same unlabelled noise stream for every word. No identity input.
    noise = np.random.default_rng(2407).standard_normal(n)
    out = np.zeros(n)
    for ramp, (seg, _, level) in zip(envelope, word, strict=True):
        tract, periodic, turbulent, amp = P["mix"][seg]
        x = norm(resonator(noise, *P["turbulence"][turbulent]))*amp
        if periodic:
            y = carrier
            for f, bw in zip(*P["tracts"][tract], strict=True):
                y = resonator(y, f, bw)
            x += periodic*norm(y)
        out += ramp * (10**(level/20)) * x
    edge = np.sin(np.linspace(0., np.pi/2, 40))**2
    out[:40] *= edge
    out[-40:] *= edge[::-1]
    out -= out.mean()
    if not np.isfinite(out).all() or np.max(abs(out)) < 1.e-8:
        raise ArithmeticError("invalid output")
    return out*(P["peak"]/np.max(abs(out)))
