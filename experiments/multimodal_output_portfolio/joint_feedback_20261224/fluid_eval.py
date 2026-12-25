"""Revalue frozen real and Q24 policies with only the public signal history as a key."""
import json
import os

from fluid import (np,torch,time,Law,Book,Portfolio,read,require,check_sources,initialize,
                   digest,codebook,Path,DESIGN,DEN,utility,inverse,BASE)
from tree_exit import price
from tree_exit_eval import samples, weights, panel_for, individual, NAMES
from tree_policy_eval import lookup

PLANS = ("on","off","recursive_grid","constant_grid","recursive","constant",
         "recursive_integer","constant_integer")
PAIRS = (("recursive","on"),("recursive","recursive_grid"),("recursive","constant"),
         ("constant","constant_grid"),("constant","recursive"),("recursive_integer","recursive"),
         ("recursive_integer","recursive_grid"),("recursive_integer","constant_integer"),
         ("recursive_integer","on"),("constant_integer","recursive_integer"))


def translated(x,ids,cut):
    return np.concatenate([np.asarray(x)[cut[j]+np.asarray(idx)] for j,idx in enumerate(ids)])


def measure(p,cap,w,people):
    require(cap.min()>=-2.e-9 and all(np.max(abs(cap.sum(k)-p.old.sum(k)))<2.e-7 for k in (1,2)),"legal")
    y,e,fee,qty=p.book.rewards(cap[None])
    y=y[0]
    stops=[np.zeros(n,dtype=bool) for n in p.l.tree.width[:3]]
    def joint(v):
        a=price(p.l,y,stops,v)
        b=float(inverse(v@utility(y,BASE).mean(1),BASE))
        return np.array([a,b])
    a,b=joint(w).tolist()
    s=dict(recursive=a,constant=b,mean=float(w@y.mean(1)),fee=float(w@fee.mean(1)),
           costs=(w@e[0].mean(1)).tolist(),instruments=(w@qty[0].sum(1)).tolist())
    return s,np.stack([joint(u) for u in people])


def test(net,train,data,groups,lock,grid,key):
    panel=panel_for(train,data)
    law=Law(panel.tree)
    book=Book(net,panel,law)
    ids,missing=lookup(lock["codes"],codebook(panel))
    require(not any(missing),"public histories covered")
    cut=np.r_[0,np.cumsum(lock["dates"][:3])]
    w,paid=weights(groups)
    persons={k:np.zeros((len(paid),2)) for k in PLANS}
    gap=0.
    records=[]
    for i,row in enumerate(lock["reports"]):
        p=Portfolio(book,i)
        caps={"on":book.on[i],"off":p.old}
        for label in ("recursive","constant"):
            r=row["controls"][label]
            x=translated(r["x"],ids,cut)
            z=translated(r["settled"],ids,cut)
            j,amt=p.settle(x)
            require(np.array_equal(j,z),"same local payment")
            caps[label]=p.real(x)
            caps[label+"_integer"]=amt
            q=translated(np.concatenate(grid["plans"][i][label]["choices"])/4.,ids,cut)
            k,c=p.settle(q,4)
            require(np.array_equal(k,4*q),"valid quarter")
            caps[label+"_grid"]=c
        record={}
        for label in PLANS:
            s,h=measure(p,caps[label],w,paid)
            persons[label]+=h/len(DESIGN)
            record[label]=s
            if key=="train":
                for f,t in s.items():
                    gap=max(gap,float(np.max(np.abs(np.asarray(t)-row["scores"][label][f]))))
            require(abs(s["fee"]-record["on"]["fee"])<2.e-12 and
                    max(abs(np.array(s["instruments"])-record["on"]["instruments"]))<2.e-12,"margins")
        records.append(record)
    require(gap<2.e-12,"train replay")
    diff={a+"-"+b:persons[a]-persons[b] for a,b in PAIRS}
    return dict(n=law.n,groups=len(paid),gap=gap,missing=[len(k) for k in missing],models=records,
                people={k:individual({z:q[:,j] for z,q in diff.items()})
                        for j,k in enumerate(("recursive","constant"))})


@torch.no_grad()
def run(root):
    start=time.monotonic()
    files=("fluid-training.json","fluid-bounds.json","fluid.py","fluid_eval.py","tree-policy-plans.json",
           "tree_exit.py","tree_exit_eval.py","tree_policy_eval.py","tree-cpu.json")
    hashes={k:digest(k) for k in files}
    lock=read(files[0])
    for k in files[:2]:
        check_sources(read(k))
    grid=read("tree-policy-plans.json")
    net,train,_=initialize(False)
    require(lock["codes"]==codebook(train)==grid["codes"] and lock["denominator"]==DEN,"same domain")
    inputs=samples(root)
    result={}
    for key in NAMES:
        item=test(net,inputs["train"][0],*inputs[key],lock,grid,key)
        result[key]=item
        print(key,item["n"],item["gap"],round(time.monotonic()-start,2),flush=True)
    require(all(digest(k)==v for k,v in hashes.items()),"frozen inputs")
    with Path("fluid-evaluation.json").open("x") as f:
        print(json.dumps(dict(sources=hashes,panels=result,seconds=time.monotonic()-start),
                         sort_keys=True,allow_nan=False,separators=(",",":")),file=f)


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
