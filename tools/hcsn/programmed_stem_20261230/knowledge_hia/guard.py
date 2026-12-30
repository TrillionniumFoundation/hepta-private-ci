"""Conditional top-class certificate for normalized, nearest-Q24 features.

An admissible vector shape and norm cannot authenticate the upstream generator.
The host must establish its identity and rounding contract separately.
"""
import json
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from knowledge_hia.profile_hia import D, HERE, ROOT, Q, need, prepare, quant, read
from knowledge_stem import compare as C

CAP = Q + 10
BOUND = 20*CAP + 100
THRESHOLD = 2*BOUND


def normalized(z):
    need(z.dtype == np.int64 and z.ndim == 2 and z.shape[1] == 384 and len(z) > 0)
    need((z >= -Q).all() and (z <= Q).all())
    n2 = (z*z).sum(1)
    need(np.all((Q-10)**2 <= n2) and np.all(n2 <= CAP**2))


def decide(scores):
    need(scores.dtype == np.int64 and scores.shape == (10,))
    best = np.argsort(scores, kind='stable')
    gap = int(scores[best[-1]]) - int(scores[best[-2]])
    return int(best[-1]) if gap > THRESHOLD else None


class Guard:
    def __init__(self, archive):
        models = prepare(archive)
        self.models = {}
        for mode, (w, y, pin) in models.items():
            q = quant(w)
            normalized(q)
            self.models[mode] = q, y, pin

    def one(self, mode, values_q24, expected_weight_fingerprint):
        need(mode in self.models)
        w, y, pin = self.models[mode]
        need(expected_weight_fingerprint == pin)
        need(type(values_q24) is list and len(values_q24) == 384)
        need(all(type(v) is int and -Q <= v <= Q for v in values_q24))
        x = np.array([values_q24], dtype=np.int64)
        normalized(x)
        scores = read(x, w, y)[0]
        return dict(leader=decide(scores), scores_q48=scores.tolist(), authority='DENY_ALL')


def run(data, archive):
    guard = Guard(archive)
    frozen = {}
    for name, expected in {
        'RESULTS.json':'fc7a31c8796a2c6dde6bc6f691fa1bb946686eba8e5e3ec0c6d05282b7855afb',
        'EXAMPLES.json':'26ddccb127b7cd93d73ac14df41b26ef818216908ab993a01d95146d87f7126e',
    }.items():
        raw = (HERE/name).read_bytes()
        need(sha256(raw).hexdigest()==expected)
        frozen[name] = json.loads(raw)
    for ex in frozen['EXAMPLES.json']['examples']:
        r = guard.one(ex['mode'], ex['values_q24'], ex['weight_fingerprint'])
        need(r['leader']==ex['leader'] and r['scores_q48']==ex['scores_q48'])
    v, pin = ex['values_q24'], ex['weight_fingerprint']
    rejected = 0
    for w, p in ((v[1:], pin), ([True]+v[1:], pin), ([Q+1]+v[1:], pin),
                 ([-Q-1]+v[1:], pin), ([0]*384, pin), ([Q]*384, pin), (v, '0'*64)):
        try:
            guard.one(ex['mode'], w, p)
        except ValueError:
            rejected += 1
    need(rejected == 7)
    for delta, answer in [(0, None), (THRESHOLD, None), (THRESHOLD+1, 0)]:
        need(decide(np.array([delta]+[0]*9, dtype=np.int64)) == answer)
    from knowledge_hia import boundary
    b = boundary.run(archive)
    need(b == json.loads((HERE/'BOUNDARY.json').read_bytes()))
    witness = b['witness']
    path, _ = D.pen_cell.prototypes(False)
    left, right = path[witness['prototype_indices']]
    p = witness['numerator']/witness['denominator']
    drives = D.pen(((1-p)*left + p*right)[None])
    h = D.field(drives, 'full', 'hia48')
    r = guard.one('pen', quant(h[0]).tolist(), b['weight_fingerprint'])
    need(r['leader'] is None and r['scores_q48']==witness['integer_scores_q48'])
    a, ma = C.panel(data)
    b, mb, _ = C.reserve(data, ma)
    result = {}
    for name, rows, meta in [('prior', a, ma), ('reserve', b, mb)]:
        reference = frozen['RESULTS.json']['groups'][name]
        need(reference['meta_sha256'] == C.tag(C.encode(meta)))
        inputs = {'pen':D.pen(np.stack([r.pen for r in rows])/50.-1),
                  'optical':D.optical(np.stack([r.optical for r in rows])),
                  'voice':D.voice([r.voice for r in rows])}
        ranks, outcomes = {}, {}
        for mode, u in inputs.items():
            w, y, _ = guard.models[mode]
            h = D.field(u, 'full', 'hia48')
            z = quant(h)
            normalized(z)
            scores = read(z, w, y)
            gap = np.diff(np.sort(scores, axis=1)[:, -2:], axis=1).ravel()
            safe = [decide(x) for x in scores]
            ranks[mode] = [list(C.ranked(x)) for x in scores]
            need(all(t is None or t == C.unique(v) for t, v in zip(safe, ranks[mode], strict=True)))
            outcomes[mode] = dict(n=len(z), min_gap_q48=int(gap.min()), abstained=safe.count(None))
        need(C.tag(C.encode(ranks))==reference['arms']['f64']['rank_digest'])
        result[name] = outcomes
    return dict(groups=result, threshold_q48=THRESHOLD, examples=3, invalid_rejected=rejected,
                boundary_rejected=True, threshold_cases=3, authority='DENY_ALL',
                source_sha256=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__ == '__main__':
    data, archive = map(Path, sys.argv[1:]) if len(sys.argv)==3 else (ROOT/'data', ROOT/'knowledge_weights')
    print(json.dumps(run(data, archive), indent=2, sort_keys=True))
