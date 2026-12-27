"""Streaming accepted labels only, conditional on retained frozen representations."""
from itertools import permutations
from pathlib import Path
from functools import lru_cache
import sys
import json
import numpy as np
import menu_three as t

m = t.m
ORDERS = list(permutations(range(3)))


class Head:
    def __init__(self,x,y,k):
        self.x,self.y = x,y
        self.labels = np.eye(k)
        self.w = np.zeros((x.shape[1],k))
        self.p = np.eye(x.shape[1])/4
        self.owners = np.zeros(len(y),dtype=np.int64)
        self.edits = 0

    def event(self,owner,rows,add):
        m.check(owner in (0,1,2,3))
        bit = 1<<owner
        for i in rows:
            old = int(self.owners[i])
            new = old|bit if add else old&~bit
            self.owners[i] = new
            sign = int(bool(new))-int(bool(old))
            if not sign:
                continue
            x = self.x[i]
            v = self.p@x
            d = 1+sign*(x@v)
            m.check(d>0)
            self.w += (sign/d)*np.outer(v,self.labels[self.y[i]]-x@self.w)
            self.p -= (sign/d)*np.outer(v,v)
            self.edits += 1


def panel(data):
    doc = data["massive_panel"]
    ids,langs,y = m.layout(doc)
    cat = np.array(doc["owners"])
    options = [np.flatnonzero(cat==i) for i in range(18)]
    masks = np.zeros((4,2,m.DEV),bool)
    for j,k in enumerate("msq"):
        x,(_,chosen) = m.teacher(data,k,options)
        if j==0:
            main = x
        masks[j,0,:m.N] = cat[chosen[:m.N]]==cat[y[:m.N]]
        masks[j,1,:m.N] = chosen[:m.N]==y[:m.N]
    masks[3,:,m.N:] = True
    m.check(len(set(ids[:m.N]))==m.N)
    m.check(masks[:3].any(axis=0).sum(axis=1).tolist()==[226,114])
    alt = np.column_stack((m.unpack(data,"e","features")/31,np.ones(m.SIZE)))
    return {"m":main,"e":alt},masks,cat,y,langs[m.DEV:]


def prediction(q,a,b,cat):
    domain = m.top(q@a)
    logits = np.where(cat[None,:]==domain[:,None],q@b,-np.inf)
    return np.column_stack((domain,m.top(logits)))


def reference(x,y,k,mask):
    a = x[mask]
    r = np.vstack((a,2*np.eye(x.shape[1])))
    b = np.vstack((np.eye(k)[y[mask]],np.zeros((x.shape[1],k))))
    w,_,rank,_ = np.linalg.lstsq(r,b,rcond=None)
    m.check(rank==x.shape[1])
    return w,np.linalg.inv(r.T@r)


def run(x,masks,cat,y,lang,labels,known):
    q,x = x[m.DEV:],x[:m.DEV]
    y0,y = y[m.DEV:],y[:m.DEV]
    targets = [(cat[y],18),(y,60)]
    fresh = lang>=4
    rows = [[np.flatnonzero(v) for v in group] for group in masks]
    start = 8 if labels else 0

    @lru_cache(None)
    def batch(active,erase=-1):
        ids = [j for j in range(4) if active>>j&1]
        keep = masks[ids].any(axis=0)
        if erase>=0:
            keep &= ~masks[erase]
        refs = [reference(x,t,k,z) for (t,k),z in zip(targets,keep)]
        choices = prediction(q,refs[0][0],refs[1][0],cat)
        return refs,choices,keep

    md = dict(weight=0.,inverse=0.)
    paths = []
    written = 0
    monotone = 0
    checks = 0
    deletion = []
    by_state = {}
    digest = {}
    for enter in ORDERS:
        first = None
        for leave in ORDERS:
            active = start
            heads = [Head(x,t,k) for t,k in targets]
            if labels:
                for j,h in enumerate(heads):
                    h.event(3,rows[3][j],True)
            initial = batch(start)[1]
            scores = [int((initial[fresh,1]==y0[fresh]).sum())]
            for index,source in enumerate(enter+leave):
                add = index<3
                active = active|1<<source if add else active&~(1<<source)
                refs,desired,mask = batch(active)
                for j,h in enumerate(heads):
                    h.event(source,rows[source][j],add)
                    old = h.edits
                    h.event(source,rows[source][j],add)
                    m.check(h.edits==old)
                    m.check(np.array_equal(h.owners>0,mask[j]))
                    md["weight"] = max(md["weight"],float(np.abs(h.w-refs[j][0]).max()))
                    md["inverse"] = max(md["inverse"],float(np.abs(h.p-refs[j][1]).max()))
                got = prediction(q,heads[0].w,heads[1].w,cat)
                m.check(np.array_equal(desired,got),"action differs")
                checks += 1
                score = int((got[fresh,1]==y0[fresh]).sum())
                scores.append(score)
                state = str(active&7)
                if state not in by_state:
                    by_state[state] = score
                    digest[state] = m.digest(got.tolist())
                m.check(score==by_state[state])
                if index==2:
                    m.check(known==[int((got[lang==i,1]==y0[lang==i]).sum()) for i in range(10)])
                if not add:
                    _,wrong,bad = batch(active,source)
                    extra = (mask&~bad).sum(axis=1)
                    deletion.append([*map(int,extra),int((got[fresh,1]!=wrong[fresh,1]).sum()),
                                     int((got[fresh,0]!=wrong[fresh,0]).sum())])
            m.check(active==start and np.array_equal(got,initial))
            if first is None:
                first = scores[:4]
            m.check(first==scores[:4])
            paths.append(scores)
            written += sum(h.edits for h in heads)
        monotone += int(all(a<=b for a,b in zip(first,first[1:])))
    m.check(max(md.values())<1e-9 and checks==216)
    lost = np.asarray(deletion)
    return dict(errors=md,checks=checks,edits_including_seed=written,by_state=by_state,
                monotone=monotone,digest=m.digest(digest),paths=m.digest(paths),
                exits=len(lost),unwanted=int(np.count_nonzero(lost[:,:2].sum(axis=1))),
                action_affected=int(np.count_nonzero(lost[:,2])),
                worst=lost.max(axis=0).tolist())


def study(base,more):
    features,masks,cat,y,lang = panel(t.inputs(base,more))
    prior = json.loads((m.HOME/"menu_three.json").read_bytes())
    out = {}
    for mode in ["msq","labels_msq"]:
        for enc,x in features.items():
            scores = prior["results"][mode][enc]["scores"]["direct_step"]
            out[mode+"/"+enc] = run(x,masks,cat,y,lang,mode!="msq",scores)
    return dict(overlap=[np.bincount(z,minlength=4).tolist() for z in masks[:3,:,:m.N].sum(axis=0)],
                runs=out,production=False,settlement=False)


if __name__=="__main__":
    print(m.encode(study(*map(Path,sys.argv[1:]))).decode())
