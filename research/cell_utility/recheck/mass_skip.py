"""Immutable support and overhead of exact short-circuiting on public tasks."""
from dataclasses import dataclass
from pathlib import Path
import json
import sys
import numpy as np
from .mass_cross import archive,build,guarded
from .mass_preserve import fit,prepare,infer
from .mass_inputs import need,code
from .mass_score import decision
from .mass_direct import best
from .mass_clock import unit

OFFSET = np.arange(60)*1e-10


def error(c):
    # Broad budget for both precisions, including the 64-input dot, square,
    # and at most 582 hidden contributions to one output.
    return 7e-5*np.abs(c).sum(0)+1e-10


def separate(s,radius):
    need(s.ndim==2 and radius.shape==(s.shape[1],) and np.all(radius>=0),"shape")
    adj = s-OFFSET
    indices = np.arange(len(s))
    win = adj.argmax(1)
    bound = adj+radius
    bound[indices,win] = -np.inf
    ok = adj[indices,win]-radius[win]>bound.max(1)+1e-11
    return win,ok


@dataclass(frozen=True)
class Engine:
    ready: tuple
    active: np.ndarray
    parent: np.ndarray
    mixed: tuple|None

    def query(self,x,mode,audit=False):
        need(x.ndim==2 and x.shape[1]==64 and len(x)>0,"batch")
        base = x@self.parent
        top = best(base)
        allow = self.active[top]
        q = int(allow.sum())
        if mode=="full":
            raw = best(infer(self.ready,x))
            return np.where(allow&self.active[raw],raw,top),(len(x),0,0.)
        need(mode in ("shared","short","mixed"),"mode")
        if mode=="shared":
            mask = slice(None)
        elif q==0 or not self.active.any():
            return top,(0,0,0.)
        else:
            mask = np.flatnonzero(allow)
        rows,p = x[mask],base[mask]
        peak,backup = 0.,0
        model,cor = self.ready
        if model[0]=="quadratic" and cor is None:
            w = unit(rows)
            u,c = model[2:]
            if mode=="mixed":
                need(self.mixed is not None,"cache")
                u32,c32,radius = self.mixed
                v = w.astype("f")@u32.T
                s = p+(v*v)@c32
                raw,clear = separate(s,radius)
                uncertain = ~clear
                backup = int(uncertain.sum())
                if backup:
                    r = w[uncertain]@u.T
                    raw[uncertain] = best(p[uncertain]+(r*r)@c)
                if audit:
                    ref = p+((w@u.T)**2)@c
                    peak = float(np.max(abs(ref-s)/radius))
                    need(peak<1 and np.array_equal(raw,best(ref)),"mixed observations")
            else:
                t = w@u.T
                raw = best(p+(t*t)@c)
        else:
            need(mode!="mixed","no mixed model")
            raw = best(infer(self.ready,rows))
        if mode=="shared":
            return np.where(allow&self.active[raw],raw,top),(len(rows),backup,peak)
        take = self.active[raw]
        top[mask[take]] = raw[take]
        return top,(len(rows),backup,peak)


def compile_head(model,p,y,mixed):
    active = np.bincount(y,minlength=60)>0
    cache = None
    if mixed and active.any():
        h,extra = model
        need(h[0]=="quadratic" and extra is None,"model")
        u,c = h[2:]
        need(u.shape==(len(c),64) and c.shape[1]==60 and len(u)<=582,"support")
        need(np.max(abs(np.linalg.norm(u,axis=1)-1))<=1e-10 and
             np.max(abs(c))<64 and np.max(abs(p))<=1,"range")
        cache = u.astype("f"),c.astype("f"),error(c)
    return Engine(model,active,2*p,cache)


def controls():
    s = np.zeros((3,60))
    s[0,0] = 1
    s[1,1] = OFFSET[1]
    s[2,2] = .004
    a,b = separate(s,np.full(60,.003))
    need(a.tolist()==[0,0,2] and b.tolist()==[True,False,False],"near ties")
    x = np.zeros((1,64))
    x[0,-1] = 1
    p = np.zeros((64,60))
    y = np.arange(2)
    c = np.zeros((1,60))
    c[0,1] = 1.5e-10
    h = compile_head((("quadratic",2*p,x,c),None),p,y,True)
    ans,counts = h.query(x,"mixed",True)
    need(counts[1]==1 and ans[0]==1,"fallback")
    other = c.copy()
    other[0,2] = 1.
    h = compile_head((("quadratic",2*p,x,other),None),p,y,True)
    need(h.query(x,"mixed",True)[0][0]==0,"unsupported rival")
    stop = compile_head((("linear",2*p),None),p,np.array([],dtype=int),False)
    need(stop.query(x,"mixed")[1][:2]==(0,0),"withdrawal")
    return True


def evaluate(root):
    x,p,sets,q = archive(root)
    need(all(np.max(abs(z))<=4 and np.all(z[:,63]==1) for z in q),"input")
    base = json.loads(Path(__file__).with_name("mass_cross.json").read_bytes())
    pinned = json.loads(Path(__file__).with_name("mass_preserve.json").read_bytes())
    result = {}
    for kind in [*range(8),"Bfix","train"]:
        is_h = isinstance(kind,int)
        ix,y = sets[kind if is_h else 7]
        if is_h:
            ready = build("H",x[ix],y,p,q[0]),None
            stamps = base["stamps"]["mask"+str(kind)+"+"]
        else:
            ready = fit(kind,x[ix],y,p,q[0],prepare(kind,q[0]))
            stamps = pinned["stamps"][kind+"+"]
        engine = compile_head(ready,p,y,is_h)
        out = []
        for j,query in enumerate(q):
            full,_ = engine.query(query,"full")
            need(decision(full)==stamps[j],"pinned decision")
            for m in ("short","shared"):
                a,v = engine.query(query,m)
                need(np.array_equal(full,a),"same")
            m = "mixed" if is_h else "short"
            a,v = engine.query(query,m,True)
            need(np.array_equal(full,a),"all columns")
            out.append(v)
        result[str(kind)] = dict(panels=out,
            mixed_bytes=sum(z.nbytes for z in engine.mixed or ()))
    return dict(masks=result,tests=controls(),count=sum(len(i) for i in q))


if __name__=="__main__":
    print(code(evaluate(sys.argv[1])))
