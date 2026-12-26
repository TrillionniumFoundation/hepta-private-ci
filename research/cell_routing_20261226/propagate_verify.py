"""Rebuild all missing-step paths by matrix operations outside the Rust implementation."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from edit_input import dataset,projected
from edit_verify import ONE
from memory_verify import operator
from prefix import HERE,require
from talk_stream import spread

STORAGE = ("Continuous","PerStep")
D = 257
FILES = ("PROPAGATE_PLAN.md","propagate.rs","propagate_install.py","propagate_verify.py",
         "memory.rs","mentor_probe.rs","edit_input.py","memory_verify.py")


def paths(u,y,groups,stepwise):
    n = len(groups)
    w = np.zeros((n+1,u.shape[1]))
    # Last row is the original. All others omit one update, each at its own fixed time.
    plain = np.zeros_like(w[:-1])
    projected_error = np.zeros_like(plain)
    for j,ids in enumerate(groups):
        a = u[ids]
        left = operator(a)
        prev = w[-1].copy()
        update = ((y[ids]-.5)-w@a.T)@left.T
        update[j] = 0
        w += update
        if stepwise:
            w = np.rint(w*ONE)/ONE
        if j:
            projected_error[:j] -= (projected_error[:j]@a.T)@left.T
        projected_error[j] = plain[j] = w[-1]-prev
    return w[:-1],w[-1]-plain,w[-1]-projected_error


def measure(u,reference,candidates,held):
    # The two outputs are symmetric around 1/2. Q24 dot products are exact for integer features.
    def gap(w):
        return 2*np.rint(ONE*w).astype(np.int64)@u.T
    target = gap(reference)
    margin = np.min(abs(target),axis=1)
    out = []
    for w in candidates:
        test = gap(w)
        flips = (target>=0)!=(test>=0)
        diff = (np.rint(ONE*w)-np.rint(ONE*reference)).astype(np.int64)
        out.append(dict(norm=np.sqrt(2)*np.linalg.norm(reference-w,axis=1),
                        words=2*np.count_nonzero(diff,axis=1),word_linf=np.max(abs(diff),axis=1),
                        flips=flips.sum(axis=1),hold_flips=flips[:,held].sum(axis=1),
                        max_gap=np.max(abs(target-test),axis=1),minimum_margin=margin))
    return out


def batch(raw,root):
    x,y,g,orders = dataset(root)
    u = np.column_stack([projected(x,256),np.ones(len(y),np.int64)])
    mismatches = [Counter() for _ in STORAGE]
    errors = [0.,0.]
    lengths = []
    require(len(raw)==8192 and u.shape==(230,D),"scope")
    for i,order in enumerate(orders):
        blocks = [np.where(g==j)[0] for j in order[:32]]
        rows = sum(map(len,blocks))
        lengths.append(rows)
        held = ~np.isin(g,order[:32])
        for m,mode in enumerate(STORAGE):
            offset = 64*i+32*m
            w0,w1,w2 = paths(u,y,blocks,m==1)
            result = measure(u,w0,[w1,w2],held)
            for j,ids in enumerate(blocks):
                record = raw[offset+j]
                require(record["index"]==i and record["storage"]==mode
                        and record["rows"]==rows and record["deleted"]==len(ids)
                        and record["steps_left"]==31-j,"order")
                require(record["typed_residual"]<1e-9,"feasibility")
                for k,method in enumerate(result):
                    for name,values in method.items():
                        expect = values[j]
                        observed = record[name] if name=="minimum_margin" else record[name][k]
                        if name=="norm":
                            errors[m] = max(errors[m],float(abs(expect-observed)))
                        elif expect!=observed:
                            mismatches[m][str(k)+"_"+name] += 1
                budget = (31-j)*np.sqrt(2*D)/ONE if m else 0.
                require(record["norm"][1]<=budget+1e-9,"conditional norm allowance")
    return dict(difference_counts=[dict(v) for v in mismatches],
                max_norm_difference=errors,
                rows_per_order=spread(lengths),
                numeric_basis_bytes=spread([n*8*D for n in lengths]),
                numeric_history_bytes=33*2*8*D)


def summarize(rows):
    methods = {}
    for k,name in enumerate(("subtract","propagate")):
        d = {}
        for key in ("norm","words","word_linf","flips","hold_flips","max_gap"):
            a = [r[key][k] for r in rows]
            d[key] = {**spread(a),"total":sum(a),"positive":sum(x>0 for x in a)}
        methods[name] = d
    return dict(n=len(rows),methods=methods,margin=spread([r["minimum_margin"] for r in rows]),
                near=sum(r["near"] for r in rows),outside_changes=sum(r["certified_disagreements"] for r in rows),
                residual_max=max(r["typed_residual"] for r in rows))


def main(root,path):
    data = path.read_bytes()
    rows = json.loads(data)
    diagnostic = batch(rows,root)
    summary = {}
    for mode in STORAGE:
        sub = [a for a in rows if a["storage"]==mode]
        groups = {}
        for n in range(32):
            group = [r for r in sub if r["steps_left"]==31-n]
            require(len(group)==128,"omitted step")
            groups[str(n+1)] = {k:[sum(r[k][j] for r in group) for j in (0,1)]
                                for k in ("words","flips","hold_flips")}
        summary[mode] = dict(all=summarize(sub),last=summarize([r for r in sub if not r["steps_left"]]),
                             position=groups)
    print(json.dumps(dict(native=sha256(data).hexdigest(),verification=diagnostic,report=summary,
                          files={p:sha256((HERE/p).read_bytes()).hexdigest() for p in FILES}),
                     sort_keys=True,indent=2))


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:]))
