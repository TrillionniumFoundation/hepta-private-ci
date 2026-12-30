"""Continuous synthetic source. No recording, cached speech or ASR parameters."""
import numpy as np
from modal_voice import source as src

Q = src.Q
RATE = src.RATE
# Added targets in the same units as the spelling source. Ordered IDs extend it.
EXTRA = {
    'ER': (480,1360,1650,825, 10,1370, 830),
    'UH': (420,1040,2240,865, 14,1120, 750),
    'NG': (265,1750,2200,420,  6,1720, 730),
    'DH': (345,1510,2380,330,135,3240,1980),
    'DX': (335,1630,2450,385, 60,2710,1500),
}
PHONES = {**src.PHONES, **EXTRA}
NAMES = tuple(PHONES)
TARGET = np.rint(np.array(list(PHONES.values())) * Q / src.SCALE).astype(int)
SIL = NAMES.index('sil')
ATTACK = (5, 12, 26, 48)


def path(words, lerp, *, smooth=True, stress=True, rate=1.):
    """Joint one-millisecond plan. Word boundaries do not reset the tract."""
    plan = [(SIL, 100, 0, 1)]
    for i, word in enumerate(words):
        for j, (p, ms, accent, glide) in enumerate(word):
            # Lengthen the last syllable. Anticipate a tightly linked next word.
            length = 1.
            if i == len(words)-1 and p != SIL and j >= len(word)-3:
                length = 1.12
            elif i < len(words)-1 and j == len(word)-1:
                length = .96
            plan.append((p, max(5, round(ms*length/rate)), accent if stress else 1, glide))
    plan.append((SIL, 180, 0, 1))
    lengths = [b for a, b, c, d in plan]
    targets = np.array([(*TARGET[p], round(a*Q/3)) for p, ms, a, g in plan])
    q = np.repeat(targets, lengths, axis=0)
    calls = 0
    if smooth:
        for j, center in enumerate(np.cumsum(lengths)[:-1]):
            a, b = targets[j].copy(), targets[j+1].copy()
            k = ATTACK[plan[j+1][3]]
            if plan[j][0] == SIL or plan[j+1][0] == SIL:
                k = min(k, 9)
                dst, source = (a, b) if plan[j][0] == SIL else (b, a)
                dst[:3], dst[5:7] = source[:3], source[5:7]
            k = min(k, lengths[j]//2, lengths[j+1]//2)
            for n in range(2*k):
                u = (n+.5)/(2*k)
                w = round(Q*u*u*(3-2*u))
                q[center-k+n] = [lerp(int(x), int(y), w) for x, y in zip(a, b)]
                calls += 8
    return q / Q * np.append(src.SCALE, 1.), calls


def speech(words, question, lerp, *, smooth=True, stress=True, rate=1., pitch=1.):
    """Generate a single voiced excitation and one turbulent stream per utterance."""
    q, calls = path(words, lerp, smooth=smooth, stress=stress, rate=rate)
    n = 16*len(q)
    x = np.arange(n)
    ticks = 16*np.arange(len(q))+7.5
    contour = np.clip((x-1600)/(n-4480), 0, 1)
    peak = np.hanning(151)
    emphasis = np.interp(x, ticks, np.convolve(q[:, 7], peak/peak.sum(), 'same'))
    f0 = 122 + 22*emphasis + 3*np.sin(2*np.pi*x/RATE*3.8) - 20*contour
    tail = np.clip((x-n+16*415)/(16*225), 0, 1)
    f0 += (38 if question else -7) * (3-2*tail)*tail**2
    if not stress:
        f0.fill(128.)
    rng = np.random.Generator(np.random.PCG64(17517))
    src_wave = src._excitation(f0*pitch, rng)
    noise = rng.standard_normal(n)
    frames = q[np.minimum(len(q)-1, np.arange(0, n+1, src.HOP)//16)]
    f = src._F
    z = src._Z
    poles = np.tile(src._BASE, (len(frames), 1))
    for radius, freq in zip(src._R, frames[:, :3].T):
        poles /= 1-2*radius*np.cos(2*np.pi*freq[:, None]/RATE)*z+radius**2*z**2
    poles /= np.maximum(np.abs(poles), 1.e-8)**.24
    hiss = np.exp(-.5*((f-frames[:,5:6])/frames[:,6:7])**2)
    hiss[:,0] = 0
    amp, turbulence = [np.interp(x, ticks, k)*.001 for k in q[:,3:5].T]
    raw = (src._filter(src_wave, poles)*amp*(.81+.27*emphasis)
           + src._filter(noise, hiss)*turbulence)
    if not np.isfinite(raw).all() or np.max(abs(raw)) < .001:
        raise ValueError('no usable signal')
    # Utterance-wide compression and headroom. No per-word cuts or gain resets.
    raw = np.tanh(raw * (.94/np.max(abs(raw))))
    return np.rint(26900*raw/np.max(abs(raw))).astype('<i2'), calls
