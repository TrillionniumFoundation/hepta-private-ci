"""Independent harmonic synthesizer and acoustic probes, for scoring only."""
import numpy as np

from voice_output import synthesis as old
import audio_cell
from audio_v2 import transfer

LABELS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-'

# Separate phonetic decisions for the legacy additive synth. The legacy digit
# recipes are used directly. No letters, numbers or timings from the candidate.
SPELLING = {
    'A':'EY 164 IH 124', 'B':'B 44 IY 220', 'C':'S 104 IY 228',
    'D':'D 40 IY 224', 'E':'IY 248', 'F':'EH 156 F 124',
    'G':'D 28 ZH 68 IY 216', 'H':'EY 124 IH 104 sil 36 SH 108',
    'I':'AA 128 IH 144', 'J':'D 28 ZH 72 EY 144 IH 96',
    'K':'K 28 HH 48 EY 136 IH 108', 'L':'EH 152 L 124',
    'M':'EH 164 M 120', 'N':'EH 156 N 124', 'O':'OW 168 UW 120',
    'P':'P 28 HH 48 IY 228', 'Q':'K 28 HH 48 Y 76 UW 184',
    'R':'AA 132 R 160', 'S':'EH 156 S 108', 'T':'T 28 HH 52 IY 208',
    'U':'Y 92 UW 220', 'V':'V 100 IY 220',
    'W':'D 36 AH 96 B 48 AX 60 L 84 Y 80 UW 144',
    'X':'EH 140 sil 36 K 24 S 112', 'Y':'W 92 AA 116 IH 104',
    'Z':'Z 96 IY 204', '-':'D 36 AE 164 SH 132',
}

EXTRA = {
    'B':[305,1030,2340,3370,.30,.15,1390,885],
    'D':[365,1640,2660,3450,.33,.20,2890,930],
    'P':[340,990,2390,3330,0,.23,1410,1050],
    'Y':[260,2340,3030,3500,.55,.01,2200,900],
    'M':[255,960,2130,3300,.38,.006,1290,600],
    'L':[380,1140,2660,3530,.63,.014,1670,870],
    'SH':[360,1740,2380,3360,0,.35,2670,780],
    'ZH':[340,1710,2410,3360,.29,.24,2670,735],
    'AE':[715,1680,2430,3300,.97,.012,1540,870],
}


def harmonic(c):
    if c.isdigit():
        return old._render(int(c), stateful=False)
    cfg = old._parameters()
    cfg['phones'].update(EXTRA)
    parts = SPELLING[c].split()
    segments = [(s, int(t)) for s, t in zip(parts[::2], parts[1::2], strict=True)]
    edge = ('sil', 12)
    v = old._trajectory([edge, *segments, edge], cfg)
    tone = old._voiced(np.linspace(0., 1., len(v), endpoint=False), v[:, :4], cfg, 1.)
    hiss = old._turbulence(v[:, 6], v[:, 7], cfg['seed'])
    x = tone*v[:, 4] + hiss*v[:, 5]
    x += .15*np.diff(x, prepend=0.)
    x[[0, -1]] = 0
    return np.rint(27000*x/np.max(np.abs(x))).astype('<i2')


def downsample(raw):
    # Low pass to 3.8 kHz before moving candidate PCM to the 8 kHz probes.
    u = np.arange(-32, 33)
    kernel = np.sinc(.475*u) * np.hanning(len(u))
    pcm = np.convolve(raw.astype(float), kernel/kernel.sum(), 'same')[::2]
    return np.rint(np.clip(pcm, -32768, 32767)).astype('<i2')


def segments(raw):
    """No count, label, boundary or intended pause supplied. 16 kHz in."""
    frames = np.pad(raw.astype(float), (0, -len(raw) % 80)).reshape(-1, 80)
    hits = np.flatnonzero(np.mean(frames**2, axis=1) > 220**2)
    if not len(hits):
        return []
    words = np.split(hits, np.flatnonzero(np.diff(hits) > 17) + 1)
    return [(max(0, int(j[0])-2)*80, min(len(raw), int(j[-1]+3)*80)) for j in words]


def vector(v):
    """Twelve time bins, twenty-four log-band energies. Ignore total duration."""
    x = v.astype(float)
    x = np.pad(x, (80, 160))
    win = np.lib.stride_tricks.sliding_window_view(x, 200)[::40]
    power = np.mean(win**2, axis=1)
    repeated = np.flatnonzero(power >= power.max()*1.e-3)
    use = slice(repeated[0], repeated[-1]+1)
    freq = np.fft.rfftfreq(256, 1/8000)
    centers = 700*np.expm1(np.linspace(0, np.log1p(4000/700), 26))
    left, mid, right = [centers[u:u+24] for u in range(3)]
    band = np.maximum(0., np.minimum((freq[:, None] - left)/(mid-left),
                                     (right - freq[:, None])/(right-mid)))
    p = np.abs(np.fft.rfft(win[use]*np.hanning(200), 256))**2 @ band
    logp = np.log(np.maximum(p / p.max(), 1.e-5))
    h = logp - logp.mean(axis=1, keepdims=True)
    loud = np.log(np.maximum(power[use]/power.max(), 1.e-4))
    h = np.column_stack([h, 2*loud])
    grid = np.linspace(0, len(h), 13)[:, None]
    ticks = np.arange(len(h))
    a = np.maximum(0., np.minimum(ticks+1, grid[1:]) - np.maximum(ticks, grid[:-1]))
    v = ((a / a.sum(axis=1, keepdims=True)) @ h).ravel()
    return v / np.linalg.norm(v)


def references():
    return np.stack([vector(harmonic(c)) for c in LABELS])


def classify(pcm, refs):
    ranks = np.argsort(-(refs @ vector(pcm)))
    return ''.join(LABELS[i] for i in ranks)


def listen(wave, refs):
    spans = segments(wave)
    letters = []
    previous = None
    for start, end in spans:
        if previous is not None and start-previous > 16*270:
            letters.append(' ')
        letters.append(classify(downsample(wave[start:end]), refs)[0])
        previous = end
    return ''.join(letters)


def graded_digits(rows):
    x = np.zeros((len(rows), 4096), np.float32)
    lengths = np.array(list(map(len, rows)), np.int32)
    for i, v in enumerate(rows):
        assert 200 <= len(v) <= 4096
        x[i, :len(v)] = v/32768.
    results = {}
    for name, out in [('v1', audio_cell.logits(x, lengths, 'full')),
                      ('v2', transfer.logits(x, lengths))]:
        y = out.argmax(axis=1)
        assert out.shape == (10, 10)
        results[name] = dict(pred=y.tolist(), correct=int((y == np.arange(10)).sum()))
    return results
