"""A non-personal voice. Excitation and moving tract filters only, no samples."""
import numpy as np

RATE = 16000
Q = 1 << 24
HOP = 64
WIN = 512

# Ordered actuator targets. Hertz for three tract resonances, per mille
# voiced and turbulence gains, frication centre and spread in hertz.
PHONES = {
    'sil': (500,1500,2500,   0,  0,2500,1000),
    'gap': (500,1500,2500,   0,  0,2500,1000),
    'IY':  (285,2350,3050, 910, 15,2450,1150),
    'IH':  (405,2020,2650, 900, 18,2080,1000),
    'EY':  (465,2030,2640, 970, 16,1980,1000),
    'EH':  (570,1810,2490, 980, 15,1810,1050),
    'AE':  (690,1710,2460,1000, 17,1700, 975),
    'AA':  (755,1170,2520,1000, 12,1500, 900),
    'AO':  (545, 855,2390, 950, 14,1250, 840),
    'AH':  (635,1240,2440, 990, 16,1550, 900),
    'AX':  (510,1440,2490, 670, 15,1500, 850),
    'OW':  (465, 895,2300, 925, 14,1110, 800),
    'UW':  (320, 840,2180, 890, 12, 960, 650),
    'Y':   (255,2450,3180, 540, 14,2400, 900),
    'W':   (270, 640,2210, 510, 10,1000, 770),
    'L':   (355,1060,2670, 535,  7,1410, 800),
    'R':   (430,1170,1560, 665,  9,1450, 780),
    'M':   (245, 935,2240, 465,  5,1070, 700),
    'N':   (265,1530,2440, 490,  6,1500, 700),
    'S':   (310,1740,2630,   0,390,5700,1450),
    'Z':   (340,1660,2570, 320,270,5250,1350),
    'SH':  (355,1750,2190,   0,420,3250,1000),
    'ZH':  (345,1790,2250, 300,330,3200,1000),
    'TH':  (360,1540,2430,   0,190,3900,2300),
    'F':   (360,1170,2410,   0,210,3150,2040),
    'V':   (355,1210,2370, 350,150,3000,1850),
    'HH':  (450,1360,2440,   0,125,1560,1030),
    'P':   (315, 905,2270,   0,380,1460, 990),
    'B':   (285, 875,2210, 345,205,1250, 860),
    'T':   (320,1740,2620,   0,440,4650,1800),
    'D':   (315,1710,2600, 350,250,3900,1700),
    'K':   (340,1930,2270,   0,390,2160, 730),
}
NAMES = tuple(PHONES)
SCALE = np.array([1000,3000,4000,1000,1000,7000,3000])
TARGET = np.rint(np.array(list(PHONES.values())) * Q / SCALE).astype(np.int64)
assert TARGET.min() >= 0 and TARGET.max() <= Q


