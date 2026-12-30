"""Peer-only, single-coordinate HCSN updates. Gold labels are not an editor input."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json,sys
import numpy as np
from . import massive_eval as e, massive_cell as m
from .scale_replay import require

HERE=m.HERE
CAP=128


def choose(z):
    top=np.argsort(-z,axis=-1,kind="stable")[:,:2]
    a,b=np.take_along_axis(z,top,axis=1).T
    return np.where((a>=5)&(a-b>=2),top[:,0],-1)


def recommend(pred):
    require(pred.ndim==2 and pred.shape[1]==4,"pairing")
    dest=np.full(pred.shape,-1,dtype=np.int64)
    for j in range(4):
        x=np.delete(pred,j,axis=1)
        dest[:,j]=np.where((x==x[:,0,None]).all(axis=1),x[:,0],-1)
    return dest


def corpus(paths,read):
    rules=m.Matcher(m.content()[0])
    raw=[]
    labels=[]
    for k in m.LANG:
        ids,text,y,h=read(paths,k)
        if raw:
            require(ids==ref,"incomplete bilingual pairing")
        else:
            ref=ids
        raw.append([rules.active(k,x) for x in text])
        labels.append(y)
    return ref,[tuple(v) for r in zip(*raw,strict=True) for v in r],labels


def gold(truth):
    y=None
    for labels,names,perm in truth:
        t=np.array([m.ORDER.index(names[labels[i]]) for i in perm],dtype=np.int64)
        if y is not None:
            require(np.array_equal(t,y),"unpaired label")
        y=t
    return np.repeat(y,4)


def signals(inputs,table):
    require(len(inputs)%4==0,"request count")
    z=np.array([table[list(row)].sum(axis=0) for row in inputs])
    pred=choose(z)
    peer=recommend(pred.reshape(-1,4)).ravel()
    return z,pred,peer


def increment(v,label):
    require(type(label)==int and 0<=label<len(v),"intent")
    highest=int(np.max(np.delete(v,label)))
    return max(0,5-int(v[label]),highest+2-int(v[label]))


def proposals(inputs,w,z,pred,peer):
    counts=Counter()
    groups={}
    support=Counter()
    for r,ids in enumerate(inputs):
        for j in ids:
            groups.setdefault(j,[]).append(r)
        if (r//4)%5>=3 or peer[r]<0 or pred[r]==peer[r]:
            continue
        k=int(peer[r])
        support["disagree"]+=1
        support["empty"]+=int(not ids)
        add=increment(z[r],k)
        require(add>0,"wrong conflict")
        for j in ids:
            if w[j,k]+add<=12:
                counts[(int(j),k,add)]+=1
    ranked=sorted(counts,key=lambda item:(-counts[item],item[2],item[0],item[1]))
    return [(i,j,d,counts[(i,j,d)]) for i,j,d in ranked[:CAP]],groups,dict(
                candidates=len(counts),investigated=min(CAP,len(counts)),**support)


def inspect(before,after,hints,rows):
    agreement=(before==hints)&(hints>=0)
    updated=(after==hints)&(hints>=0)
    protected=(hints<0)&(before>=0)&(before!=after)
    masks=(rows//4%5<3,rows//4%5>=3)
    return [dict(gain=int((q&updated&~agreement).sum()),loss=int((q&agreement&~updated).sum()),
                 free_loss=int((q&protected).sum()),changes=int((q&(before!=after)).sum())) for q in masks]


def build(inputs,parents,strict):
    w=parents.copy()
    z,pred,peer=signals(inputs,w)
    edits,groups,summary=proposals(inputs,w,z,pred,peer)
    log=[]
    used=set()
    failures=Counter()
    for n,(i,j,d,support) in enumerate(edits):
        if (i,j) in used:
            failures["used"]+=1
            continue
        rows=np.array(groups[i])
        post=z[rows].copy()
        post[:,j]+=d
        votes=choose(post)
        stats=inspect(pred[rows],votes,peer[rows],rows)
        if not stats[0]["gain"] or stats[0]["loss"] or stats[0]["free_loss"]:
            failures["proposal"]+=1
            continue
        if strict and (not stats[1]["gain"] or stats[1]["loss"] or stats[1]["free_loss"]):
            failures["audit"]+=1
            continue
        before=int(w[i,j])
        w[i,j]+=d
        require(w[i,j]<=12,"weight bound")
        pred[rows]=votes
        z[rows]=post
        used.add((i,j))
        log.append(dict(rank=n,event=i,intent=j,before=before,after=int(w[i,j]),support=support,
                       affected=len(rows),proposal=stats[0],audit=stats[1],digest=m.c.fingerprint(w)))
    require(len(edits)==len(log)+sum(failures.values()),"counts")
    direct,check,_=signals(inputs,w)
    require(np.array_equal(direct,z) and np.array_equal(pred,check),"localized update")
    return dict(**summary,failures=dict(failures),accepted=len(log),log=log,
                predictions=m.c.fingerprint(pred),weights=m.c.fingerprint(w))


def advance(w,entry):
    i,j=entry["event"],entry["intent"]
    require(w[i,j]==entry["before"]<entry["after"]<=12,"prior mismatch")
    out=w.copy()
    out[i,j]=entry["after"]
    require(m.c.fingerprint(out)==entry["digest"],"delta mismatch")
    return out


def materialize(weights,initial,log):
    blank,t,_,_=m.tables("0.1B")
    require(np.array_equal(t,initial),"wrong previous weights")
    frozen=json.loads((HERE/"massive_readback.json").read_bytes())["0.1B"]
    model=m.Bank(weights,"0.1B",blank)
    model.writable[:]=t
    parent=model.digest()
    require(parent==frozen["edited"],"wrong physical ancestor")
    changes=[]
    for entry in log:
        i,j=entry["event"],entry["intent"]
        require(int(model.writable[i,j])==entry["before"],"stale edit")
        q=advance(t,entry)
        model.writable[i,j]=entry["after"]
        try:
            observed,error=model.sweep()
            child=model.digest()
            require(np.array_equal(observed,q) and child!=parent and model.actions()==model.ref,
                    "dense forward")
            model.writable[i,j]=entry["before"]
            back,e1=model.decode([i])
            restored=model.digest()
            require(restored==parent and np.array_equal(back,t[[i]]),"undo")
            model.writable[i,j]=entry["after"]
            again,e2=model.decode([i])
            replay=model.digest()
            require(replay==child and np.array_equal(again,q[[i]]),"replay")
        except BaseException:
            model.writable[:]=t
            raise
        changes.append(dict(parent=parent,child=child,restored=restored,replay=replay,
                       h=m.c.fingerprint(observed),maximum=max(error,e1,e2)))
        parent=child
        t=q
    model.writable[:]=initial
    require(model.digest()==frozen["edited"],"restore original")
    return changes


def plan(source,weights,files,vm):
    lock=e.lock(vm)
    old=json.loads((HERE/"massive_results.json").read_bytes())
    require(lock==old["frozen"],"initial protocol")
    w=e.physical(files)
    ids,records,y=corpus(source,e.inputs)
    # Nothing from y enters proposal, audit, or physical application.
    del y
    _,p,h=signals(records,w)
    for j,lang in enumerate(m.LANG):
        require(m.c.fingerprint(p[j::4])==old["sealed"][lang]["outputs"]["main"],"first predictions")
    strict=build(records,w,True)
    loose=build(records,w,False)
    print("accepted",strict["accepted"],loose["accepted"],file=sys.stderr,flush=True)
    changes=materialize(weights,w,strict["log"])
    return dict(source_lock=lock,groups=len(ids),proposals=loose,audited=strict,commits=changes,
                parent=m.c.fingerprint(w),peer=m.c.fingerprint(h),authority=False,labels_used=False)


if __name__=="__main__":
    print(json.dumps(plan(*(Path(x) for x in sys.argv[1:])),indent=1,sort_keys=True))
