"""Select nested direct-weight subsets without opening any evaluation panel."""
from pathlib import Path
import base64
import json
import sys
import zlib

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
ROOT = ENGINE.parent
sys.path.insert(0, str(ENGINE))
from knowledge_distill.readout import MODES, Q, need, sha
from knowledge_stem import direct as D

SOURCE = {
    'knowledge_stem/direct.py': 'c97494319f6197538c55c6b77d989a81e19f427b5fb58a19688ced9712562718',
    'knowledge_stem/WEIGHTS.json': '224b575342696dc9e5855e40869e12f908c2dfe243d56da19df83d94385ef5fb',
    'stem.py': 'ceffc3bd724bc4c1ce120678b502d27782057e9fb0c225aae18881809f55da25',
}


def quant(x):
    need(x.ndim == 2 and x.shape[1] == 384 and np.abs(x).max() <= 1)
    z = np.rint(x.astype(np.float64)*Q).astype(np.int64)
    need(((z*z).sum(1) <= (Q+10)**2).all())
    return z


def square(x, y):
    d = (x*x).sum(1)[:, None] + (y*y).sum(1) - 2*(x@y.T)
    need(d.min() >= 0 and d.max() <= (2*(Q+10))**2)
    return d


def mean(x):
    a, r = np.divmod(x.sum(0), len(x))
    return a + ((2*r > len(x)) | ((2*r == len(x)) & (a % 2 == 1)))


def choose(z):
    need(4 <= len(z) <= 1080)
    d = square(z, z)
    gain, cover = [], []
    for _ in range(4):
        sums = np.minimum(d, d[:, gain].min(1)[:, None]).sum(0) if gain else d.sum(0)
        sums[gain] = np.iinfo(np.int64).max
        gain.append(int(sums.argmin()))
        if cover:
            radius = d[:, cover].min(1)
            radius[cover] = -1
            cover.append(int(radius.argmax()))
        else:
            cover.append(int(d.max(0).argmin()))
    return gain, cover


def compress(archive):
    for name, digest in SOURCE.items():
        need(sha((ENGINE/name).read_bytes()) == digest)
    pins = json.loads((ENGINE/'knowledge_stem/WEIGHTS.json').read_bytes())['full']
    full, ids, subsets = {}, {}, {}
    for mode, count in zip(MODES, (540, 1080, 90), strict=True):
        w, y = D.load(archive, 'full', mode)
        need(D.stem.fingerprint(w, y) == pins[mode]['fingerprint'] and w.shape == (count, 384))
        z = quant(w)
        full[mode] = z, y
        ids[mode] = {'gain': [], 'cover': []}
        for label in range(10):
            indices = np.flatnonzero(y == label)
            g, c = choose(z[indices])
            for rule, chosen in [('gain', g), ('cover', c)]:
                ids[mode][rule].append(indices[chosen].tolist())
        subsets[mode] = {}
        for k in range(1,5):
            table = {rule:z[np.asarray(ids[mode][rule])[:, :k]] for rule in ('gain','cover')}
            means = np.empty_like(table['gain'])
            for label in range(10):
                rows = z[y == label]
                group = square(rows, table['gain'][label]).argmin(1)
                for slot in range(k):
                    parts = rows[group == slot]
                    means[label,slot] = mean(parts) if len(parts) else table['gain'][label,slot]
            table['mean'] = means
            subsets[mode][k] = table
    return full, ids, subsets, pins


def package(archive):
    _, ids, bank, pins = compress(archive)
    keys = np.stack([bank[m][4]['gain'].transpose(1,0,2) for m in MODES])
    need(keys.shape == (3,4,10,384))
    raw = keys.astype('<i4').tobytes()
    comp = zlib.compress(raw, 9)
    text = base64.b64encode(comp) + b'\n'
    checks = {rule:[sha(np.stack([bank[m][k][rule].transpose(1,0,2) for m in MODES])
                       .astype('<i4').tobytes()) for k in range(1,5)]
              for rule in ('gain','cover','mean')}
    need(checks['gain'][3] == sha(raw))
    lock = dict(format='le-i32 signed Q24', mode_order=MODES, shape=keys.shape,
                axes=['mode','head','digit','coordinate'], prefix_heads=[1,2,3,4],
                scores='max over heads per digit, no bias, signed i64 Q48, abstain at top tie',
                raw_sha256=sha(raw), compressed_sha256=sha(comp), base64_sha256=sha(text),
                bytes=[len(raw),len(comp),len(text)], representation='gain', direct=pins,
                frozen_profiles=checks, row_ids_by_mode_rule_digit_head=ids, source=SOURCE,
                generation=1, authority='DENY_ALL',
                scripts={name:sha((HERE/name).read_bytes()) for name in
                         ['PROTOCOL_ZH.md','compress.py','readout.py','probes.py']})
    return {'KEYS.i32.z':comp, 'KEYS.i32.z.base64':text,
            'LOCK.json':(json.dumps(lock,sort_keys=True,separators=(',',':'))+'\n').encode()}


def commit(folder, files):
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        path = folder/name
        if path.exists():
            need(path.read_bytes() == data)
        else:
            with path.open('xb') as out:
                out.write(data)
        print(name, len(data), sha(data))


if __name__ == '__main__':
    archive = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'knowledge_weights'
    folder = Path(sys.argv[2]) if len(sys.argv)>2 else HERE
    commit(folder, package(archive))
