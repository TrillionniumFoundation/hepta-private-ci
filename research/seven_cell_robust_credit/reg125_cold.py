"""Replay the training prefix, then compare a frozen candidate to the last actually chosen version."""
from pathlib import Path
import json,os,sys
from lineage_source import check,digest,wire
from reg124_freeze import rows,ids,data,GEN
from reg125_update import native,ADAPT
from reg125_bound import bound
from reg125_train import TARGET,METHODS,action_table,stored,evolve

INDEX={key:i for i,key in enumerate(TARGET)}
PATHS=METHODS+("frozen","direct")


def restore(fn,v,limit=8):
    static=stored(v)
    previous=None
    models=[]
    baseline="".join(static["logistic"][i] for i in TARGET)
    actions=[{k:baseline for k in METHODS}]
    for g in range(1,limit+1):
        here=data(f"reg125_g{g}")
        a=data(f"reg125_a{g}")
        check(a["input"]==digest(v) and a["g"]==g and a["positions"]==digest(ids(g,"f")+ids(g,"l")))
        restored=evolve(fn,v,g,a,here["bank"],previous)
        check(wire(here)==wire(restored))
        candidate=action_table(fn,here["models"],here["bank"],v)
        check(candidate["old_lr"]==baseline)
        check(candidate["old_vote"]=="".join(static["vote"][i] for i in TARGET))
        check(candidate["old_rank"]=="".join(static["rank"][i] for i in TARGET))
        models.append(here)
        actions.append(candidate)
        previous=here
    return actions,bound(models),[digest(m) for m in models]


def materialize(v,sequence,g,name):
    check(len(sequence)==len(TARGET))
    order=ids(g,name)
    bits="".join(sequence[INDEX[i]] for i in order)
    guesses="".join(str(v[i][2*int(b)]) for i,b in zip(order,bits,strict=True))
    return bits,guesses


def hit(guess,truth):
    return sum(i==j for i,j in zip(guess,truth,strict=True))


def witness(actions,v,g,k,parent):
    # These decisions can be sealed before any B is received.
    p=materialize(v,actions[parent][k],g,"b")
    q=materialize(v,actions[g][k],g,"b")
    return digest([k,g,parent,p,q]),p[1],q[1]


def select(v,actions,labels):
    last={k:0 for k in METHODS}
    history=[]
    for g,truth in enumerate(labels,1):
        check(len(truth)==320 and set(truth)<={"0","1"})
        decisions={}
        for k in METHODS:
            parent=last[k]
            pin,x,y=witness(actions,v,g,k,parent)
            b0,b1=hit(x,truth),hit(y,truth)
            last[k]=g if b1>b0 else parent
            decisions[k]=[parent,b0,b1,last[k],pin]
        history.append(decisions)
    return history


def selection(fn,v):
    a,h,p=restore(fn,v)
    b=data("reg125_b")
    check(b["input"]==digest(v) and b["positions"]==digest([ids(g,"b") for g in GEN]))
    check(len(b["labels"])==8 and b["frozen"]==digest(p))
    seq=select(v,a,b["labels"])
    return dict(path=seq,training=p,proof=h,reference=digest(b),source=digest(v))


def verify(v,actions,sel,b):
    check(len(sel["path"])==len(b["labels"])==8)
    version={k:0 for k in METHODS}
    out=[]
    for g in GEN:
        truth=b["labels"][g-1]
        row=sel["path"][g-1]
        check(set(row)==set(METHODS))
        current={}
        for k in METHODS:
            old,held,new,chosen,claim=row[k]
            check(old==version[k] and 0<=old<g)
            a,x,y=witness(actions,v,g,k,old)
            check(a==claim and hit(x,truth)==held and hit(y,truth)==new)
            check(chosen==(g if new>held else old))
            version[k]=chosen
            current[k]=chosen
        current.update(frozen=0,direct=g)
        out.append(current)
    return out


def consume(fn,v):
    s=data("reg125_selection")
    b=data("reg125_b")
    a,h,p=restore(fn,v)
    check(s["training"]==p and s["proof"]==h and s["reference"]==digest(b) and s["source"]==digest(v))
    check(b["input"]==digest(v) and b["positions"]==digest([ids(g,"b") for g in GEN]) and b["frozen"]==digest(p))
    versions=verify(v,a,s,b)
    actual=[]
    for g,control in enumerate(versions,1):
        frame={}
        for k,version in control.items():
            key={"direct":"carry","frozen":"old_lr"}.get(k,k)
            route=a[version][key]
            frame[k]=digest([version,materialize(v,route,g,"c")])
        actual.append(frame)
    return dict(consumed=actual,versions=versions,selection=digest(s),source=digest(v))


if __name__=="__main__":
    method={"select":selection,"cold":consume}[sys.argv[1]]
    check(not Path("reg125_c.json").exists())
    owned,fn=native(Path(sys.argv[2])) if len(sys.argv)>2 else ([],None)
    try:
        sys.stdout.buffer.write(wire(method(fn,rows())))
    finally:
        for fd in owned:
            os.close(fd)
