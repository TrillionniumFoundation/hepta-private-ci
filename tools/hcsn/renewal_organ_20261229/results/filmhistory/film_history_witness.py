"""Frozen, training-only witness of the single lost checkpoint weight.
No call to question, test, held-out, graph or answer readers."""
from dataclasses import dataclass
from pathlib import Path
from collections import Counter,defaultdict
from hashlib import sha256
from math import prod
import sys,json

PINS={
    'film_roles.py':'fe33f21e8459e615669a5d93b26521025bebbdc08357e56cf91f73c87a830eee',
    'film_adapt.py':'3ec5562542d66e4ecd3d468d6d64f619b3bb6f3eac9b0ac80b89c7de6226de3a',
    'weights/mq_synapse.json':'e9cbc81fd3b4a6f0643d4648ee56c716a738dad7efe70474b72e13fb85c8028d',
    'film_routes.txt':'4c0a870b2239aac6156fb657871d4b09ac1b27c4edc99dff5d9ee7604abfd0f2'}
PLAIN='41643e0114149558471051a779642554143ad2d6e2280b48e18e415c33b95642'
ALIGNED='1eaa757b1606030b1d9fb5e5f6ae642292c3e75fff83a5a397373b0c292bfee1'
STAGES=(41160,82320,164641,329282)

def require(cond,reason):
    if not cond:raise ValueError(reason)

@dataclass(frozen=True,repr=False)
class Witness:
    key: tuple
    path: str
    code0: int
    raw_seen: frozenset
    protected: frozenset
    support_rows: tuple
    contrary_rows: tuple
    def candidate(self,form):
        from film_adapt import keys
        raw,seq,role=keys(form)
        if seq==self.key and raw not in self.protected:return self.path
        return None
    def gate(self,form,allowed,current):
        """A proposed extra route after the existing selector, not after
        reading the outcome label. The original result is the default."""
        match=self.candidate(form)
        return match if match and allowed and match[0] in allowed else current

def unique(bag):
    if len(bag)!=1:return None
    route,n=next(iter(bag.items()))
    return route if n>=2 else None

def build(folder,train,pairs,details=False):
    folder,train,pairs=map(Path,(folder,train,pairs))
    require(all(sha256((folder/n).read_bytes()).hexdigest()==pin for n,pin in PINS.items()),'code')
    require(sha256(train.read_bytes()).hexdigest()==PLAIN and
            sha256(pairs.read_bytes()).hexdigest()==ALIGNED,'stream')
    sys.path.insert(0,str(folder.resolve()))
    import film_adapt as ad
    forms=ad.base.read(train.parent,train.name)
    model=ad.base.Roles(forms,(folder/'film_routes.txt').read_text(),folder/'weights'/'mq_synapse.json')
    vocabulary=sorted(set(model.exact.values()))
    require(len(vocabulary)==49 and len(model.exact)==521,'alphabet')
    snapshots=[];hist=defaultdict(Counter);raw_seen=set()
    for t,line in enumerate(pairs.open('rb'),1):
        a,b=json.loads(line)
        require(a.count('[]')==b.count('[]')==1,'alignment')
        keys=ad.keys(b);raw_seen.add(keys[0])
        require(all(k[1] for k in keys),'empty template key')
        for k in keys:hist[k][model.exact[a]]+=1
        if t in STAGES:snapshots.append({k:unique(c) for k,c in hist.items() if unique(c)})
    require(t==STAGES[-1] and len(snapshots)==4,'stages')
    earlier={k:v for s in snapshots[:-1] for k,v in s.items()}
    final=snapshots[-1]
    inactive=[k for k,v in earlier.items() if final.get(k)!=v]
    require(len(inactive)==1,'single lost checkpoint weight')
    k=inactive[0];path=earlier[k]
    require(k[0]==1 and snapshots[0].get(k)==path and all(k not in s for s in snapshots[1:]),
            'level and chronology')
    protected=raw_seen|{ad.keys(t)[0] for t in model.exact}
    evidence=[];negative=[];cohort=[]
    for t,line in enumerate(pairs.open('rb'),1):
        a,b=json.loads(line)
        if ad.keys(b)[1]!=k:continue
        label=model.exact[a]
        (evidence if label==path else negative).append(t)
        cohort.append((t,b,label))
    witness=Witness(k,path,vocabulary.index(path),frozenset(raw_seen),frozenset(protected),
                    tuple(evidence),tuple(negative))
    if details:return witness,cohort,model,hist,snapshots
    return witness
