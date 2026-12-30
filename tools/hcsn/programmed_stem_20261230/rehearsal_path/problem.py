"""Only authored Q24 keys and prior rehearsal traces. No data panels or device path."""
from hashlib import sha256
from pathlib import Path
import sys
import json
import numpy as np

HERE = Path(__file__).resolve().parent
REVISION = '4eb20ae1aa1cbf1a52adf0ce082e9e54cc78c16b'
PINS = {
    "knowledge_distill/compress.py": "84391dc1c2e2d1d297c65b44ddb8d696b36ab8dedf179ddf6cba1737c41f0fbf",
    "knowledge_distill/LOCK.json": "17a93ec55ffdb3a55d7091f4dd1e7c0c9ada1a9e6434a5eeebd896cef47ee133",
    "knowledge_distill/readout.py": "6adde61b06d7826ab0e3dee686808d4e9ac282684c4050261d31d996ec6ba6e8",
    "knowledge_stem/WEIGHTS.json": "224b575342696dc9e5855e40869e12f908c2dfe243d56da19df83d94385ef5fb",
    "knowledge_stem/direct.py": "c97494319f6197538c55c6b77d989a81e19f427b5fb58a19688ced9712562718",
    "rehearsal/edit.py": "64bd8f59ef8c6014922457034b932cb588924b146b7561f6739a7e7d2cd37401",
    "rehearsal/CHILDREN.json": "6342f2b256ce07870586958876143717d9cbbff8015f42aa1a100dc6817165f1"
}


def require(ok,message):
    if not ok:
        raise ValueError(message)


for path,pin in PINS.items():
    require(sha256((HERE.parent/path).read_bytes()).hexdigest()==pin,'source drift '+path)

sys.path.insert(0,str(HERE.parent))
from knowledge_distill.compress import compress


def load(archive):
    trace = json.loads((HERE.parent/'rehearsal/CHILDREN.json').read_bytes())
    require(trace['source']==PINS['rehearsal/edit.py'],'source')
    full,ids,_,_=compress(archive)
    return full,ids,trace['result']


def digest(x):
    return sha256(np.asarray(x,dtype='<i8').tobytes()).hexdigest()


def leader(s):
    return np.where((s==s.max(axis=1,keepdims=True)).sum(1)==1,s.argmax(1),-1)


def ix(mask):
    return list(map(int,np.flatnonzero(mask)))


class Problem:
    def __init__(self,full,ids,trace):
        self.x,self.y = full
        self.gram = self.x@self.x.T
        self.n = len(self.x)
        self.I = np.arange(self.n)
        self.ref = leader(self.score(list(range(self.n))))
        require(np.array_equal(self.ref,self.y),'unique self winners required')
        self.base = np.array(ids['gain']).T.ravel().tolist()
        self.trace = trace
        self.frozen = self.base+trace['add']
        require(trace['n']==self.n==trace['eligible']==trace['active'],'activity')
        self.initial = self.score(self.base)
        self.current = self.score(self.frozen)
        require(digest(self.x[self.base])==trace['parent_keys'],'base digest')
        require(len(self.base)==40,'base size')

    def score(self,rows):
        selected = np.array(rows,dtype=int)
        return np.stack([self.gram[:,selected[self.y[selected]==j]].max(axis=1)
                         for j in range(10)],1)

    def kept(self,s):
        return leader(s)==self.ref

    def append(self,s,group):
        out = s.copy()
        for j in group:
            d = self.y[j]
            out[:,d] = np.maximum(out[:,d],self.gram[:,j])
        return out

    def paths(self,start,groups,*,own=False,positive=True):
        live = list(start)
        original = self.score(live)
        now = original
        report = []
        for batch in groups:
            old = self.kept(now)
            if own:
                require(not np.any(old[batch]),'candidate already correct')
            live += batch
            require(len(set(live))==len(live) and min(live)>=0 and max(live)<self.n,'indices')
            later = self.append(now,batch)
            require(np.array_equal(later,self.score(live)),'score cache')
            after = self.kept(later)
            gains = ix(after&~old)
            require(not np.any(old&~after) and (not positive or gains),'path')
            report.append(dict(group=batch,gained=gains,total=int(after.sum()),score=digest(later)))
            now = later
        require(np.array_equal(self.score(live[:len(start)]),original),'rollback')
        return dict(steps=report,appended=live[len(start):],count=len(live)-len(start),
                    missing=ix(~self.kept(now)),score=digest(now),keys=digest(self.x[live]),
                    labels=digest(self.y[live]))

    def greedy(self,own):
        live = list(self.base)
        s = self.initial.copy()
        groups = []
        while len(groups)<24:
            kept = self.kept(s)
            pool = ix(~kept) if own else sorted(set(range(self.n))-set(live))
            if not pool:
                break
            v = self.gram[:,pool]
            right = self.ref[:,None]==self.y[pool]
            top = s.max(1)[:,None]
            benefit = ((v>top)&right&~kept[:,None]).sum(0)
            any_loss = ((v>=top)&~right&kept[:,None]).any(0)
            valid = np.where(any_loss,0,benefit)
            if not valid.max():
                break
            j = pool[int(np.argmax(valid))]
            live.append(j)
            s = self.append(s,[j])
            if own:
                step = self.trace['edits'][len(groups)]
                expected = dict(candidates=len(pool),positive=int((valid>0).sum()),
                                row=j,owner=int(self.y[j]),gain=int(valid.max()),loss=0,
                                after=int(self.kept(s).sum()),keys=digest(self.x[live]),
                                classes=digest(self.y[live]),scores=digest(s))
                require(expected==step,'prior trace')
            groups.append([j])
        if own:
            require(live==self.frozen and self.trace['last']==int(self.kept(s).sum()),
                    'prior endpoint')
        return self.paths(self.base,groups,own=own)


# Feasible witnesses selected using only the synthetic grammar and pairwise score matrix.
STRICT10 = [217,229,367,383,582,653,691,561,692,733]
WIDE13 = [217,229,365,376,379,504,1060,748,561,1012,653,721,430]
END5 = [376,430,970,504,1060]


def singles(rows):
    return [[j] for j in rows]


def materialize(problem):
    # Return reviewed Q24 subsets in exact order. No persistent update or external action.
    live = problem.base+WIDE13
    require(problem.kept(problem.score(live)).all(),'closure')
    return problem.x[live].astype('<i4'),problem.y[live].copy()
