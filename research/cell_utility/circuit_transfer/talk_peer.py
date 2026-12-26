"""Exchange only a pinned public design for cross-architecture numerical replay."""
from collections import Counter
from pathlib import Path
import platform
import sys
import warnings

import numpy as np
import scipy
import scipy.sparse as ss

from talk_port import local_compat
local_compat()

import talk_circuit_run as tr
import talk_hub_run as th
from talk_data import need
from talk_compact import assess
from talk_cover import OPTIONS,SUBSET
from talk_words import joint,system


def store_public(args,destination):
    x,y,s,z,t = args
    q = ss.vstack((x,z),format="csr")
    fields = dict(rows=np.diff(q.indptr),data=q.data,cols=q.indices,src=s,train=y,test=t)
    types = dict(rows="<u2",data="i1",cols="<u2",src="u1",train="<u2",test="<u2")
    packed = {k:v.astype(types[k]) for k,v in fields.items()}
    need(q.shape==(23708,2056) and q.has_sorted_indices)
    need(all(np.array_equal(packed[k],v) for k,v in fields.items()))
    with Path(destination).open("xb") as f:
        np.savez_compressed(f,**packed)


def read_public(file):
    with np.load(file,allow_pickle=False) as m:
        ptr = np.r_[0,m["rows"].astype(np.int32).cumsum()]
        need(len(ptr)==23709 and ptr[-1]==len(m["cols"])==len(m["data"]))
        x = ss.csr_matrix((m["data"].astype(float),m["cols"].astype(np.int32),ptr),shape=(23708,2056))
        n = len(m["train"])
        x.check_format(full_check=True)
        need(x.has_canonical_format and n==len(m["src"])==19008 and len(m["test"])==4700)
        return (x[:n],m["train"].astype(int),m["src"].astype(int),x[n:],m["test"].astype(int))


def observe(fn,*args):
    with warnings.catch_warnings(record=True) as events:
        warnings.simplefilter("always",RuntimeWarning)
        value = fn(*args)
    counts = Counter()
    for e in events:
        message = str(e.message)
        need(e.category==RuntimeWarning and message in (
            "divide by zero encountered in matmul","overflow encountered in matmul",
            "invalid value encountered in matmul"))
        counts[Path(e.filename).name+" "+str(e.lineno)+" "+message] += 1
    return value,dict(counts)


def verify(args,previous):
    train,y,source,z,truth = args
    workers = [(train[source==i],y[source==i]) for i in np.unique(source)]
    g,b,active = system(train,y)
    table = ss.csr_matrix(SUBSET[np.ix_(active,OPTIONS[4])])
    largest = error = disparity = 0.
    for plan in [None,*th.plans()]:
        if plan is None:
            w = joint(g,b,64)
            receipt = previous["exact"]
        else:
            w = th.fit(workers,active,plan,64)[0]
            receipt = previous["rows"][th.name(plan)]
        # Sparse products bypass the dense products under review.
        sparse = train.T@(train@w)-b
        dense = g@w-b
        for matrix in (dense,sparse):
            matrix[:-1] += 64*w[:-1]
        scores = z@w
        gains = (table.T@scores.T).T
        for a in (w,sparse,dense,scores,gains):
            need(np.isfinite(a).all())
        actions = (active[scores.argmax(axis=1)],OPTIONS[4][gains.argmax(axis=1)])
        check = assess(actions,truth)
        need(all(receipt[k]==v for k,v in check.items()))
        gap = float(np.linalg.norm(dense-sparse)/np.linalg.norm(b))
        error = max(error,gap)
        largest = max(largest,float(np.abs(w).max()))
        if plan:
            disparity = max(disparity,abs(float(np.linalg.norm(sparse)/np.linalg.norm(b))-receipt["residual"]))
    need(error<1e-10 and disparity<1e-10)
    return dict(checked=1+len(previous["rows"]),max_weight=largest,relative_gap=error,max_residual_change=disparity)


def record(args):
    (pcg,_),p = observe(tr.exercise,*args)
    (hub,_),h = observe(th.evaluate,*args)
    check,r = observe(verify,args,hub)
    return dict(pcg=pcg,hub=hub,check=check,warnings=dict(pcg=p,hub=h,validation=r),
                python=platform.python_version(),machine=platform.machine(),numpy=np.__version__,scipy=scipy.__version__)


if __name__=="__main__":
    if sys.argv[1]=="prepare":
        store_public(tr.inputs(*sys.argv[2:4]),sys.argv[4])
    else:
        need(sys.argv[1]=="replay")
        print(tr.wire(record(read_public(sys.argv[2]))),end="")
