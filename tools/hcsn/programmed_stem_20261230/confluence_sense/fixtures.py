"""Pinned, locally supplied inputs. No data retrieval or raw output."""
import gzip
from hashlib import sha256
import io
from pathlib import Path
import sys
import wave

import numpy as np

E = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(E))
from seed.sense import D, observe, coded
from hia_theta import positive_grid

PEN = '8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015'
OPTIC = '6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8'
PCM = 'a05abdf3d5263412abc96bf4ee8d422e88038dab9f87b64d7e7abf5af0a3a9bc'
LENGTHS = '597fcb6a2450806ce162247727e9e294b11e6a837e32f168d38a834aa4a647ae'
ORDER = '3c78844ade69e49d7e0911ade3ffd2a52b0fe09d2c34a2b43afe1cf7bf37a6d5'
LABELS = 'eb7a66d7b8d933ace8e4991c970691d81eb2e55044ea7e6f86294ed57a389706'


def digest(data):
    return sha256(data).hexdigest()


def table(path, expected, shape):
    raw = path.read_bytes()
    if raw.startswith(b'\x1f\x8b'):
        raw = gzip.decompress(raw)
    assert digest(raw) == expected
    x = np.loadtxt(io.BytesIO(raw), delimiter=',', dtype=np.int32)
    assert x.shape == shape and 0 <= x.min() and x[:, -1].max() < 10
    return x


def recordings(folder):
    names = D.audio_cell.names_for('test')
    assert len(names) == 20 and digest('\n'.join(names).encode()) == ORDER
    labels = np.array([int(n[0]) for n in names], 'u1')
    assert digest(labels.tobytes()) == LABELS
    x = np.zeros((len(names), 4096), '<f4')
    rows = []
    for i, name in enumerate(names):
        file = folder/name
        if not file.exists():
            file = folder/(str(i)+'.wav')
        with wave.open(str(file), 'rb') as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getcomptype()) == (1, 2, 8000, 'NONE')
            m = min(4096, w.getnframes())
            v = np.frombuffer(w.readframes(m), '<i2')
            assert len(v) == m
            x[i, :m] = v.astype(np.float64)/32768
            rows.append(v)
    assert digest(x.tobytes()) == PCM
    assert digest(np.array(list(map(len, rows)), '<i4').tobytes()) == LENGTHS
    return rows, labels


def common(x, backend='hia48'):
    # Same paired stem, normalization and round-to-nearest-even conversion
    # as seed.sense.observe. Keep the native work arrays small.
    return np.vstack([np.rint(D.field(x[i:i+64], 'full', backend=backend).astype('f8')*
                              (1 << 24)).astype('<i4') for i in range(0, len(x), 64)])


def real(pen, grid, voice):
    p = table(pen, PEN, (3498, 17))
    g = table(grid, OPTIC, (1797, 65))
    v, y = recordings(voice)
    inputs = [D.pen(p[:, :16].reshape(-1, 8, 2)/50.-1),
              D.optical(g[:, :64].reshape(-1, 8, 8)), D.voice(v)]
    codes = [common(x) for x in inputs]
    for a, b in zip(inputs, codes, strict=True):
        assert np.array_equal(common(a[:10], 'q48'), b[:10])
    for i in range(3):
        triple = observe(p[i, :16].reshape(8, 2), g[i, :64].reshape(8, 8), v[i].tolist())
        assert np.array_equal(triple[:, 0], np.stack([x[i] for x in codes]))
    info = dict(pen=PEN, optical=OPTIC, pcm=PCM, lengths=LENGTHS, ordered_names=ORDER,
                labels=LABELS, q24=[digest(x.tobytes()) for x in codes],
                hia48_native_lerp=sum(map(len, codes))*2*8*16*len(positive_grid()[0]))
    return codes, [p[:, 16], g[:, 64], y], info


def synthetic():
    # The original author's ten pen exemplars, their optical raster and
    # anonymous program-generated tones. No user input or audio is retained.
    xy, y = D.pen_cell.prototypes(False)
    grid, _ = D.rasterize(xy, y)
    rows = []
    for d in range(10):
        i = int(np.flatnonzero(y == d)[0])
        p = np.rint(50+50*xy[i]).astype(int)
        rows.append(observe(p, grid[2*i], D._render(d).tolist()))
    return np.concatenate(rows, axis=1), coded(0), coded(1)
