"""Frozen 8 x 16 drive to normalized 8 x 48 representation and signed readout."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
ROOT = ENGINE.parent
sys.path.insert(0, str(ENGINE))
from knowledge_stem import direct as D
import hia_theta as H


Q = 1 << 24
PINS = {
    "knowledge_stem/direct.py": "c97494319f6197538c55c6b77d989a81e19f427b5fb58a19688ced9712562718",
    "knowledge_stem/compare.py": "cddfd6c2ad6b89358db519ea19d40601dd13d429837366166e1cd66f34317a04",
    "knowledge_stem/WEIGHTS.json": "224b575342696dc9e5855e40869e12f908c2dfe243d56da19df83d94385ef5fb",
    "knowledge_stem/COMPARISON.json": "a2dafab3d26766c55b708fcd6a069d0fe21f43e36395c191f8aa11e1dd0f8671",
    "hia_theta.py": "f67fe08b53e875d30ea919b33634603a19daf5479293f7d3fd4b9ec586daa1e7",
    "stem.py": "ceffc3bd724bc4c1ce120678b502d27782057e9fb0c225aae18881809f55da25",
    "pen_cell.py": "733767c63eb9a0ac8db1eebf4396cae1e3a4d8772417b251e69cb39e58a7425d",
    "digit_pipeline/panel.py": "b60718eb797c425d510459f54ec5baa6aa962d48b1065a3042da5edb039335cf",
    "digit_pipeline/pipeline.py": "5574996a1072d0eaffa319cd23612820a1421bfbcb83c8d03ec5455aa12b9f4d",
    "voice_output/synthesis.py": "d8034b1b8d654cf7f812fb56da5d696076e4fc5eaf2f0e502c3b51a5f2c5b8ab",
    "audio_cell.py": "9d3724b2460fea10a10961926ae39c90811ce82daaa8dcb7f02ce606a6557392"
}
BRANCHES = ('f64', 'hia48', 'hia48_qinput', 'hia48_integer', 'hia24', 'hia24_integer')


def need(ok):
    if not ok:
        raise ValueError('HIA numerical profile mismatch')


def prepare(weights):
    # Match the root expected by the unmodified HIA loader.
    os.environ.setdefault('HEPTA_REPO_ROOT', str(ROOT))
    tempfile.tempdir = str(HERE)
    for name, digest in PINS.items():
        need(sha256((ENGINE / name).read_bytes()).hexdigest() == digest)
    pins = json.loads((ENGINE / 'knowledge_stem/WEIGHTS.json').read_bytes())['full']
    models = {}
    for mode in D.MODES:
        w, y = D.load(weights, 'full', mode)
        digest = D.stem.fingerprint(w, y)
        need(digest == pins[mode]['fingerprint'] and list(w.shape) == pins[mode]['shape'])
        need(np.max(abs(w)) <= 1 and w.shape[1] == 384)
        models[mode] = (w, y, digest)
    return models


def trace(x, backend):
    """Mirror D.field to expose original recurrent.native_calls and unnormalized state."""
    need(x.shape[1:] == (8, 16))
    u = .6*np.concatenate([x, -x])
    z, calls = D.stem.recurrent(u, backend=backend, dt=2., use_theta=True)
    expected = 2*len(x)*128*len(H.positive_grid()[0]) if backend.startswith('hia') else 0
    need(calls == expected)
    a, b = np.split(z, 2)
    h = a - b
    h[:, 1:, :16] -= np.exp(-1.5) * h[:, :-1, :16].copy()
    h = h.reshape(len(x), 384)
    norm = np.linalg.norm(h, axis=1, keepdims=True)
    need(np.all(norm > 1e-12))
    out = (h/norm).astype('<f4')
    need(np.array_equal(out, D.field(x, 'full', {'hia48': 'q48', 'hia': 'q24'}.get(backend, backend))))
    return out, z, calls


def quant(x):
    need(np.max(abs(x)) <= 1 and np.isfinite(x).all())
    return np.rint(x.astype(np.float64) * Q).astype(np.int64)


def read(x, w, y):
    need(x.dtype == w.dtype and x.shape[1] == w.shape[1] == 384)
    if x.dtype.kind == 'i':
        need(x.dtype.itemsize == 8 and np.max(abs(x)) <= Q and np.max(abs(w)) <= Q)
    values = x @ w.T
    return np.stack([values[:, y == j].max(1) for j in range(10)], axis=1)


def profiles(weights, mode, x, model):
    w, y, pin = model
    wi = quant(w)
    f, z, _ = trace(x, 'f64')
    result = {'f64': read(f, w, y)}
    need(np.array_equal(result['f64'], D.scores(weights, 'full', mode, x, pin)))
    stats = {}
    vectors = {}
    for name, backend in (('hia48', 'hia48'), ('hia24', 'hia')):
        h, qz, calls = trace(x, backend)
        qi = quant(h)
        need(np.array_equal(qz[:, :, :32], z[:, :, :32]))
        result[name] = read(h, w, y)
        if name == 'hia48':
            result['hia48_qinput'] = read((qi / Q).astype('<f4'), w, y)
        result[name + '_integer'] = read(qi, wi, y)
        vectors[name] = qi
        stats[name] = dict(hia_scalar_calls=calls,
                           max_abs_theta_channel_delta=float(abs(qz[:, :, 32:] - z[:, :, 32:]).max()),
                           max_abs_normalized_f32_delta=float(abs(h.astype(float) - f).max()),
                           changed_features=int(np.count_nonzero(h != f)),
                           changed_final_q24_vs_f64=int(np.count_nonzero(qi != quant(f))),
                           min_q24=int(qi.min()), max_q24=int(qi.max()))
    need(tuple(result) == BRANCHES)
    return result, stats, vectors
