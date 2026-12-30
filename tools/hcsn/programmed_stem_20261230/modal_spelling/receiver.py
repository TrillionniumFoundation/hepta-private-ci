"""Media-only readers. No weights, generator, target name or cue metadata."""
from functools import lru_cache
import re
from struct import iter_unpack, unpack_from

import numpy as np

from .alphabet import GLYPHS, LABEL, addresses


def require(ok):
    if not ok:
        raise ValueError('unrecognized name track')


def _lookup(code):
    require(code in LABEL)
    return LABEL[code]


def _edges(points):
    edges = set()
    last = None
    for op, x, y in points:
        if op == 'L':
            require(last is not None and last != (x, y))
            edges.add(tuple(sorted((last, (x, y)))))
        last = x, y
    return frozenset(edges)


@lru_cache(maxsize=1)
def _templates():
    ordered, shapes = {}, {}
    for c, glyph in GLYPHS.items():
        points = []
        for stroke in glyph.split():
            pairs = bytes.fromhex(stroke)
            for i, p in enumerate(pairs):
                points.append(('M' if i == 0 else 'L', p // 16, p % 16))
        edges = _edges(points)
        require(tuple(points) not in ordered and edges not in shapes)
        ordered[tuple(points)] = c
        shapes[edges] = c
    return ordered, shapes


def read_ink(raw):
    """Timed ordered strokes. Inactive slots are explicit, including spaces."""
    require(type(raw) is bytes and 0 < len(raw) <= 3456 and len(raw) % 108 == 0)
    symbols, _ = _templates()
    out = []
    for i in range(len(raw) // 108):
        points = []
        blank = False
        for j, (t, x, y, flag) in enumerate(iter_unpack('<HHBB', raw[108*i:108*(i+1)])):
            require(t == 360 * i + 16 * (j+1))
            if flag == 0:
                require(x == y == 0)
                blank = True
            else:
                require(not blank and flag in (1, 2))
                points.append(('ML'[flag-1], x - 18*i - 1, y - 2))
        require(tuple(points) in symbols)
        out.append(symbols[tuple(points)])
    return ''.join(out)


_FRAME = re.compile(
    rb'<svg xmlns="http://www\.w3\.org/2000/svg" width="([0-9]{1,4})" height="120" '
    rb'viewBox="0 0 ([0-9]{1,3}) 20"><rect width="100%" height="100%" fill="white"/>'
    rb'<path d="([ML0-9,]+)" fill="none" stroke="#102a43" stroke-width="1\.24" '
    rb'stroke-linejoin="round" stroke-linecap="round"/></svg>')
_POINT = re.compile(rb'([ML])([0-9]{1,3}),([0-9]{1,2})')


def read_svg(raw):
    """Static geometry. Compare undirected segments, ignoring traversal order."""
    require(type(raw) is bytes and 0 < len(raw) <= 5000)
    frame = _FRAME.fullmatch(raw)
    require(frame is not None)
    width, units, path = frame.groups()
    n, rem = divmod(int(units), 18)
    require(1 <= n <= 32 and rem == 0 and int(width) == 108 * n)
    _, shapes = _templates()
    cells = [[] for _ in range(n)]
    pos = 0
    prev = None
    while pos < len(path):
        point = _POINT.match(path, pos)
        require(point is not None)
        op, x, y = point.groups()
        i, col = divmod(int(x)-1, 18)
        require(0 <= i < n and col < 16 and 2 <= int(y) <= 17)
        require(op == b'M' or i == prev)
        cells[i].append((op.decode(), col, int(y)-2))
        prev = i
        pos = point.end()
    out = []
    for cell in cells:
        edges = _edges(cell)
        require(edges in shapes)
        out.append(shapes[edges])
    return ''.join(out)


def read_touch(raw):
    """Find transitions, classify pulse widths, check parity, invert Gray code."""
    require(type(raw) is bytes and 0 < len(raw) <= 11520 and len(raw) % 360 == 0)
    arr = np.frombuffer(raw, 'u1')
    require(np.all((arr == 0) | (arr == 180)))
    transitions = np.flatnonzero(np.diff(np.pad(arr != 0, 1)))
    n = len(raw) // 360
    require(len(transitions) == n * 16)
    edges = transitions.reshape(n, 8, 2)
    target = 16 + 360 * np.arange(n)[:, None] + 38 * np.arange(8)
    require(np.max(np.abs(edges[:, :, 0] - target)) <= 2)
    widths = edges[:, :, 1] - edges[:, :, 0]
    bits = (widths > 19).astype(int)
    require(np.max(np.abs(widths - (11 + 16 * bits))) <= 2)
    require(np.all(bits.sum(axis=1) % 2 == 0))
    letters = []
    for row in bits:
        x = v = 0
        for bit in row[6::-1]:
            v ^= int(bit)
            x = 2*x + v
        letters.append(_lookup(x))
    return ''.join(letters)


# Parse only the fixed PCM container. Project the middle 60 ms of each note
# on eight orthogonal Fourier bins. No PCM codebook or waveform correlation.
_BINS = np.exp(-2j * np.pi * np.arange(400, 1200, 100)[:, None]
               * np.arange(480) / 8000.)


def read_wav(raw):
    require(type(raw) is bytes and 44 < len(raw) <= 184364)
    n, rem = divmod(len(raw) - 44, 5760)
    require(rem == 0 and 1 <= n <= 32)
    require(unpack_from('<4sI4s4sIHHIIHH4sI', raw) == (
        b'RIFF', len(raw)-8, b'WAVE', b'fmt ', 16, 1, 1, 8000, 16000, 2, 16,
        b'data', len(raw)-44))
    data = np.frombuffer(raw, '<i2', offset=44).reshape(n, 2880).astype(float)
    starts = 8 * np.array([16, 120, 224])
    active = starts[:, None] + np.arange(640)
    silent = np.ones(2880, dtype=bool)
    silent[active] = False
    require(np.all(np.abs(data[:, silent]) < 1100))
    middle = data[:, active[:, 80:560]].reshape(-1, 480)
    power = np.mean(middle ** 2, axis=1)
    require(np.all((power > 5300**2) & (power < 10500**2)))
    spectrum = 2 * np.abs(middle @ _BINS.T / 480) ** 2
    require(np.all(spectrum.max(axis=1) > .93 * power))
    notes = spectrum.argmax(axis=1).reshape(n, 3)
    letters = []
    for a, b, c in notes:
        value = int(a + 8*b + 64*(c % 2))
        parity_a = sum((value >> i) & 1 for i in (0, 2, 4, 6)) % 2
        parity_b = sum((value >> i) & 1 for i in (1, 3, 5)) % 2
        require(c // 2 == parity_a + 2*parity_b)
        letters.append(_lookup(value))
    return ''.join(letters)


READERS = dict(ink=read_ink, svg=read_svg, wav=read_wav, touch=read_touch)


def receive(tracks, expected):
    """Independent decoding before host comparison. Do not infer provenance."""
    require(type(tracks) is dict and tracks.keys() == READERS.keys())
    words = {reader(tracks[k]) for k, reader in READERS.items()}
    require(len(words) == 1)
    word = words.pop()
    addresses(word)
    require(type(expected) is str and expected == word)
    return word
