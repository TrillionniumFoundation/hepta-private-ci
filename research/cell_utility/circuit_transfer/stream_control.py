"""Score the timed path outside timing, then aggregate paired decisions by source ID."""
from pathlib import Path
import json
import sys
import numpy as np
import protected_stream as live

p,m,ce = live.p,live.m,live.ce
require = live.require


def control(x,y,old,prior,tests,teachers):
    cache = ce.cache(old)
    students = [live.Student(2*prior,cache,t) for t in live.MODES]
    q = np.vstack([old,*[panel[0] for panel in tests.values()]])
    anchor_scores = old@(2*prior)
    counts = maximum = anchor = normal = 0
    per_model = [0,0,0]
    for e in live.events(teachers,live.BITS,live.BITS):
        changes = [live.apply(h,e,x,y) for h in students]
        require(len(set(changes))==1)
        for i,s in enumerate(students):
            per_model[i] = max(per_model[i],s.dynamic_bytes())
            normal = max(normal,live.magnitude(s.g@s.c+s.c-s.d))
        if not changes[0]:
            continue
        counts += 1
        scores = [ce.scores(q,h.model,"factor") for h in students]
        ref = m.top(scores[0])
        for v in scores:
            maximum = max(maximum,live.magnitude(v-scores[0]))
            anchor = max(anchor,live.magnitude(v[:len(old)]-anchor_scores))
            require(np.array_equal(m.top(v),ref))
            require(np.array_equal(m.top(v[:len(old)]),m.top(anchor_scores)))
    for h in students:
        live.terminal(h)
    require(max(maximum,normal,anchor)<1e-8 and counts==228)
    return dict(max_error=maximum,max_normal=normal,max_anchor=anchor,edits=counts,rows=len(q),
                sizes=dict(zip(live.MODES,per_model)))


def resilience(gains):
    gains = list(map(int,gains))
    require(gains and all(-6<=g<=6 for g in gains))
    sums = sum(gains)
    order = sorted(gains,reverse=True)
    residual = sums
    k = 0
    while residual>0:
        residual -= order[k]
        k += 1
    return dict(win=sum(g>0 for g in gains),loss=sum(g<0 for g in gains),tie=gains.count(0),
                net=sums,histogram=[gains.count(j) for j in range(-6,7)],
                deletion_to_nonpositive=k,remaining=residual)


def decisions(x,y,old,prior,panels):
    q = np.vstack([a for a,_,_ in panels.values()])
    acts = {k:p.run(k,x,y,old,prior,q)[2] for k in ("solve","unprotected")}
    acts["parent"] = m.top(q@(2*prior))
    for k in ("B16","L16"):
        acts[k] = m.top(p.external_bp(x,y,prior,q,k=="L16"))
    pin = json.loads((m.HOME/"protected.json").read_bytes())["scores"]
    result = {}
    groups = {}
    off = 0
    for key,(test,labels,lang) in panels.items():
        n = len(test)//10
        require(np.array_equal(lang,np.tile(np.arange(10),n)))
        require(np.all(labels.reshape(-1,10)==labels[::10,None]))
        right = {}
        for k,row in acts.items():
            ok = row[off:off+len(test)]==labels
            require(np.bincount(lang[ok],minlength=10).tolist()==pin[key][k]["lang"])
            right[k] = ok.reshape(n,10)[:,4:].astype(int)
        block = {}
        for k,v in right.items():
            if k=="solve":
                continue
            delta = right["solve"]-v
            pairs = delta.sum(axis=1).tolist()
            block[k] = dict(gained=int((delta>0).sum()),broken=int((delta<0).sum()),
                            **resilience(pairs))
            groups.setdefault(k,[]).extend(pairs)
        result[key] = block
        off += len(test)
    require(off==len(q))
    result["all"] = {k:resilience(vals) for k,vals in groups.items()}
    return result


def report(*paths):
    return dict(control=control(*live.setup(*paths)),paired=decisions(*p.setup(*paths)),
                descriptive=True,production=False)


if __name__=="__main__":
    print(m.encode(report(*map(Path,sys.argv[1:]))).decode())
