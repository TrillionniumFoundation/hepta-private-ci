"""No label or domain joins. Inputs are a list of strings only."""
import argparse
import json
from pathlib import Path
from time import monotonic

import numpy as np

from .fields import compile_field, compact, decide, digest, project, signals, traces
from ..renewal_evidence_20261228.runtime import Reader


def dense(model, x, reset=False):
    h, heads, _ = model.forward(x, reset=reset)
    assert len(model.used)==len(model.tensors)
    w = project(model.size)
    return h[:, -1] @ w.T, 2*heads['PRED'][:, -1]-1


def predict(model_root, texts, dst, sizes):
    if not isinstance(texts, list) or not texts or not all(isinstance(t,str) for t in texts):
        raise ValueError("nonempty list of strings required")
    dst.mkdir(parents=True, exist_ok=False)
    vocab, writes = compile_field()
    raw = traces(texts, vocab, writes)
    v = np.clip(raw, -1., 1.).reshape(-1, 16)
    patterns, inv = np.unique(v, return_inverse=True, axis=0)
    rows = inv.reshape(raw.shape[:2])
    x = signals(patterns.reshape(-1, 4, 4))
    slim = compact(x)
    np.savez(dst/'lexicon.npz', vocab=vocab, edits=writes)
    base = dict(reject=np.zeros_like(rows,dtype=np.int8),
                sum_weak=decide(raw.sum(axis=2), .5, .5),
                sum=decide(raw.sum(axis=2), 1., .5),
                compact=decide(slim)[rows])
    np.savez(dst/'controls.npz', **base)
    final = writes.sum(axis=0)
    replay = final.copy()
    for change in writes[:0:-1]:
        replay -= change
    if not np.array_equal(replay,writes[0]):
        raise ArithmeticError("rollback failed")
    facts = dict(requests=len(texts), prefixes=len(writes), patterns=len(x),
                 final_patterns=len(np.unique(rows[-1])), queries=int(rows.size),
                 terms=len(vocab), live_coefficients=final.size, nonzero=int(np.count_nonzero(final)),
                 seed=digest(writes[0]), final=digest(final), rollback=digest(replay),
                 writes=[int(np.count_nonzero(d)) for d in writes],
                 no_evidence=int((raw[-1]==0).all(axis=(1,2)).sum()),
                 coefficient_history=digest(writes))
    (dst/'table.json').write_text(json.dumps(facts, indent=2)+'\n')
    print(json.dumps(facts), flush=True)
    for size in sizes:
        w = project(size)
        start = monotonic()
        with Reader(model_root/size) as model:
            # States are local to a query. No carry between items or prefixes.
            batches = [dense(model, x[i:i+768]) for i in range(0,len(x),768)]
            scores, plain = [np.concatenate(part, axis=0) for part in zip(*batches)]
            # Every final bin is exactly the same empty observation. At reset,
            # this is the entire receptive field, so it suffices to evaluate once.
            if not (x[:, -1, :]==x[0,-1]).all():
                raise ValueError("non-neutral query")
            cold = dense(model, x[:1, -1:], True)[0]
            meta = dict(size=size, elapsed_seconds=monotonic()-start, parent=model.identity,
                        readout=digest(w), readout_count=w.size, readout_rank=int(np.linalg.matrix_rank(w)),
                        score_hash=digest(scores), used_tensors=len(model.used),
                        tensor_count=len(model.tensors), dense_positions=4*len(x)+1,
                        compact_max_abs=float(abs(scores-slim).max()),
                        reset_score=cold.tolist(), unique_changed_vs_compact=int(
                            (decide(scores)!=decide(slim)).sum()))
            np.savez(dst/(size+'.npz'), predictions=decide(scores)[rows],
                     parent_head=decide(plain)[rows], reset=np.full_like(rows,int(decide(cold)[0])),
                     scores=scores, indices=rows, readout=w)
            (dst/(size+'.json')).write_text(json.dumps(meta,indent=2)+'\n')
            print(json.dumps(meta),flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models', type=Path)
    parser.add_argument('requests', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('sizes', nargs='+', choices=['0.1B','0.5B','1B'])
    a = parser.parse_args()
    predict(a.models, json.loads(a.requests.read_bytes()), a.out, a.sizes)
