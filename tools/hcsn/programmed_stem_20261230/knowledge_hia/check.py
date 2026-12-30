"""Finite numerical replay, including all ten classes and tie-aware ranks."""
from hashlib import sha256
from math import isqrt
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from knowledge_hia.profile_hia import (BRANCHES, D, ENGINE, H, HERE, Q, ROOT, need, prepare,
                                        profiles, quant)
from knowledge_stem import compare as C


def intervals(f):
    """Exact enclosure on a 2^-48 grid for stored F32 scores or signed Q48 integers."""
    if f.dtype.kind == 'i':
        return f, f
    need(f.dtype == np.float32 and np.isfinite(f).all() and np.max(abs(f)) < 4)
    scaled = np.ldexp(f.astype(np.float64), 48)
    return np.floor(scaled).astype(np.int64), np.ceil(scaled).astype(np.int64)


def compare_scores(old, new):
    """A posteriori per-row certificate. No real-number inference from a BLAS assumption."""
    a, b = intervals(old)
    c, d = intervals(new)
    eps = np.maximum(np.abs(b - c), np.abs(d - a)).max(1)
    order = np.argsort(old, axis=1, kind='stable')
    g = np.take_along_axis(a, order, 1)[:, 1:] - np.take_along_axis(b, order, 1)[:, :-1]
    certified_top = g[:, -1] > 2*eps
    certified_rank = g.min(1) > 2*eps
    left = [C.ranked(s) for s in old]
    right = [C.ranked(s) for s in new]
    top_change = [C.unique(x) != C.unique(y) for x, y in zip(left, right, strict=True)]
    rank_change = [x != y for x, y in zip(left, right, strict=True)]
    need(not np.any(certified_top & top_change) and not np.any(certified_rank & rank_change))
    return dict(top_changed=sum(top_change), rank_changed=sum(rank_change),
                top_certified=int(certified_top.sum()), rank_certified=int(certified_rank.sum()),
                max_delta_q48_ceiling=int(eps.max()), min_top_gap_q48_floor=int(g[:, -1].min()),
                min_adjacent_gap_q48_floor=int(g.min()),
                top_ties=sum(C.unique(x) is None for x in right))


def pure_quantization(v, w, out):
    """Analytic upper bound vs exact dot on the unquantized F32 operands."""
    n2 = max(int(np.max((x*x).sum(1))) for x in (v, w))
    cap = isqrt(n2) + 1
    bound = 20*cap + 100
    gaps = np.diff(np.sort(out, axis=1), axis=1)
    return dict(max_quantized_integer_norm_ceiling=cap, abs_score_error_q48_le=bound,
                top_certified=int((gaps[:, -1] > 2*bound).sum()),
                rank_certified=int((gaps.min(1) > 2*bound).sum()))


def sensor(archive, models, mode, x):
    scores, stats, vectors = profiles(archive, mode, x, models[mode])
    w = quant(models[mode][0])
    diag = dict(states=stats, against_f64={name:compare_scores(scores['f64'], scores[name])
                                         for name in BRANCHES[1:]},
                after_qinput=compare_scores(scores['hia48'], scores['hia48_qinput']),
                after_qweights=compare_scores(scores['hia48_qinput'], scores['hia48_integer']),
                state_precision=compare_scores(scores['hia48_integer'], scores['hia24_integer']),
                exact_dot_q24_bound={name:pure_quantization(vectors[name], w, scores[name+'_integer'])
                                     for name in ('hia48', 'hia24')})
    return scores, diag


def evaluate(archive, models, rows, meta, reference):
    need(len(rows) == len(meta) == reference['n'])
    meta_id = C.tag(C.encode(meta))
    need(meta_id == reference['metadata_digest'])
    original = reference['arms']['full']
    x = {'pen':D.pen(np.stack([r.pen for r in rows])/50.-1),
         'optical':D.optical(np.stack([r.optical for r in rows])),
         'voice':D.voice([r.voice for r in rows])}
    outputs, diagnostics = {}, {}
    for k in D.MODES:
        outputs[k], diagnostics[k] = sensor(archive, models, k, x[k])
    arms = {}
    for arm in BRANCHES:
        ranks = {k:[list(C.ranked(s)) for s in outputs[k][arm]] for k in D.MODES}
        details, leaders = C.tally(ranks, meta)
        scores = {k:dict(correct=v['correct'], undecided=v['undecided']) for k,v in details.items()}
        accepted, correct = 0, 0
        for i, row in enumerate(meta):
            three = [leaders[k][i] for k in D.MODES]
            if three[0] is not None and len(set(three)) == 1:
                accepted += 1
                correct += int(three[0] == row[0])
        digest = C.tag(C.encode(ranks))
        if arm == 'f64':
            need(original['rank_digest'] == digest and original['sensors'] == details)
            need(original['controls']['aligned']['correct'] == correct)
        arms[arm] = dict(rank_digest=digest, sensors=scores,
                         aligned=dict(correct=correct, wrong=accepted-correct, rejected=len(rows)-accepted))
    return dict(n=len(rows), meta_sha256=meta_id, arms=arms, diagnostics=diagnostics)


def run(data, archive):
    models = prepare(archive)
    ref = json.loads((ENGINE/'knowledge_stem/COMPARISON.json').read_bytes())
    a, ma = C.panel(data)
    b, mb, digest = C.reserve(data, ma)
    need(ref['reserve_audio_sha256'] == digest)
    groups = {name:evaluate(archive, models, rows, meta, ref[name])
              for name, rows, meta in [('prior', a, ma), ('reserve', b, mb)]}
    calls = sum(v['hia_scalar_calls'] for r in groups.values() for d in r['diagnostics'].values()
                for v in d['states'].values())
    need(calls == 2*980*3*2*8*16*27)
    for k, v in prepare(archive).items():
        need(v[2] == models[k][2])
    source = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in
              ('check.py', 'examples.py', 'profile_hia.py', 'PROTOCOL_ZH.md', 'EXAMPLES.json')}
    return dict(source=source, modes=len(H.positive_grid()[0]), hia_calls=calls, groups=groups,
                archive_fingerprints={k:v[2] for k,v in models.items()},
                q24_absolute_dot_accumulator_limit=384*Q*Q, numpy=np.__version__,
                hia_native=[H.ELF_SHA,H.ASM_SHA,H.CORE_SHA], authority='DENY_ALL')


if __name__ == '__main__':
    data, archive = map(Path, sys.argv[1:]) if len(sys.argv)==3 else (ROOT/'data', ROOT/'knowledge_weights')
    print(json.dumps(run(data, archive), sort_keys=True, indent=2, allow_nan=False))
