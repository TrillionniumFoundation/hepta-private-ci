"""Joint error accounting before and after public-history transport."""
import os
from pathlib import Path
from math import comb
import time
import numpy as np

from mixture import (torch,Pairs,payoff,price,Book,Law,DESIGN,DEN,initialize,read,check_sources,digest,dump,require)
from tree_exit_eval import samples,panel_for,weights,NAMES
from tree_safe_eval import codes
from tree_policy_eval import lookup
from two_eval import convert

NAMES_FIT=("mixture","level")


class Panel:
    def __init__(self,net,data,name,frozen):
        self.name=name
        matrix,group=data[name]
        panel=panel_for(data["train"][0],matrix)
        self.law=Law(panel.tree)
        self.book=Book(net,panel,self.law)
        self.code=codes(panel)
        self.w=weights(group)[0]
        self.idx,lost=lookup(frozen["codes"],self.code[:3])
        require(not any(lost),"transfer")
        self.starts=np.r_[0,np.cumsum(frozen["dates"][:3])]
        self.end=[np.zeros(n,bool) for n in self.law.tree.width[:3]]

    def values(self,y,w):
        return float(price(self.law,y,self.end,w))

    def load(self,i,fit):
        self.i=i
        p=Pairs(self.book,i)
        self.p=p
        self.errors={"on":self.book.rewards(self.book.on[i][None])[1][0]}
        self.cap={"on":self.book.on[i]}
        for k in NAMES_FIT:
            words=convert(fit[k]["reports"][i]["everyone"]["settled"],self.idx,self.starts)
            z,cap=p.settle(words/DEN)
            require(np.array_equal(z,words),"settlement")
            self.cap[k]=cap
            self.errors[k]=self.book.rewards(cap[None])[1][0]

    def diff(self,k,w):
        a,b=self.errors["on"],self.errors[k]
        return self.values(payoff(b,self.p.fee),w)-self.values(payoff(a,self.p.fee),w)

    def account(self,k,w):
        a,b=self.errors["on"],self.errors[k]
        game=np.zeros(16)
        for j in range(16):
            active=np.array([j&(1<<u) for u in range(4)],bool)
            e=np.where(active,b,a)
            game[j]=self.values(payoff(e,self.p.fee),w)
        attr=np.zeros(4)
        for i in range(4):
            u=1<<i
            for j in range(16):
                if not j&u:
                    attr[i]+=(game[j+u]-game[j])/(4*comb(3,j.bit_count()))
        require(abs(attr.sum()-self.diff(k,w))<1.e-11,"efficiency")
        return dict(value=game.tolist(),shapley=attr.tolist())


def transport(train,dest):
    ids,gaps=lookup(train.code,dest.code)
    require(not any(gaps),"support")
    source=train.law.tree.raw
    result=[train.w]
    info=[]
    for t,assoc in enumerate(ids):
        target=np.bincount(dest.law.tree.raw[t],weights=dest.w)
        before=np.bincount(source[t],weights=train.w)
        after=np.zeros_like(before)
        after[assoc]=target
        w=train.w*(after/before)[source[t]]
        error=abs(w.sum()-1.)
        for d in range(t+1):
            p=np.bincount(source[d],weights=w)
            q=np.zeros_like(p)
            q[ids[d]]=np.bincount(dest.law.tree.raw[d],weights=dest.w)
            error=max(error,float(abs(p-q).max()))
        require(error<2.e-12 and w.min()>=0.,"matched prefix law")
        info.append(dict(error=error,tv=float(.5*abs(after-before).sum()),
                         effective=float(1./(w@w)),support=int((w>0.).sum()),ratio=float((after/before).max())))
        result.append(w)
    return ids,result,info


def match(train,dest,ids):
    j=ids[-1]
    for k in train.cap:
        require(np.array_equal(train.cap[k][j],dest.cap[k]),"old deliveries")
    for name in ("phys","z"):
        src=getattr(train.book,name)[train.i].numpy()
        dst=getattr(dest.book,name)[train.i].numpy()
        require(np.array_equal(src[j],dst),"proposal")
    return True


@torch.no_grad()
def run(root):
    out=Path("mixture-shift.json")
    require(not out.exists(),"new")
    t=time.monotonic()
    files=("MIXTURE_SHIFT.md","mixture_shift.py","tree_safe_eval.py","tree_policy.py","two_pair.py",
           "mixture.py","mixture_eval.py","tree_exit.py","tree_exit_eval.py","fluid.py",
           *(k+"-"+s+".json" for k in NAMES_FIT for s in ("training","evaluation")))
    hashes={k:digest(k) for k in files}
    fit={k:read(k+"-training.json")for k in NAMES_FIT}
    ref={k:read(k+"-evaluation.json")for k in NAMES_FIT}
    for v in (*fit.values(),*ref.values()):
        check_sources(v)
    net,_,_=initialize(False)
    data=samples(root)
    a=Panel(net,data,"train",fit["level"])
    others=[Panel(net,data,key,fit["level"]) for key in NAMES[1:]]
    routes={b.name:transport(a,b)for b in others}
    results={k:[] for k in NAMES_FIT}
    error=0.
    for i in range(len(DESIGN)):
        a.load(i,fit)
        for b in others:
            b.load(i,fit)
            match(a,b,routes[b.name][0])
        for k in NAMES_FIT:
            r={"train":a.account(k,a.w)}
            for b in others:
                _,weights,_=routes[b.name]
                destination=b.account(k,b.w)
                path=[a.diff(k,w) for w in weights]+[b.diff(k,b.w)]
                r[b.name]=dict(path=path,transported=a.account(k,weights[-1]),target=destination)
            for u in [a,*others]:
                recorded=ref[k]["panels"][u.name]["models"][i]
                for old,new in (("on","on"),("everyone",k)):
                    value=u.values(payoff(u.errors[new],u.p.fee),u.w)
                    error=max(error,abs(value-recorded[old]["recursive"]))
            results[k].append(r)
        print(i,error,time.monotonic()-t,flush=True)
    require(error<2.e-12 and all(digest(k)==v for k,v in hashes.items()),"price replay")
    dump(out,dict(sources=hashes,records=results,error=error,seconds=time.monotonic()-t,
                  transport={k:v[-1]for k,v in routes.items()}))


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
