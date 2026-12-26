"""Exchange-equivariant slot projection, protected multiclass edits and BP comparison."""
from itertools import product
from pathlib import Path
import json
import re
import sys
import time

import numpy as np

import correction_fit as h
from correction_fit import check,p,text,reading,task
import shared_cone as sc

MENU = dict(write=list(product((1.,100.),(.0001,.01,.1,1.))),
            cone=list(product((.0001,.01),(.25,1.,2.,4.))),
            bp=list(product((1.,30.),(.001,.003),(64,256))))
PATTERN = re.compile(r"\b[AB]\b")


def canonical(line):
    got = PATTERN.findall(line)
    check(got in (["A","B"],["B","A"]),"two distinct named slots")
    flag = int(got[0]=="B")
    return PATTERN.sub(lambda m:"AB"["AB".index(m.group())^flag],line),flag


def restore_classes(pred,flips):
    return np.where(pred<2,pred^flips,pred)


class Inputs:
    def __init__(self,e,rows,tag):
        screens = [canonical(v.text) for v in rows]
        self.lines = list(dict.fromkeys(line for line,_ in screens))
        where = {line:i for i,line in enumerate(self.lines)}
        self.inv = np.array([where[line] for line,_ in screens])
        self.flips = np.array([f for _,f in screens])
        self.y = np.array([r.teacher for r in rows])
        ids = [e.token.encode(line)+([4] if tag else []) for line in self.lines]
        self.ids = ids
        pairs = [e.model.forward(tokens) for tokens in ids]
        x = np.stack([a[-1] for a,_ in pairs])
        z = np.stack([b[-1] for _,b in pairs])
        tags = restore_classes(self.y,self.flips)
        labels = np.empty(len(self.lines),dtype=int)
        labels[self.inv] = tags
        check(np.array_equal(labels[self.inv],tags),"teacher conflicts")
        self.batch = p.Batch.raw(x,z,e.labels[labels])

    def map(self,e,logits,cut):
        top,chosen = h.live(logits,e.labels,cut)
        mapped = restore_classes(chosen[self.inv],self.flips)
        truth = (top[:,None]==e.labels)
        code = np.where(truth.any(axis=1),truth.argmax(axis=1),3)
        raw = restore_classes(code[self.inv],self.flips)
        return raw,mapped


def train(e,tag):
    sample = Inputs(e,text.examples("train",text.SOURCES),tag)
    check(len(sample.lines)==72,"training size")
    return sample.batch,p.language(e.model,e.token,reading.PROTECT)


def contrasts(e,a,z,penalty,margin):
    x = np.vstack((a.x,z.x))
    hidden = np.vstack((a.h,z.h))
    winner = np.r_[a.y,(z.h@e.u.T).argmax(1)]
    count = len(a.y)
    rhs = -sc.gaps(hidden,e.u,winner)
    rhs[:count] += margin
    rhs[count:] *= .5
    rhs[np.arange(len(x)),winner] = -np.inf
    gram = z.x.T@z.x/len(z.y)
    g = gram+penalty*np.trace(gram)/len(gram)*np.eye(len(gram))
    delta,details = sc.solve(x,g,e.u,winner,rhs)
    deficit = rhs-sc.gaps(x@e.materialize(delta),e.u,winner)
    details.update(train_after=float(deficit[:count].max()),old_after=float(deficit[count:].max()))
    return delta,details


def fit(e,a,z,method,idx):
    cfg = MENU[method][idx]
    if method=="cone":
        return contrasts(e,a,z,*cfg)
    if method=="write":
        return h.solve(h.stats(a,e.u,e.labels),z.x,*cfg),{}
    return h.adam(a,e.u,z.x,np.zeros_like(e.w),*cfg),{}


def trial(e,a,z,val,method,idx):
    patch,details = fit(e,a,z,method,idx)
    d = e.materialize(patch)
    old = p.movement(z,e.u,d)
    logits = val.batch.logits(d,e.u)
    results = []
    for cut in range(4):
        raw,acts = val.map(e,logits,cut)
        gain = task.net(task.price(val.y,acts))
        correct = int((raw==val.y).sum())
        legal = int((raw!=3).sum())
        pref = (-h.loss(old),gain,correct,legal,-old["kl"],-old["changed"],-idx,-cut)
        results.append((pref,dict(net=str(gain),cut=cut,adopted=int((acts<2).sum()))))
    pref,best = max(results,key=lambda r:r[0])
    result = dict(id=idx,config=MENU[method][idx],selected=best,legal=legal,correct=correct,
                  old=old,defect=h.loss(old),matrix=p.digest(e.w+d),proposal=p.digest(patch.astype("<f4")),
                  train=int((a.logits(d,e.u).argmax(1)==a.y).sum()),details=details,
                  net=[r[1]["net"] for r in results])
    return pref,result


def selection(root):
    e = h.Engine(root)
    out = {}
    for tag in (False,True):
        t0 = time.perf_counter_ns()
        a,z = train(e,tag)
        val = Inputs(e,text.examples("selection",("air",)),tag)
        t1 = time.perf_counter_ns()
        methods = {}
        for name,grid in MENU.items():
            tests = [trial(e,a,z,val,name,i) for i in range(len(grid))]
            _,pick = max(tests,key=lambda r:r[0])
            methods[name] = dict(chosen=pick["id"],rows=[v for _,v in tests])
        out[str(int(tag))] = dict(methods=methods,encode_ns=t1-t0,fit_ns=time.perf_counter_ns()-t1)
    return dict(table=out,base=p.digest(e.w),test=False)


if __name__=="__main__":
    print(json.dumps(selection(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
