"""No recorded inputs. Thirty exact authored templates and thirty transformed probes."""
import base64
import json
import os
from pathlib import Path
import sys
import tempfile
import zlib

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from knowledge_distill.compress import (D, HERE, ROOT, MODES, commit, compress, need, quant, sha)
from knowledge_distill import readout


def generate(archive, folder, expected_lock):
    os.environ.setdefault('HEPTA_REPO_ROOT', str(ROOT))
    tempfile.tempdir = str(HERE)
    keys = readout.opened(folder, expected_lock)
    full, _, bank, _ = compress(archive)
    proto = D.programs()
    xy, y = D.pen_cell.prototypes(False)
    grid, gy = D.rasterize(xy, y)
    ids = {}
    for mode in MODES:
        labels = proto[mode][1]
        ids[mode] = [int(np.flatnonzero(labels==d)[0]) + (4 if mode=='voice' else 0)
                     for d in range(10)]
    need(np.array_equal(gy, proto['optical'][1]))
    pen = xy[ids['pen']] @ np.array([[.9, -.055], [.047, .915]])
    images = grid[ids['optical']].astype(float)
    padded = np.pad(images, ((0,0),(1,1),(1,1)), mode='edge')
    blurred = (13*images + padded[:,:-2,1:-1] + padded[:,2:,1:-1] +
               padded[:,1:-1,:-2] + padded[:,1:-1,2:])/17
    waves = [D._render(d,pitch_scale=1.09,tract_scale=.965,seed_offset=101) for d in range(10)]
    variant = dict(pen=D.pen(pen), optical=D.optical(blurred), voice=D.voice(waves))
    rows = []
    for mode in MODES:
        u = np.concatenate([proto[mode][0][ids[mode]], variant[mode]])
        z = quant(D.field(u, 'full', 'hia48'))
        w, _ = full[mode]
        need(np.array_equal(z[:10], w[ids[mode]]))
        known = {a.tobytes() for a in w}
        need(all(a.tobytes() not in known for a in z[10:]))
        rows.append(z.reshape(2,10,384))
    stack = np.stack(rows, axis=1)
    need(stack.shape == (2,3,10,384))
    raw = stack.astype('<i4').tobytes()
    encoded = base64.b64encode(zlib.compress(raw,9)) + b'\n'
    scores = np.empty((4,2,3,10,10), dtype=np.int64)
    leaders = np.empty((4,2,3,10), dtype=np.int8)
    for m, mode in enumerate(MODES):
        for k in range(1,5):
            z = stack[:,m].reshape(-1,384)
            w = bank[mode][k]['gain'].reshape(-1,384)
            scores[k-1,:,m] = (z @ w.T).reshape(2,10,10,k).max(3)
            for g in range(2):
                for d in range(10):
                    check = readout.read(keys, mode, stack[g,m,d].tolist(), k)
                    need(check['scores_q48'] == scores[k-1,g,m,d].tolist())
                    leaders[k-1,g,m,d] = -1 if check['leader'] is None else check['leader']
    hashes = [[sha(a.astype('<i8').tobytes()) for a in part] for part in scores]
    meta = dict(mode_order=MODES, groups=['authored_key','synthetic_variant'],
                shape=stack.shape, axes=['group','mode','source_digit','coordinate'],
                dtype='le-i32 signed Q24', original_indices=ids, original_exact_matches=30,
                variants_exact_matches=0, authority='DENY_ALL', lock_sha256=expected_lock,
                raw_sha256=sha(raw), base64_sha256=sha(encoded), use_heads=[1,2,3,4],
                leaders=leaders.tolist(), tie=-1, leader_axes=['k-1','group','mode','source_digit'],
                score_axes=['k-1','group','mode','source_digit','class'],
                score_dtype='le-i64 signed Q48', scores_sha256=sha(scores.astype('<i8').tobytes()),
                scores_by_k_group_sha256=hashes)
    return {'TEST.i32.z.base64':encoded,
            'TEST.json':(json.dumps(meta, sort_keys=True,separators=(',',':'))+'\n').encode()}


if __name__ == '__main__':
    archive, folder, pin = sys.argv[1:]
    commit(Path(folder), generate(Path(archive), Path(folder), pin))
