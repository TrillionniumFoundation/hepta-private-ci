"""Production-independent native arithmetic on every reachable prefix of the frozen Q24 books."""
from collections import Counter
from ctypes import CDLL,c_uint64
from hashlib import sha256
import json
import os
import random
import sys

from shrink import LIMIT,REFUSE,WORD,shrink,workload
from native_rebill import bind as rebill
from native_debit import bind as debit
from debit import PRICES,UNIT,reserve
from rebill import CAP, REFUSE as BAD
from two_pair import (np,torch,time,Law,Book,Pairs,DESIGN,DEN,read,dump,digest,Path,initialize,
                      check_sources,codebook,require)
from tree_exit_eval import NAMES,samples,panel_for
from fluid_eval import translated
from tree_policy_eval import lookup


def evidence():
    z=read("shrink-build.json")
    require(z["backend"]=="hia-direct" and not z["external_assembler"] and not z["llvm"] and
            z["core_admitted"] and not z["adopted"] and all(t["status"]=="proved" for t in z["checks"])
            and [t["claim"] for t in z["checks"]]==["core_admission","encoding_check","lowering_refinement"],
            "claims")
    raw=(json.dumps(workload(),separators=(",",":"))+"\n").encode()
    price=Path("cost.json").read_bytes().replace(b"1260",b"1350")
    require(z["source"]==digest("shrink.hia") and z["workload"]==sha256(raw).hexdigest()
            and z["objective"]==digest("objective.json") and z["cost"]==sha256(price).hexdigest(),"inputs")
    return z


def bind(path):
    z=evidence()
    require(z["shared"]==digest(path) and z["bytes"]==path.stat().st_size,"object")
    fn=CDLL(str(path.resolve())).shrink
    fn.argtypes=[c_uint64,c_uint64]
    fn.restype=c_uint64
    require(z["shared"]==digest(path),"unchanged")
    return fn


def challenge(fn):
    total=bad=0
    def test(a,b):
        nonlocal total,bad
        y=fn(a,b)
        require(y==shrink(a,b),"native quotient")
        bad+=int(y==REFUSE)
        total+=1
    for c in workload()["cases"]:
        test(*c["arguments"])
    rng=random.Random(18139)
    for _ in range(10000):
        a=rng.randrange(LIMIT+1)
        q=a>>8
        for v in (q,(q-1)%WORD,q+1,q+2**56,rng.randrange(WORD)):
            test(a,v)
        test(LIMIT+1+rng.randrange(512),q)
    return dict(total=total,rejected=bad)


