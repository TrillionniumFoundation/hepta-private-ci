"""Independent scalar integer checks and per-digit diagnostics. Same two panels only."""
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from knowledge_distill.check import (C, D, ENGINE, HERE, LOCK, MODES, Q, REFERENCE, ROOT,
                                      compress, need, quant, sha)
from knowledge_distill.readout import opened, read


def details(name, rows, meta, keys, models, reference, results):
    y = np.array([row[0] for row in meta])
    need(C.tag(C.encode(meta))==reference['metadata_digest'])
    inputs = {'pen':D.pen(np.stack([r.pen for r in rows])/50.-1),
              'optical':D.optical(np.stack([r.optical for r in rows])),
              'voice':D.voice([r.voice for r in rows])}
    fields = {k:quant(D.field(u,'full','f64')) for k,u in inputs.items()}
    out = {}
    original = {}
    for count in range(5):
        label = 'gain'+str(count) if count else 'all'
        ranks, per_digit, top = {}, {}, {}
        for mode in MODES:
            w, labels = models[mode]
            if not count:
                z = fields[mode] @ w.T
                scores = np.stack([z[:,labels==d].max(1) for d in range(10)],1)
                original[mode] = scores
            else:
                scores = np.array([read(keys, mode, v, count)['scores_q48']
                                   for v in fields[mode].tolist()],np.int64)
                need(np.all(scores <= original[mode]))
            ranks[mode] = [list(C.ranked(a)) for a in scores]
            top[mode] = np.array([C.unique(r) for r in ranks[mode]])
            right = [int(np.sum((y==d)&(top[mode]==d))) for d in range(10)]
            gold_rank2 = np.array([18-r[d] for r,d in zip(ranks[mode], y, strict=True)])
            need(not np.any(gold_rank2 % 2))
            rank_histogram = np.bincount(gold_rank2//2,minlength=10).tolist()
            need(sum(right)==rank_histogram[0])
            per_digit[mode] = dict(correct=right, target_rank_histogram=rank_histogram)
        need(C.tag(C.encode(ranks)) == results[name]['ranks_sha256'][label])
        vote = np.stack([top[k] for k in MODES])
        wrong = (vote == vote[0]).all(0) & (vote[0] != y)
        errors = [[int(i),int(y[i]),int(vote[0,i])] for i in np.flatnonzero(wrong)]
        need(len(errors)==results[name]['agreed'][label][1])
        out[label] = dict(modes=per_digit, wrong_consensus=errors)
    return out


def run(data, archive):
    keys = opened(HERE, LOCK)
    results = json.loads((HERE/'RESULTS.json').read_text())
    need(results['lock']==LOCK)
    models, _, _, _ = compress(archive)
    ref = (ENGINE/'knowledge_stem/COMPARISON.json').read_bytes()
    need(sha(ref)==REFERENCE)
    ref = json.loads(ref)
    a, ma = C.panel(data)
    b, mb, digest = C.reserve(data,ma)
    need(ref['reserve_audio_sha256']==digest)
    v = [0]*384
    need(read(keys,'voice',v,4)['leader'] is None)
    for n, m, x in [(0,'voice',v),(5,'voice',v),(True,'voice',v),(1,'other',v),
                    (1,'voice',v[1:]),(2,'voice',[True]+v[1:]),
                    (3,'voice',[Q+1]+v[1:]),(4,'voice',[-Q-1]+v[1:])]:
        try:
            read(keys,m,x,n)
        except ValueError:
            continue
        raise ArithmeticError('invalid control passed')
    return dict(lock=LOCK, scalar_predictions=4*3*980, negative_controls=8,
                tied_zero_rejected=True, source_sha256=sha(Path(__file__).read_bytes()),
                authority='DENY_ALL',
                prior=details('prior',a,ma,keys,models,ref['prior'],results),
                reserve=details('reserve',b,mb,keys,models,ref['reserve'],results))


if __name__ == '__main__':
    data, archive = map(Path,sys.argv[1:]) if len(sys.argv)==3 else (ROOT/'data',ROOT/'knowledge_weights')
    print(json.dumps(run(data,archive),sort_keys=True,separators=(',',':')))
