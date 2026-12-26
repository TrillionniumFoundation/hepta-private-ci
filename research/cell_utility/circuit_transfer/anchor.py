"""Read candidate-local features and train two separate, removable linear parameters."""
from copy import copy
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zlib import crc32

import numpy as np

import slot_fit as s
from slot_fit import check,text

HERE = Path(__file__).resolve().parent
FEATURES = ("words","frozen","both","shuffled")
LAMBDAS = (.01,.1,1.,10.)
CUTS = (0.,.1,.25,.5,1.,None)
WORD = re.compile(r"[A-Za-z]+")


def normalize(v):
    return v/max(np.linalg.norm(v),1.e-15)


def shuffled(model):
    changed = copy(model)
    changed.embed = model.embed[np.random.default_rng(126619).permutation(512)]
    return changed


def words(line):
    check(line.isascii() and line.endswith("\nPick:"),"English request")
    start = line.index(". ")+2
    spans = list(WORD.finditer(line,start,len(line)-6))
    slots = [i for i,t in enumerate(spans) if t.group() in ("A","B")]
    check([spans[i].group() for i in slots]==["A","B"],"canonical")
    items = []
    for j,center in enumerate(slots):
        for block,step in enumerate((-1,1)):
            distance = 0
            for i in range(center+step,len(spans) if step>0 else -1,step):
                if i in slots:
                    continue
                distance += 1
                word = spans[i]
                items.append((j,block,distance,word.group().lower(),word.end()))
                if distance==3:
                    break
    return items


def states(token,model,line):
    ids = token.encode(line)
    chunks = [token.piece(j) for j in ids[1:]]
    check(b"".join(chunks)==b" "+line.encode("ascii"),"byte alignment")
    end = np.cumsum(list(map(len,chunks)))
    _,hidden = model.forward(ids)
    # A word ending at exclusive offset p in line ends at p+1 including the leading space.
    return lambda p: normalize(hidden[1+np.searchsorted(end,1+p)])


def encode(e,line,feature,model):
    check(feature in FEATURES,"features")
    states_at = None if feature=="words" else states(e.token,model,line)
    lex = np.zeros((2,2,512))
    context = np.zeros((2,2,64))
    for j,block,d,token,offset in words(line):
        lex[j,block,crc32(token.encode())%512] += 1./d
        if states_at is not None:
            context[j,block] += states_at(offset)/d
    blocks = []
    if feature!="frozen":
        blocks.append(lex)
    if feature!="words":
        blocks.append(context)
    return np.array([np.concatenate([normalize(a[i].ravel()) for a in blocks]) for i in (0,1)])


@dataclass
class Batch:
    design: tuple
    label: np.ndarray

    def select(self,take):
        return Batch(tuple(a[take] for a in self.design),self.label[take])

    def targets(self):
        return (np.array([1.,-1.,0.])[self.label],(self.label!=2).astype(float))


def features(e,rows,feature):
    model = shuffled(e.model) if feature=="shuffled" else e.model
    seen = {}
    for row in rows:
        line,flip = s.canonical(row.text)
        y = row.teacher^flip if row.teacher!=2 else 2
        check(line not in seen or seen[line]==y,"teacher conflict")
        seen[line] = y
    v = np.stack([encode(e,line,feature,model) for line in seen])
    difference = v[:,0]-v[:,1]
    common = np.column_stack((v[:,0]+v[:,1],np.ones(len(v))))
    return Batch((difference,common),np.array(list(seen.values())))


def ridge(x,y,reg):
    g = x@x.T
    g.flat[::len(g)+1] += reg
    return x.T@np.linalg.solve(g,y)


def objective(x,y,w,reg):
    d = x@w-y
    return float(d@d+reg*(w@w)),2*(x.T@d+reg*w)


def adam(x,y,reg):
    m,v,w = np.zeros((3,x.shape[1]))
    for i in range(1,129):
        _,grad = objective(x,y,w,reg)
        m = .9*m+.1*grad
        v = .999*v+.001*grad*grad
        w -= .01*m/(1.-.9**i)/(np.sqrt(v/(1.-.999**i))+1.e-8)
    return w


def fit(batch,reg,method):
    check(method in ("direct","bp") and reg in LAMBDAS,"arm")
    f = ridge if method=="direct" else adam
    return tuple(f(x,y,reg).astype("<f4") for x,y in zip(batch.design,batch.targets()))


def digest(weights):
    return sha256(b"".join(w.astype("<f4").tobytes() for w in weights)).hexdigest()


def logits(batch,weights):
    score,confidence = (x@w.astype(float) for x,w in zip(batch.design,weights))
    return np.column_stack(((confidence+score)*.5,(confidence-score)*.5,1-confidence))


def actions(table,cut):
    check(cut in CUTS,"threshold")
    if cut is None:
        return np.full(len(table),2)
    top = table.argmax(axis=1)
    margin = np.sort(table,axis=1)[:,-2:]
    return np.where(margin[:,1]-margin[:,0]>cut,top,2)


def counts(y,z):
    check(len(y)==len(z) and np.array_equal(np.bincount(y,minlength=3),[len(y)//3]*3),"balanced")
    return [int(np.sum(v)) for v in ((y==z)&(z<2),(y!=z)&(y<2)&(z<2),(y==2)&(z<2))]


def order(test,reg,idx):
    h,w,u = test["counts"]
    return h-9*w-8*u,h-4*w-3*u,test["raw"],-w-u,-reg,-idx


def select(batch,val,method):
    trials = []
    for reg in LAMBDAS:
        weights = fit(batch,reg,method)
        loss = sum(objective(x,y,w,reg)[0] for x,y,w in zip(batch.design,batch.targets(),weights))
        scores = logits(val,weights)
        raw = int(np.sum(actions(scores,0.)==val.label))
        for i,cut in enumerate(CUTS):
            chosen = actions(scores,cut)
            trials.append(dict(reg=reg,cut=cut,hash=digest(weights),loss=loss,raw=raw,
                               counts=counts(val.label,chosen),index=i))
    best = max(range(len(trials)),key=lambda j:order(trials[j],trials[j]["reg"],trials[j]["index"]))
    return dict(pick=best,trials=trials)


def data(e,name):
    a = features(e,text.examples("train",text.SOURCES),name)
    v = features(e,text.examples("selection",("air",)),name)
    check(len(a.label)==72 and len(v.label)==12,"size")
    return a,v


def run(root):
    e = s.h.Engine(root)
    results = {}
    for name in FEATURES:
        a,v = data(e,name)
        results[name] = {m:select(a,v,m) for m in ("direct","bp")}
    return dict(table=results,fresh=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
