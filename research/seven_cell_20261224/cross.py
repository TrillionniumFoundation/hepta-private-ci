"""Crossed improver trial, independent local refits. There is no terminal data access here."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import numpy as np

from fashion import load, save
from mnist import DIGEST, classify
from writers import ensure, identity

GRID = (0,1,2,4,8,16,32,64,128,256,512,1024,2048,4096)
I0 = (1,8,3)
Q = 1<<22
BASES = ("pixel","block")
HERE = Path(__file__).resolve().parent


class Kernel:
    def __init__(self,libs):
        lib = libs/"credit.so"
        expected = json.loads((HERE/"hia_build.json").read_bytes())["modules"]["credit"]["shared_sha256"]
        ensure(sha256(lib.read_bytes()).hexdigest()==expected,"pinned HIA step")
        self.op = ct.CDLL(str(lib.resolve())).mem_credit_step
        self.op.restype = ct.c_uint64
        self.op.argtypes = [ct.c_uint64]*6
        self.calls = 0

    def step(self,prior,n,total,strength):
        prior,n,total = int(prior),int(n),int(total)
        if not n:
            return prior
        self.calls += 1
        native = self.op(prior,n,total*Q,0,strength,Q)
        gap = total*Q-prior*n
        change = (abs(gap)+(n+strength-1)//2)//(n+strength)
        exact = prior+(change if gap>=0 else -change)
        ensure(native==exact and 0<=native<=Q,"integer projection")
        return native


def reduce_image(x,base):
    if base=="block":
        return x.reshape(-1,14,2,14,2).sum((2,4),dtype=np.int64).reshape(-1,196)
    ensure(base=="pixel","base")
    return x.reshape(-1,784)


def predict(base,ref,classes,x):
    bank = reduce_image(ref,base)
    query = reduce_image(x,base)
    n = 14 if base=="block" else 28
    row,col = np.indices((n,n))
    masks = (row>=0,row<n//2,row>=n//2,col<n//2)
    view = np.arange(len(x))%4
    hist = np.zeros((len(x),10),dtype=np.int64)
    checked = 0
    for v,mask in enumerate(masks):
        hist[view==v],trials = classify(bank,classes,query[view==v],mask.ravel())
        checked += trials
    return np.stack((view,hist.max(1),hist.argmax(1)),axis=1),checked


def grouping(words,rule):
    v,t,c = words.T
    return (t,v*8+t,(v*8+t)*10+c)[rule]


def local_fit(observed,correct,rule,idx,query,kernel):
    g = grouping(observed,rule)
    h = grouping(query,rule)
    n = np.bincount(g,minlength=320)
    total = np.bincount(g[correct],minlength=320)
    votes = np.arange(320)
    votes = (votes//10 if rule==2 else votes)%8
    table = (votes*Q+3)//7
    for j in np.flatnonzero(n):
        table[j] = kernel.step(table[j],n[j],total[j],GRID[idx])
    return table[h]


def isotonic(observed,correct,query):
    v,t,_ = observed.T
    table = np.zeros((4,8),dtype=np.int64)
    for i in range(4):
        # Weighted pool adjacent violators with exact rational comparisons.
        pool = []
        for k in range(1,8):
            mask = (v==i)&(t==k)
            n = int(mask.sum())
            if not n:
                continue
            pool.append(([k],int(correct[mask].sum()),n))
            while len(pool)>1 and pool[-2][1]*pool[-1][2] > pool[-1][1]*pool[-2][2]:
                b,a = pool.pop(),pool.pop()
                pool.append((a[0]+b[0],a[1]+b[1],a[2]+b[2]))
        freq = {k:r/n for group,r,n in pool for k in group}
        table[i] = np.rint(np.interp(np.arange(8),list(freq),list(freq.values()))*Q).astype(np.int64)
        ensure((np.diff(table[i])>=0).all(),"monotone")
    return table[query[:,0],query[:,1]]


def grid(indices):
    return [(j,k) for j in range(3) for k in indices]


def propose(rule):
    _,k,stride = rule
    ids = {max(0,k-stride),k,min(len(GRID)-1,k+stride)}
    for i in sorted(range(len(GRID)),key=lambda x:(abs(k-x),x)):
        if len(ids)==3:
            break
        ids.add(i)
    return grid(sorted(ids))


def select(parent,candidates,risk):
    ensure(len(candidates)==len(set(candidates)) and parent[:2] in candidates,"incumbent")
    best = min(candidates,key=lambda k:(risk[k],k!=parent[:2],k))
    return (*best,parent[2] if best==parent[:2] else max(1,parent[2]//2))


def selection(r):
    first = select(I0,propose(I0),r[0])
    combined = {k:r[0][k]+r[1][k] for k in r[0]}
    second = select(first,propose(first),combined)
    # The flat implementation spells out the two finite steps for the given
    # initial program. Its first winner always has index 5, 8 or 11.
    old = min(grid([5,8,11]),key=lambda k:(r[0][k],k!=I0[:2],k))
    k = old[1]
    ds = [5,8,11] if old==I0[:2] else [k-1,k,k+1]
    flat = min(grid(ds),key=lambda c:(combined[c],c!=old,c))
    ensure(old==first[:2] and flat==second[:2] and grid(ds)==propose(first),"flat expansion")
    archive = list(dict.fromkeys([first[1],4,9,0,13]))[:3]
    static = select(first,propose(I0),combined)
    saved = select(first,grid(archive),combined)
    exhaustive1 = select(I0,grid(range(14)),r[0])
    exhaustive2 = select(exhaustive1,grid(range(14)),combined)
    return (dict(initial=I0,g1=first,g2=second,flat=second,fixed=static,archive=saved,
                 exhaustive=exhaustive2),dict(g1=propose(I0),g2=propose(first),
                 static=propose(I0),archive=grid(archive),exhaustive1=exhaustive1))


def develop(libs,mnist,fashion):
    start = time.monotonic_ns()
    kernel = Kernel(libs)
    ensure(sha256(mnist.read_bytes()).hexdigest()==DIGEST,"MNIST")
    versions = {"mnist":DIGEST}
    raw = []
    with np.load(mnist,allow_pickle=False) as f:
        raw.append((f["x_train"].reshape(-1,784),f["y_train"]))
    raw.append((load(fashion,"train-images-idx3",versions),load(fashion,"train-labels-idx1",versions)))
    risks = []
    scores = {}
    checks = 0
    for tag,(x,y) in zip(("mnist","fashion"),raw,strict=True):
        risk = {k:0 for k in grid(range(14))}
        for base in BASES:
            words,n = predict(base,x[:800],y[:800],x[800:52000])
            checks += n
            target = words[:,2]==y[800:52000]
            data = []
            for b in range(20):
                i = b*2560
                train,test = slice(i,i+512),slice(i+512,i+2560)
                observation,query = words[train],words[test]
                ensure(query[0,0]==0 and observation[0,0]==0,"mask alignment")
                local = {}
                for rule,idx in risk:
                    fitted = local_fit(observation,target[train],rule,idx,query,kernel)
                    error = int(((fitted-Q*target[test])**2).sum())
                    risk[(rule,idx)] += error
                    local[f"{rule}_{idx}"] = error
                data.append(local)
            scores[tag+"_"+base] = dict(features=identity(words),correct=int(target.sum()),scores=data)
        risks.append(risk)
    rules,proposals = selection(risks)
    return dict(versions=versions,programs=rules,proposals=proposals,tasks=scores,
                timing_ns=time.monotonic_ns()-start,hia=kernel.calls,integer_checks=checks,
                physical_program_task_pairs=42*80,unique_evaluation_images=2*20*2048,
                logical_program_task_pairs=dict(recursive=9*120,fixed=9*120,archive=9*120,
                                                flat=9*120,exhaustive=42*120))


if __name__=="__main__":
    report = develop(*map(Path,sys.argv[1:4]))
    save(Path(sys.argv[4]),report)
    print(report["programs"],report["hia"],report["integer_checks"])
