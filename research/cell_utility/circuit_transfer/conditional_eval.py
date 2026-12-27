"""Arrival evidence from frozen actions. Select only on earlier panels, with a separate oracle."""
from hashlib import sha256
from pathlib import Path
import base64
import json
import sys
import zlib

import numpy as np
import arrival_wait as w
import conditional_lock as lock

m,b,check = lock.m,lock.b,lock.check
PAIRS = lock.PAIRS
N = len(lock.RULES)
PANEL = tuple(range(4))
SINGLE = lock.SINGLE
FIXED = dict(wait=0,pair=1,either=15,agreement=29,lower=43,upper=57,support=8)
MAIN = (29,29,29)


def address(k,rule):
    check(k in PAIRS and 0<=rule<N)
    return 8+PAIRS.index(k)*N+rule


def tally(actions,truth):
    """For each rule record changes, repairs and damage vs parent for each language."""
    check(actions.shape==(lock.COUNT,8640) and truth.shape==(8640,))
    correct = actions==truth
    out = []
    for bits in (actions!=actions[0],correct&~correct[0],~correct&correct[0]):
        out.append(np.stack([bits[:,10*a:10*d].reshape(len(bits),-1,10).sum(axis=1)
                             for a,d in zip(w.ENDS,w.ENDS[1:])],axis=1))
    stats = np.stack(out,axis=-1)
    check(np.all(stats[:,:,:,1:].sum(axis=3)<=stats[:,:,:,0]))
    return stats.astype("i8")


def manifest(table):
    raw = table.astype("<u2").tobytes()
    return dict(shape=list(table.shape),sha256=sha256(raw).hexdigest(),
                fields=["changed","rescued","damaged"],
                zlib_uint16le=base64.b64encode(zlib.compress(raw,9)).decode("ascii"))


def expand(obj):
    shape = (lock.COUNT,4,10,3)
    check(tuple(obj["shape"])==shape)
    buf = zlib.decompress(base64.b64decode(obj["zlib_uint16le"],validate=True))
    check(sha256(buf).hexdigest()==obj["sha256"])
    return np.frombuffer(buf,dtype="<u2").reshape(shape).astype("i8")


def gain(t):
    return t[...,1]-t[...,2]


def select(train):
    """No held row or held aggregate is available inside this function."""
    check(train.ndim==4 and len(train)==lock.COUNT and train.shape[2:]==(6,3))
    check(train.shape[1] in (3,4))
    top = gain(train[7])
    result = []
    for pair in PAIRS:
        entries = []
        for j in range(N):
            item = train[address(pair,j)]
            delta = gain(item)
            if np.all((delta>=0)&(delta<=top)):
                entries.append((-int(delta.sum()),int(item[...,2].sum()),int(item[...,0].sum()),j))
        best = min(entries)[-1] if entries else 0
        result.append([best,len(entries)])
    return result


def rows(menu):
    a,b,c = [address(k,j) if j else 0 for k,j in zip(PAIRS,menu)]
    return [0,0,0,a,0,b,c,7]


def slices(menus):
    return np.array([rows(menu) for menu in menus],dtype=int).T


def summary(t,menus,start):
    index = slices(menus)
    body = t[index,np.arange(4)[None,:],start:,:]
    z = gain(body)
    edges = np.stack([z[j]-z[i] for i,j in w.EDGES])
    overall = body[list(PAIRS)].sum(axis=(0,1,2))
    pairs = []
    for k in PAIRS:
        v = body[k]
        pairs.append(dict(node=k,by_panel=gain(v).sum(axis=1).tolist(),
                         counts=v.sum(axis=(0,1)).tolist(),negative=int((z[k]<0).sum()),
                         above_full=int((z[k]>z[7]).sum())))
    return dict(pairs=pairs,counts=overall.tolist(),net=int(overall[1]-overall[2]),
                wrong_to_wrong=int(overall[0]-overall[1]-overall[2]),edge_losses=int((edges<0).sum()),
                worst=int(edges.min()),by_panel=(edges<0).sum(axis=(0,2)).tolist(),
                passes=bool((edges>=0).all() and overall[1]-overall[2]>=10))


def policies(t):
    cross,selection = [],[]
    for i in PANEL:
        train = t[:,[k for k in PANEL if k!=i],4:,:].copy()
        detail = select(train)
        selection.append(detail)
        cross.append([a for a,_ in detail])
    all_data = select(t[:,:,4:,:])
    candidate = {n:[[r]*3]*4 for n,r in FIXED.items()}
    candidate["held"] = cross
    candidate["oracle"] = [[a for a,_ in all_data]]*4
    results = {key:{str(10-s):summary(t,menus,s) for s in (4,0)} for key,menus in candidate.items()}
    return candidate,dict(folds=selection,oracle=all_data,results=results)


def diagnostics(actions,truth,menus):
    opened = np.zeros((8,8640),dtype="u1")
    for i,(a,d) in enumerate(zip(w.ENDS,w.ENDS[1:])):
        opened[:,10*a:10*d] = actions[rows(menus[i]),10*a:10*d]
    # Recompute each edge on actual paired outcomes. A change in the requested
    # row counts as a test even if it gives the same realized answers here.
    hits = (opened==truth).reshape(8,-1,10)
    reports = []
    for panel,(a,d) in enumerate(zip(w.ENDS,w.ENDS[1:])):
        edges = []
        policy = rows(menus[panel])
        for x,y in w.EDGES:
            if policy[x]==policy[y]:
                continue
            l,u = hits[x,a:d],hits[y,a:d]
            counts = np.column_stack([(~l&u).sum(axis=0),(l&~u).sum(axis=0)])
            edges.append([x,y,counts.tolist()])
        reports.append(edges)
    diagnostics = {}
    for first in (4,0):
        trials = [v for edges in reports for x,y,t in edges for v in t[first:]]
        diagnostics[str(10-first)] = [len(trials),sum(w.single(p,q) for p,q in trials),
                                      sum(q>p for p,q in trials)]
    return dict(compared=diagnostics,edges=reports,actions=sha256(opened.tobytes()).hexdigest())


def evaluate(paths,filename):
    actions = lock.restore(filename)
    truth = b.dataset(*paths)[6]
    stats = tally(actions,truth)
    cases,record = policies(stats)
    record["action_lock"] = json.loads((m.HOME/"conditional_lock.json").read_bytes())["sha256"]
    record["tables"] = manifest(stats)
    check(np.array_equal(expand(record["tables"]),stats))
    record["details"] = {}
    for name in ("agreement","held","oracle"):
        obs = diagnostics(actions,truth,cases[name])
        record["details"][name] = obs
        for lang,item in obs["compared"].items():
            check(item[2]==record["results"][name][lang]["edge_losses"])
    prior = json.loads((m.HOME/"sparse_score.json").read_bytes())["states"]
    for k in range(8):
        check(((actions[k]==truth).reshape(-1,10).sum(axis=0)==prior[str(k)]["lang"]).all())
    return record


if __name__=="__main__":
    print(m.encode(evaluate(list(map(Path,sys.argv[1:5])),Path(sys.argv[5]))).decode())