class Native:
    def __init__(self,paths):
        a,b,c,d=paths
        self.quot=bind(a)
        self.pair=rebill(b,d)
        self.pay=debit(c)
        self.calls=Counter()

    def amount(self,word,d):
        require(type(word) is int and 0<=word<=DEN and type(d) is int and 0<=d<=CAP,"operands")
        self.calls["products"]+=1
        v=0
        for k in range(0,25,2):
            digit=(word>>k)&3
            if digit:
                v=self.pair.scale(v,d<<k,digit)
                self.calls["digits"]+=1
                require(v<=LIMIT,"product limit")
        require(v==d*word,"full numerator")
        for _ in range(3):
            v=self.quot(v,v>>8)
            self.calls["quotients"]+=1
            require(v!=REFUSE,"quotient")
        require(v==d*word//DEN,"amount")
        return v

    def order(self,state,words,offset,d):
        prior,held,cash=state
        mag=[self.amount(w,abs(x)) for w,x in zip(words,d,strict=True)]
        signed=tuple(-m if x<0 else m for m,x in zip(mag,d,strict=True))
        # Use the exact integer change as a signed multiple of four.
        due=[self.pair.settle(b,CAP+p,4*(CAP+s),CAP+s)
             for b,p,s in zip(offset,prior,signed,strict=True)]
        self.calls["settlements"]+=4
        if BAD in due:
            return None
        require(all(b+s-p==a for b,s,p,a in zip(offset,signed,prior,due,strict=True)) and
                sum(due)==sum(offset),"daily conservation")
        qty=tuple(v*(16//price) for v,price in zip(due,PRICES,strict=True))
        z=reserve(self.pay,held,qty,cash)
        if z is None:
            return None
        self.calls["debits"]+=4
        require(cash-z[1]==16*sum(offset),"cash landing")
        return (signed,*z),due


def negative(native):
    zero=(0,)*4
    a=(zero,zero,UNIT*15)
    require(native.order(a,(DEN,)*4,[0]*4,[-1,1,0,0]) is None,"overdraft")
    require(native.order((zero,zero,0),zero,[1]*4,zero) is None,"cash")
    require(native.order((zero,(DEN,)*4,UNIT*15),zero,[1]*4,zero) is None,"holding")
    for w in (-1,DEN+1,2**32,True):
        try:
            native.amount(w,1)
        except ValueError:
            continue
        raise AssertionError("invalid word")
    native.calls.clear()


def ledger(op,p,x,amounts):
    l=p.l
    state=[((0,)*4,(0,)*4,15*UNIT)]
    replay=np.zeros_like(amounts)
    for t in range(4):
        loc=l.leaf[l.at[t]]
        parent=[0]*len(loc) if t==0 else l.parent[t-1]
        heads=x[p.where[loc,t]] if t<3 else np.zeros((len(loc),4),np.int64)
        rows=[]
        for j,q in enumerate(loc):
            new=op.order(state[parent[j]],heads[j].tolist(),p.old[q,t].tolist(),p.d[q,t].tolist())
            require(new is not None,"native rejection")
            step,due=new
            require(not t==3 or not any(step[0]),"terminal")
            rows.append(step)
            replay[q,t]=due
        group=l.tree.raw[t][l.tree.first]
        replay[:,t]=replay[loc[group],t]
        state=rows
    require(np.array_equal(replay,amounts),"integer parity")
    return replay


def control(row,ids,cut,split):
    def part(a):
        return np.concatenate([a[cut[t]+np.asarray(z)] for t,z in enumerate(ids)])
    a=np.asarray(row["settled"])
    if split:
        return np.concatenate([part(x) for x in np.split(a,2)])
    return np.tile(part(a),2)


@torch.no_grad()
def run(root,paths,split):
    begin=time.monotonic()
    prefix="two" if split else "fluid"
    dest=Path(prefix+"-native.json")
    require(not dest.exists(),"new")
    src=prefix+"-training.json"
    fit=read(src)
    check_sources(fit)
    cut=np.r_[0,np.cumsum(fit["dates"][:3])]
    images=list(map(digest,paths))
    native=Native(paths)
    checks=challenge(native.quot)
    negative(native)
    net,train,_=initialize(False)
    data=samples(root)
    stats={}
    for key in NAMES:
        panel=panel_for(data["train"][0],data[key][0])
        ids,missing=lookup(fit["codes"],codebook(panel))
        require(not any(missing),"coverage")
        book=Book(net,panel,Law(panel.tree))
        native.calls.clear()
        h=sha256()
        for j,z in enumerate(fit["reports"]):
            p=Pairs(book,j)
            for label in ("constant","recursive"):
                item=z["controls"][label]
                words=control(item,ids,cut,split)
                if split:
                    q=np.concatenate([translated(a,ids,cut) for a in np.split(np.array(item["x"]),2)])
                    k,amt=p.settle(q)
                else:
                    k,amt=p.diagonal.settle(translated(item["x"],ids,cut))
                    k=np.tile(k,2)
                require(np.array_equal(k,words),"committed actions")
                ledger(native,p,words,amt)
                h.update(amt.astype("<i8").tobytes())
        stats[key]=dict(n=book.law.n,nodes=book.law.tree.width,calls=dict(native.calls),amounts=h.hexdigest())
        print(key,native.calls,time.monotonic()-begin,flush=True)
    require(images==list(map(digest,paths)),"immutable programs")
    files=("shrink.hia","shrink.py","shrink-build.json","word_native.py","native_rebill.py","native_quarter.py",
           "native_debit.py","quarter-build.json","prorate-build.json","debit-build.json","two_pair.py","fluid.py",
           "fluid_eval.py","tree_exit_eval.py","tree_policy_eval.py",src)
    dump(dest,dict(sources={k:digest(k) for k in files},split=split,images=images,checks=checks,
                   panels=stats,seconds=time.monotonic()-begin))


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]),[Path(k) for k in sys.argv[2:]],sys.argv[1]=="split")
