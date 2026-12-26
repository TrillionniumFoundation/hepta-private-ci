"""Measure on approved public, text-free batches. No listeners or access to other agents."""
import base64
from fractions import Fraction as Q
from hashlib import sha256
import json
import os
import platform
from statistics import median
import sys
from time import process_time_ns,perf_counter_ns
import zlib

for var in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
    os.environ[var] = "1"

import numpy as np
import symbol_cell as sc

SCALE = 1<<24
STEPS = (1,2,4,6,8)
GRID = tuple(sorted(range(17),key=lambda k:(abs(k-16),k)))+(32,65535)
ALWAYS = 65535
ORDER = ("pair","own","all","rule","primal","dual")
QBASE = (16,0,ALWAYS)


def check(ok):
    if not ok:
        raise ValueError("invalid assignment or training result")


def wire(obj):
    return json.dumps(obj,separators=(",",":"),sort_keys=True).encode("ascii")


def key(row):
    return sha256(wire(row)).hexdigest()


def receive(text,slot,phase):
    records = json.loads(zlib.decompress(base64.b64decode(text.strip(),validate=True)))
    expected = [[j,slot,band,0] for j in range(6) for band in ((0,) if phase=="learn" else (1,2,3))]
    check([record[0] for record in records]==expected)
    check(all(len(rec[1])==8 for rec in records))
    return records


def data(episodes):
    events = [v for ep in episodes for v in ep]
    words = sc.symbols([k for _,_,history,y in events for k in history+[y]])
    outputs = list(sc.OLD)+sc.symbols([v[-1] for v in events])
    mapping = dict(zip(words,range(len(words))))
    check(0<len(events)<=4095 and len(words)<=64)
    x = np.zeros((len(events),257))
    y = np.zeros((len(events),len(outputs)))
    for j,(features,feedback,hist,action) in enumerate(events):
        check(sc.natural(features,1<<64) and sc.natural(feedback,1<<64))
        x[j,list(sc.nz(features,0))] = 1
        x[j,64] = 1
        if hist and hist[-1] in mapping:
            x[j,65+mapping[hist[-1]]] = 1
        x[j,[129+mapping[n] for n in set(hist) if n in mapping]] = 1
        x[j,list(sc.nz(feedback,193))] = 1
        y[j,outputs.index(action)] = 1
    ids = np.flatnonzero(x.any(0))
    return np.ascontiguousarray(x[:,ids]),y,[words,outputs,ids.tolist()]


def decide(q,n,d):
    return q==ALWAYS or 16*n<=q*d


def solve(x,y,dual):
    if dual:
        a = x@x.T
        a.flat[::len(a)+1] += 4.
        w = x.T@np.linalg.solve(a,y)
    else:
        a = x.T@x
        a.flat[::len(a)+1] += 4.
        w = np.linalg.solve(a,x.T@y)
    return np.rint(w*SCALE).astype(np.int64)


def validate(x,y,info,w):
    a,b = x.astype(np.int64),y.astype(np.int64)
    check(w.shape==(x.shape[1],y.shape[1]) and w.min()>=-8*SCALE and w.max()<=8*SCALE)
    r = (a.T@a)@w+4*w-(a.T@b)*SCALE
    check(abs(r).max()<=2**18)
    squared = int((r*r).sum())
    check(squared<=2**36)
    h = sha256(wire(info))
    h.update(w.astype("<i8").tobytes())
    return [squared,h.hexdigest()]


def clock(x,y,q):
    n,d = x.shape
    a,b = process_time_ns(),perf_counter_ns()
    dual = decide(q,n,d)
    result = solve(x,y,dual)
    end = process_time_ns()-a,perf_counter_ns()-b
    check(min(end)>0)
    return [int(dual),*end],result


def frames(records,prefix):
    for (fold,slot,band,_),parts in records:
        for count in prefix:
            x,y,meta = data(parts[:count])
            yield [fold,band,count,*x.shape,y.shape[1]],x,y,meta


def warm(records):
    _,x,y,meta = next(frames(records,(4,)))
    for _ in range(3):
        for mode in (False,True):
            validate(x,y,meta,solve(x,y,mode))


def update(costs,frame):
    info,times,_,_ = frame
    fold,band,count,n,d,p = info
    check(band==0 and count in STEPS and 0<n<=4095 and 0<d<=257 and 14<=p<=78)
    pairs = [int(median([a for k,a,b in times if k==mode])) for mode in (0,1)]
    for j,q in enumerate(GRID):
        costs[fold][j] += pairs[int(decide(q,n,d))]


def score(costs,folds):
    return [sum(Q(costs[f][j],costs[f][0]) for f in folds if costs[f][0])
            for j in range(len(GRID))]


def winner(rows):
    return GRID[min(range(len(GRID)),key=rows.__getitem__)]


def online(costs,fold):
    return winner(score(costs,range(fold+1)))


def learn(records):
    costs = [[0]*len(GRID) for _ in range(6)]
    log = []
    for j,(info,x,y,meta) in enumerate(frames(records,STEPS)):
        prediction = online(costs,info[0])
        action = int(decide(prediction,*x.shape))
        times = []
        for h in range(6):
            q = QBASE[1+((j+h)&1)]
            timing,w = clock(x,y,q)
            times.append(timing)
            if h==0:
                ref = w
            else:
                check(np.array_equal(ref,w))
        entry = [info,times,[prediction,action],validate(x,y,meta,ref)]
        update(costs,entry)
        log.append(entry)
    return dict(log=log,cost=costs,prior=winner(score(costs,range(6))))


def serve(records,thresholds):
    check(len(thresholds)==6 and tuple(thresholds[3:])==QBASE and all(q in GRID for q in thresholds))
    result = []
    for j,(info,x,y,meta) in enumerate(frames(records,range(1,9))):
        seen = []
        for rep in range(6):
            row = [None]*6
            for k in range(6):
                method = (j+rep+k)%6
                timing,w = clock(x,y,thresholds[method])
                row[method] = timing
                if rep==0 and k==0:
                    ref = w
                else:
                    check(np.array_equal(ref,w))
            seen.append(row)
        result.append([info,seen,validate(x,y,meta,ref)])
    return dict(order=list(ORDER),thresholds=thresholds,log=result)


def run(slot,phase,text,thresholds=None):
    check(type(slot) is int and 0<=slot<4 and phase in ("learn","serve"))
    records = receive(text,slot,phase)
    warm(records)
    data = learn(records) if phase=="learn" else serve(records,thresholds)
    return dict(slot=slot,phase=phase,input=key(records),receipt=data,cpu=platform.machine(),
                numpy=np.__version__,python=list(sys.version_info[:3]),production=False)


def transport(report):
    return base64.b64encode(zlib.compress(wire(report),9)).decode("ascii")


def restore(blob):
    return json.loads(zlib.decompress(base64.b64decode(blob.strip(),validate=True)))


if __name__=="__main__":
    params = json.loads(sys.argv[3]) if len(sys.argv)==4 else None
    print(transport(run(int(sys.argv[1]),sys.argv[2],sys.stdin.read(),params)))
