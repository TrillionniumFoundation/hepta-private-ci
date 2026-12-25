"""Replay blind numerical offers through the checked additive HIA binaries before scoring."""
import time
import os
from pathlib import Path

import numpy as np
import torch

from sure_edit import (Replay, BOUNDS, choose, read, file_hash, output, peak, layout,
                       CASES, NAMES, settlement, Q)
from exposure_check import ready, table, check, REFUSE


def debit_sequence(debit, squares, balance, start, after, span):
    check(len(start) == len(after) and
          min(start.min(),after.min()) >= 0 and max(start.max(),after.max()) <= span)
    backwards = after < start
    before = np.where(backwards,span-start,start)
    moved = np.where(backwards,span-after,after)
    for j,(low,high) in enumerate(zip(squares[before].tolist(),squares[moved].tolist()),1):
        balance = debit(balance,low,high)
        if balance == REFUSE:
            return REFUSE, j
    return balance, len(start)


@torch.no_grad()
def run(w,source,model,dst,phase):
    begin = time.monotonic()
    files = ["exposure_replay.py","exposure_check.py","exposure_parts.py","exposure.py",
             "squares.hia","squares-build.json","holdback.hia","holdback-build.json",
             "sure_edit.py","sure_math.py","sure-edit-"+phase+".json","terminal-edit-training.json",
             "ticks-training.json","blend-training.json"]
    check(phase in ("training","evaluation"))
    out = w/("exposure-"+phase+".json")
    check(not out.exists())
    baseline = read(w/files[10])
    check(all(file_hash(w/p)==h for p,h in baseline["sources"].items()))
    params = w/"terminal-edit.npz"
    check(read(w/files[11])["edits"] == file_hash(params))
    seed = read(w/files[13])["plans"]["signal_fixed_0"]["choices"][2]["units"]
    book = read(w/files[12])["decisions"]["signal_fixed_0"]["order"]
    with np.load(params, allow_pickle=False) as f:
        edits = [f["plain2"+str(i)] for i in range(3)]
    obj = Replay(w,source,model,dst,phase)
    previous = Path.cwd()
    try:
        os.chdir(w)
        lib = {k:ready(k,Path("terminal-"+k+"-74.so")) for k in ("squares","holdback")}
    finally:
        os.chdir(previous)
    debit = lib["holdback"]
    values = np.array(table(lib["squares"]),np.int64)
    calls = dict(success=0, failure=0, copy=0)
    trace = {k:[[0]*6 for _ in range(3)] for k in NAMES}
    service = 0.
    for j in range(8):
        observed, _, groups, *_ = choose(obj,j,book,seed,edits)
        clock = time.monotonic()
        for i,mask in enumerate(layout()):
            lo,hi = BOUNDS[i]
            span = hi-lo
            for code, credit, rows, offers in groups[i]:
                gap = abs(code[~mask]-observed[i][~mask])
                check(gap.max() <= span and int(values[gap].sum()) == credit)
                calls["copy"] += len(gap)
                start = code[mask]-lo
                for k, (share,cost,d) in rows.items():
                    end = offers[k]-lo
                    # Absolute-code rounding is unchanged by the even bias 32768.
                    selected = settlement(start,end,0,share,Q)
                    check(np.array_equal(selected,start+d))
                    left,n = debit_sequence(debit,values,credit,start,selected,span)
                    check(left == credit-cost and n == len(start))
                    calls["success"] += n
                    if share < Q:
                        next_code = settlement(start,end,0,share+1,Q)
                        refusal,m = debit_sequence(debit,values,credit,start,next_code,span)
                        check(refusal == REFUSE)
                        calls["failure"] += m
                    vals = (1,int(np.any(start!=end)),int(np.any(d)),int(share<Q),int(share==0),int(share))
                    trace[k][i] = [x+y for x,y in zip(trace[k][i],vals)]
        service += time.monotonic()-clock
        print("priced",phase,j+1,calls,flush=True)
    keys = ("offers","nontrivial","moved","partial","zero","units")
    counts = {k:[dict(zip(keys,t)) for t in v] for k,v in trace.items()}
    check(counts==baseline["counts"])
    obj.verify()
    output(out,dict(phase=phase, n=8, calls=calls, offers=counts, squares=65535,
           service=service, seconds=time.monotonic()-begin, peak_kib=peak(),
           sources={k:file_hash(w/k) for k in files}))