def trajectory(plan, lerp, hold=False):
    """Interpolate Q24 motor targets on a 1 ms grid. A step has 16 samples."""
    keys, lengths = zip(*plan)
    values = TARGET[list(keys)]
    path = np.repeat(values, lengths, axis=0)
    calls = 0
    if not hold:
        for j, boundary in enumerate(np.cumsum(lengths)[:-1]):
            left, right = NAMES[keys[j]], NAMES[keys[j+1]]
            pair = {left, right}
            if 'sil' in pair:
                width = 11
            elif pair & {'T','D','K','P','B'}:
                width = 9
            elif pair & {'S','Z','SH','ZH','F','V','TH','HH'}:
                width = 20
            else:
                width = 46
            width = min(width, lengths[j]//2, lengths[j+1]//2)
            a, b = values[j].copy(), values[j+1].copy()
            # A tongue does not return to a neutral vowel during a stop closure.
            if left == 'sil':
                a[:3] = b[:3]
                a[5:] = b[5:]
            if right == 'sil':
                b[:3] = a[:3]
                b[5:] = a[5:]
            for k in range(2 * width):
                u = (k + .5)/(2 * width)
                t = round(Q*u*u*(3-2*u))
                path[boundary-width+k] = [lerp(int(x), int(y), t) for x, y in zip(a, b)]
                calls += len(a)
    return path * SCALE / Q, calls


# Frequency-domain all-pole synthesis with moving poles. The source has
# fractional pulse timing. Broadband turbulent excitation is independent.
_F = np.fft.rfftfreq(WIN, 1 / RATE)
_Z = np.exp(-2j * np.pi * _F / RATE)
_WINDOW = np.sqrt(np.hanning(WIN))
_R = np.exp(-np.pi*np.array([85,115,155,235,340])/RATE)
_BASE = (1 - .995*_Z) * (1 - .56*_Z) / (1 - .945*_Z)**2
for radius, freq in zip(_R[3:], [3650, 4680]):
    _BASE /= 1 - 2*radius*np.cos(2*np.pi*freq/RATE)*_Z + radius**2*_Z**2
_BASE[0] = 0


def _filter(signal, response):
    pad = WIN//2
    padded = np.pad(signal, (pad, pad))
    frames = np.lib.stride_tricks.sliding_window_view(padded, WIN)[::HOP]
    data = np.fft.rfft(frames*_WINDOW)
    response = response / np.maximum(np.sqrt(np.mean(abs(response)**2, axis=1)), 1.e-9)[:, None]
    transformed = np.fft.irfft(data * response) * _WINDOW
    out = np.zeros_like(padded)
    for i, frame in enumerate(transformed):
        out[i*HOP:i*HOP+WIN] += frame
    return out[pad:-pad] * (2*HOP/(WIN-1))


def _excitation(hz, rng):
    phase = np.cumsum(hz / RATE)
    ticks = np.flatnonzero(np.diff(np.floor(phase))) + 1
    frac = (phase[ticks] % 1) * RATE / hz[ticks]
    strength = np.sqrt(RATE / hz[ticks]) * rng.uniform(.97, 1.03, len(ticks))
    voiced = np.zeros_like(phase)
    voiced[ticks] = strength * (1-frac)
    voiced[ticks-1] = strength * frac
    return voiced + .035*rng.standard_normal(len(phase))


def unit(program, lerp, *, pitch=1., index=0, final=False, hold=False):
    """Render one sound from motor coordinates. No spelling input or lookup."""
    if program[0][0] == NAMES.index('gap'):
        if len(program) != 1:
            raise ValueError('invalid gap')
        return np.zeros(16*program[0][1], '<i2'), 0
    pad = (NAMES.index('sil'), 15)
    plan = (pad,) + program + (pad,)
    path, calls = trajectory(plan, lerp, hold)
    length = len(path) * 16
    sample = np.arange(length)
    sec = sample / RATE
    u = sample / length
    f0 = pitch * (137 + 10*np.sin(np.pi*u) - (29 if final else 17)*u
                  + 3*np.sin(1.7*index) + 1.2*np.sin(26*sec))
    rng = np.random.Generator(np.random.PCG64(17289 + index))
    src = _excitation(f0, rng)
    noise = rng.standard_normal(length)
    centers = path[np.minimum(len(path)-1, np.arange(0, length+1, HOP)//16)]
    poles = np.tile(_BASE, (len(centers), 1))
    for radius, freq in zip(_R, centers[:, :3].T):
        poles /= 1 - 2*radius*np.cos(2*np.pi*freq[:, None]/RATE)*_Z + radius**2*_Z**2
    # Limit dominance of a single resonance at very narrow pole spacings.
    poles /= np.maximum(np.abs(poles), 1.e-8)**.24
    noisy = np.exp(-.5*((_F-centers[:, 5:6])/centers[:, 6:7])**2)
    noisy[:, 0] = 0.
    voicing, friction = [np.interp(sample, 16*np.arange(len(col))+7.5, col)/1000
                         for col in path[:, 3:5].T]
    wave = _filter(src, poles)*voicing + _filter(noise, noisy)*friction
    wave *= np.sin(.5*np.pi*np.clip(np.minimum(sample,length-1-sample)/160, 0., 1.))**2
    peak = np.max(np.abs(wave))
    if not np.isfinite(peak) or peak < .001:
        raise ValueError('invalid voice')
    return np.rint(wave * (26500/peak)).astype('<i2'), calls


def render(programs, lerp, **kw):
    chunks = []
    calls = 0
    for i, program in enumerate(programs):
        end = i == len(programs)-1 or NAMES[programs[i+1][0][0]] == 'gap'
        pcm, count = unit(program, lerp, index=i, final=end, **kw)
        if i:
            chunks.append(np.zeros(16*120, '<i2'))
        chunks.append(pcm)
        calls += count
    return np.concatenate(chunks), calls
