"""A constructive, explicitly searched synthetic boundary test, not a benchmark."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from knowledge_hia.profile_hia import D, ROOT, need, prepare, quant, read, trace
from knowledge_hia.rank_proof import q40_interval
from knowledge_stem.compare import ranked, unique


def run(archive):
    w, y, pin = prepare(archive)['pen']
    wt = quant(w)
    paths, labels = D.pen_cell.prototypes(False)
    first = [int(np.flatnonzero(labels == k)[0]) for k in range(10)]
    count = 0
    trials = 0
    evidence = None
    for i in range(9):
        for j in range(i+1,10):
            left, right = 0, 1 << 27
            a, b = paths[first[i]], paths[first[j]]
            for step in range(27):
                t = (left+right)//2
                p = t / (1 << 27)
                xy = ((1-p)*a + p*b)[None]
                drive = D.pen(xy)
                h = D.field(drive, 'full', 'f64')
                f = read(h, w, y)[0]
                q = read(quant(h), wt, y)[0]
                trials += 1
                op, iq = unique(ranked(f)), unique(ranked(q))
                if op == i:
                    left = t
                else:
                    right = t
                if op is None or iq is None or op == iq:
                    continue
                # A candidate found by a fast host screen must survive the actual native path.
                v, _, calls = trace(drive, 'hia48')
                count += calls
                verified = D.scores(archive, 'full', 'pen', drive, pin)[0]
                need(np.array_equal(verified, f))
                if not np.array_equal(h, v):
                    continue
                exact, gap, bound = q40_interval(h[0], w, y)
                if gap <= 2*bound or unique(exact) != op:
                    continue
                need(np.array_equal(read(quant(v), wt, y)[0], q))
                evidence = dict(prototype_indices=[first[i],first[j]], source_digits=[i,j],
                                step=step, numerator=t, denominator=1 << 27,
                                fp32_top=op, q24_top=iq, f32_scores=f.tolist(),
                                integer_scores_q48=q.tolist(), exact_dot_gap_q80=str(gap),
                                exact_dot_bound_q80=str(bound),
                                drive_sha256_be_f64=sha256(drive.astype('>f8').tobytes()).hexdigest())
                break
            if evidence:
                break
        if evidence:
            break
    return dict(witness=evidence, screened=trials, hia_scalar_calls=count, weight_fingerprint=pin,
                source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(), authority='DENY_ALL')


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1]) if len(sys.argv)==2 else ROOT/'knowledge_weights'),
                     indent=2, sort_keys=True))
