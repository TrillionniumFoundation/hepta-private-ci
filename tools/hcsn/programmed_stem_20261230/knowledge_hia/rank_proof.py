"""Refine exact-dot bounds only on rows where the coarse norm bound is inconclusive."""
import json
from hashlib import sha256
from pathlib import Path
from math import isqrt
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from knowledge_hia.profile_hia import D, ENGINE, HERE, Q, ROOT, need, prepare, quant, read, trace
from knowledge_stem import compare as C


def q40_interval(vec, w, labels):
    # Python arbitrary integers. Each 40-bit dyadic approximation has L2 error < 10/S.
    scale = 1 << 40
    x = np.rint(vec.astype(float)*scale).astype(np.int64).tolist()
    a = np.rint(w.astype(float)*scale).astype(np.int64).tolist()
    cap = isqrt(max(sum(t*t for t in r) for r in [x]+a)) + 1
    bound = 20*cap + 100
    values = [sum(u*v for u, v in zip(x, r, strict=True)) for r in a]
    s = [max(score for score, label in zip(values, labels, strict=True) if label == k)
         for k in range(10)]
    gap = min(v-u for u, v in zip(sorted(s)[:-1], sorted(s)[1:], strict=True))
    return tuple(2*sum(v > t for t in s) +
            sum(v == t for t in s) - 1 for v in s), gap, bound


def row_bounds(archive, k, drive, model, reference):
    w, y, pin = model
    x, _, calls = trace(drive, 'hia48')
    f = D.field(drive, 'full', 'f64')
    need(np.array_equal(x, f))
    a, b = quant(x), quant(w)
    integers = read(a, b, y)
    fp = D.scores(archive, 'full', k, drive, pin)
    need(all(C.ranked(i) == C.ranked(j) for i, j in zip(integers, fp, strict=True)))
    gap = np.diff(np.sort(integers, axis=1), axis=1).min(1)
    maximum = max(int((z*z).sum(1).max()) for z in (a, b))
    coarse = 20*(isqrt(maximum)+1) + 100
    need(coarse == reference['exact_dot_q24_bound']['hia48']['abs_score_error_q48_le'])
    unresolved = np.flatnonzero(gap <= 2*coarse)
    extra = []
    for i in unresolved:
        ranks, gap80, bound80 = q40_interval(x[i], w, y)
        extra.append(dict(gap_q80=str(gap80), bound_q80=str(bound80),
                          certified=gap80 > 2*bound80, matches_integers=ranks==C.ranked(integers[i])))
    return dict(n=len(x), hia_calls=calls, coarse=len(x)-len(extra), refined=extra,
                certified_match=len(x)-len(extra)+sum(t['certified'] and t['matches_integers'] for t in extra))


def run(data, archive):
    original = (HERE/'RESULTS.json').read_bytes()
    need(sha256(original).hexdigest()=='fc7a31c8796a2c6dde6bc6f691fa1bb946686eba8e5e3ec0c6d05282b7855afb')
    models = prepare(archive)
    a, ma = C.panel(data)
    b, mb, _ = C.reserve(data, ma)
    result = {}
    for name, rows, meta in [('prior', a, ma), ('reserve', b, mb)]:
        orig = json.loads(original)['groups'][name]
        need(C.tag(C.encode(meta)) == orig['meta_sha256'])
        inputs = {'pen':D.pen(np.stack([r.pen for r in rows])/50.-1),
                  'optical':D.optical(np.stack([r.optical for r in rows])),
                  'voice':D.voice([r.voice for r in rows])}
        result[name] = {k:row_bounds(archive, k, inputs[k], models[k], orig['diagnostics'][k])
                        for k in D.MODES}
    return dict(groups=result, source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                original_sha256=sha256(original).hexdigest(), authority='DENY_ALL')


if __name__ == '__main__':
    data, archive = map(Path, sys.argv[1:]) if len(sys.argv)==3 else (ROOT/'data', ROOT/'knowledge_weights')
    print(json.dumps(run(data, archive), indent=2, sort_keys=True))
