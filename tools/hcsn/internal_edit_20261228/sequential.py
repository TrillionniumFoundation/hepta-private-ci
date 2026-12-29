"""Write a sequence of internal matrix edits. Read all addresses after every edit."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from time import monotonic

import numpy as np

from .local import (SIZES,ALPHABET,CONTRAST,dct_basis,Reader,levels,linear,scan)
from .weights import DRIVE
from ..semantic_stem_20261228.fields import compile_field


def sha(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def execute(model):
    d = model.cfg.width
    vocab,writes = compile_field()
    n = len(vocab)
    start = monotonic()
    count = n+32
    c = dct_basis(d)
    k = c[:,40:40+count]
    u = np.zeros((count,1,32),np.float32)
    u[:,:,4:8] = 1
    h = linear(u,*model.pair('input_projection'))
    h += (math.sqrt(12*d)/8*k.T[:,None]).astype('<f4')
    z = h/np.sqrt((h*h).mean(axis=-1,keepdims=True)+model.cfg.rms_eps)
    clock = linear(z,*model.pair('blocks.0.time'))
    w,b = model.pair('blocks.0.drive')
    j = np.arange(d)
    lane,sgn = j//2%4,(1-2*(j%2)).astype(np.float32)
    time = np.where(j%16<8,.9,.1)
    read = (np.eye(4)[:,lane]*sgn*time/(2*CONTRAST*(d//16))).astype('<f4')
    centers = levels()
    def probe(matrix):
        state,_ = scan(linear(z,matrix,b),clock)
        scores = state[:,0]@read.T
        if not np.isfinite(scores).all():
            raise ArithmeticError('nonfinite output')
        nearest = abs(scores[:,:,None]-centers)
        return ALPHABET[nearest.argmin(axis=2)],float(np.max(nearest.min(axis=2)))

    def project(y):
        idx = np.searchsorted(ALPHABET,y)
        if (idx>=len(ALPHABET)).any() or not np.array_equal(ALPHABET[idx],y):
            raise ValueError('output outside the finite code')
        return DRIVE[idx].astype(float)

    # Record sparse compact journal entries. Index and signs determine every row.
    def apply(matrix,item,undo=False):
        idx,delta = item
        if undo:
            matrix[idx] -= delta
        else:
            matrix[idx] += delta

    table = np.zeros((n,4),np.float32)
    active = w.copy()
    held,free,unrelated,peak = 0,0,0,0.
    outputs = []
    journal = []
    prefix_digests = []
    history = []
    for step,edit in enumerate(writes):
        old = table.copy()
        table += edit
        diff = project(table)-project(old)
        changed = np.flatnonzero((edit!=0).any(axis=0))
        if step and len(changed)!=1:
            raise ValueError('single destination lane expected')
        delta = (diff.T@k[:,:n].T/math.sqrt(.75*d)).astype('<f4')
        for col in changed:
            indices = np.flatnonzero(lane==col)
            change = sgn[indices,None]*delta[col]
            apply(active,(indices,change))
            journal.append((int(col),delta[col].copy()))
        decoded,dist = probe(active)
        before = old!=0
        same = edit==0
        held += int(((decoded[:n]!=old)&before&same).sum())
        free += int(((decoded[:n]!=old)&~before&same).sum())
        unrelated += int(np.count_nonzero(decoded[n:]))
        peak = max(peak,dist)
        outputs.append(decoded.copy())
        prefix_digests.append(sha(active))
        history.append([int(step),int((edit!=0).sum()),int((decoded[:n]!=table).sum())])
        if step==0:
            seed = active.copy()
            seed_entries = len(journal)
    # Establish the difference between allocating once and repeated rounding.
    full = (project(table).T@k[:,:n].T/math.sqrt(.75*d)).astype('<f4')
    exact = w+sgn[:,None]*full[lane]
    final_difference = dict(nonidentical=int((active!=exact).sum()),
                            max_abs=float(abs(active-exact).max()),canonical_sha=sha(exact))
    # Reverse subtract is only a numerical control. It is not exact undo.
    for col,row in reversed(journal[seed_entries:]):
        indices = np.flatnonzero(lane==col)
        apply(active,(indices,sgn[indices,None]*row),True)
    restored,err = probe(active)
    inverse = dict(nonidentical=int((active!=seed).sum()),max_abs=float(abs(active-seed).max()),
                   decoded_errors=int((restored!=outputs[0]).sum()),peak_level_error=err)
    # Reload from immutable parent and replay seed journal. Verify bytes and outputs.
    active = w.copy()
    for col,row in journal[:seed_entries]:
        indices = np.flatnonzero(lane==col)
        apply(active,(indices,sgn[indices,None]*row))
    backed,_ = probe(active)
    if sha(active)!=prefix_digests[0] or not np.array_equal(backed,outputs[0]):
        raise ArithmeticError('seed replay failed')
    values = np.stack(outputs)
    result = dict(size=model.size,seconds=monotonic()-start,parent=model.identity,
                  input_count=count,epochs=len(writes),query_total=len(writes)*count,
                  table_outputs=len(writes)*table.size,table_errors=sum(r[2] for r in history),
                  blank_errors=unrelated,unchanged_installed_errors=held,unchanged_empty_errors=free,
                  peak_nearest_distance=peak,final_incremental_vs_fused=final_difference,
                  reverse_subtracted=inverse,rebase_equal=True,seed_matrix=sha(active),
                  full_matrix=prefix_digests[-1],journal_entries=len(journal),
                  value_sha=sha(values),history=history)
    arrays = dict(values=values,fingerprints=prefix_digests,
                  lanes=[x[0] for x in journal],deltas=np.stack([x[1] for x in journal]))
    return result,arrays


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('models',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    for size in a.sizes:
        with Reader(a.models/size) as m:
            stats,arrays = execute(m)
        np.savez_compressed(a.output/(size+'.npz'),**arrays)
        print(json.dumps(stats,allow_nan=False),flush=True)
