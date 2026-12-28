"""Execute locked prior-turn cells on one public source file at a time."""
import json
from pathlib import Path
import sys
import time
import numpy as np

from prefix import Q,root
from transfer_domain.dialogue import events
from transfer_domain.methods.context import fit
from transfer_domain.methods.context.inputs import matrix,batch,signed
from transfer_domain.methods.score import dev_files
from transfer_domain.recursive.fit import require,quant
from transfer_domain.score import decide

from .sparse_io import HERE,N,OFFSET,build,pack,trunc,examples


def head(repo):
    frozen = json.loads((fit.HERE/"frozen.json").read_bytes())
    corpus = json.loads((fit.HERE.parents[1]/"dialogue/frozen.json").read_bytes())
    require(root(corpus)==frozen["training"],"sources")
    h,b = np.zeros((N,N)),np.zeros((N,2))
    files = {}
    for name,sha,items in events.data(repo,"train"):
        files[name] = sha
        vs,y,_,_ = batch(items)
        x = matrix(vs)
        h += (x.T@x).toarray()
        b += x.T@np.eye(2)[y]
    signed.cache_clear()
    require(files==corpus["files"],"training file drift")
    h.flat[::N+1] += 4
    w = quant(np.linalg.solve(h,b))
    require(root(w.tolist())==frozen["heads"]["cross"]["weights"],"weight mismatch")
    return w


def rounded(x):
    z = x.copy()
    z.data = np.rint(z.data*Q).astype(np.int64)
    z.eliminate_zeros()
    return z


def check(x,w,z):
    ref = x@w
    # Input error <= 1/2 tick per occupied coordinate. Bias is exact.
    incidence = x.copy()
    incidence.data[:] = 1.
    error = 2.+.5*((incidence@np.abs(w))-np.abs(w[-1]))/Q
    delta = np.abs(ref-z)
    require((delta<=error).all(),"bound")
    gap = np.abs(z[:,0]-z[:,1])
    protected = gap>error.sum(axis=1)
    changed = decide(z)!=decide(ref)
    require(not (protected&changed).any(),"guard violation")
    return dict(protected=int(protected.sum()),withheld=int((~protected).sum()),
        changed=int(changed.sum()),unsafe_changes=int((changed&protected).sum()),
        ties=int((decide(z)<0).sum()),reference_ties=int((decide(ref)<0).sum()),
        max_bound=float(error.max()),max_delta=float(delta.max()))


def panel(run,w,repo,split):
    dev = split=="dev"
    parent = fit.HERE.parent if dev else fit.HERE.parents[1]/"dialogue"
    lock = json.loads((parent/"results.json").read_bytes())
    stream = dev_files(repo) if dev else events.data(repo,"test")
    files,ids,stats = {},[],{}
    nanos = dict(features=0,quantize=0,pack=0,csr=0,native=0,process=0)
    for name,sha,items in stream:
        files[name] = sha
        tick = time.perf_counter_ns()
        vs,y,g,keys = batch(items)
        x = matrix(vs)
        qtime = time.perf_counter_ns()
        fixed = rounded(x)
        start = time.perf_counter_ns()
        wire = pack(fixed,w)
        packed = time.perf_counter_ns()
        expected = trunc(fixed@w)
        scored = time.perf_counter_ns()
        log = run({name:(wire,expected.nbytes+5,0,expected)})
        finish = time.perf_counter_ns()
        nanos["features"] += qtime-tick
        nanos["quantize"] += start-qtime
        nanos["pack"] += packed-start
        nanos["csr"] += scored-packed
        nanos["native"] += log[0][2]
        nanos["process"] += finish-scored
        n = min(16,len(y))
        dense = trunc(fixed[:n].toarray()@w)
        require(np.array_equal(dense,expected[:n]),"dense audit")
        summary = dict(rows=len(y),scores=expected.size,correct=int((decide(expected)==y).sum()),
            dense_rows=n,terms=fixed.nnz,max_terms=int(np.diff(fixed.indptr).max()),
            bytes=len(wire),output=expected.nbytes,**check(x,w,expected))
        for k,v in summary.items():
            if k.startswith("max_"):
                stats[k] = max(stats.get(k,0),v)
            else:
                stats[k] = stats.get(k,0)+v
        ids.extend(keys)
    signed.cache_clear()
    require(files==lock["files"] and root(sorted(ids))==lock["roster" if dev else "test_roster"],
            "source drift")
    require(stats["bytes"]==OFFSET*len(files)+8*stats["terms"],"size")
    return dict(stats,packets=len(files),dialogues=len(ids),timing_ns=nanos)


def execute(chain,toolchain,compiler,repo):
    expected = json.loads((HERE/"sparse_checks.json").read_bytes())
    with build(chain,toolchain,compiler) as (run,meta,cost):
        require(meta==expected["meta"] and {k:c for k,c,t in run(examples())}==expected["status"],
                "release drift")
        w = head(repo)
        return dict(meta=root(meta),compile_ns=cost,weights=root(w.tolist()),
                    dev=panel(run,w,repo,"dev"),test=panel(run,w,repo,"test"))


if __name__=="__main__":
    print(json.dumps(execute(*map(Path,sys.argv[1:])),allow_nan=False,indent=2,sort_keys=True))
