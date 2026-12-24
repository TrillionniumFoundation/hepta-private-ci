"""One maximally similar record per training task and ordered multi-call template."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import numpy as np
from scipy.sparse import csr_matrix

from batch_view import DOMAINS,TEACHERS,visible,panel
from batch_fit import COPY,Q
from task_pair_native import Pair
from room_data import check,digest,encode
from site_data import HERE,read

PLAN="915cc230aafdb32e0e0ca51bb1e83e32585883f0"
VIEWS=("S","L","H")
MISSING=-4*Q
CHUNK=96


def tokens(text):
    words=[s for s in re.findall("[a-z]+",(text or "").lower()) if 2<=len(s)<=24]
    return set(words)|{a+" "+b for a,b in zip(words,words[1:])}


def requests(messages):
    prev=None
    current=set()
    history=set()
    for m in messages:
        if not visible(m):
            continue
        role=m["role"]
        if role=="user":
            current=tokens(m.get("content"))
            history.update(current)
        if role=="assistant" and prev in ("user","tool"):
            yield frozenset(current),frozenset(history)
        prev=role


def data(root,d,training):
    rows,meta=panel(root,d,training)
    cursor=iter(rows)
    domain=DOMAINS[d]
    inputs=read(HERE/"batch_inputs.json")
    views={key:[] for key in VIEWS}
    for teacher in TEACHERS:
        nm,=[k for k in inputs if k.startswith(teacher+"-") and "_"+domain+"_" in k]
        raw=(root/nm).read_bytes()
        check(digest(raw)==inputs[nm],"archive")
        episodes=json.loads(raw)["simulations"]
        def task(ep):
            return digest(f"cell-v1/{domain}/{ep['task_id']}".encode())
        order=sorted({task(ep) for ep in episodes})
        cut=len(order)*2//3
        owners=set(order[:cut] if training else order[cut:])
        for ep in episodes:
            if task(ep) not in owners or (training and ep["reward_info"]["reward"]!=1):
                continue
            for last,history in requests(ep["messages"]):
                row=next(cursor)
                check((row.task,row.source,row.trial)==(task(ep),teacher,ep["trial"]),"causal identity")
                short=frozenset("s"+str(i) for i,b in enumerate(row.x) if b)
                recent=short|{"l"+s for s in last}
                all_visible=recent|{"h"+s for s in history}
                for k,x in zip(VIEWS,(short,recent,all_visible),strict=True):
                    views[k].append(x)
    check(next(cursor,None) is None and len(rows)==len(views["H"]),"no omitted steps")
    return rows,views,meta


def tag(d,r):
    if len(r.y)<=1:
        return ()
    if 2<=r.n<=12 and r.y==(d+5,)*r.n:
        return COPY
    return r.y


def compress(sets):
    # Sparse binary matrix, never use a sample identity as a column.
    col={}
    indices=[]
    cuts=[0]
    stream=sha256()
    for row in sets:
        ordered=sorted(row)
        stream.update(encode(ordered))
        indices.extend(col.setdefault(name,len(col)) for name in ordered)
        cuts.append(len(indices))
    matrix=csr_matrix((np.ones(len(indices),dtype=np.int32),np.array(indices),np.array(cuts)),
                      shape=(len(sets),len(col)))
    matrix.sort_indices()
    return matrix,dict(coordinates=len(col),entries=len(indices),input=stream.hexdigest())


def collapse(scores,ids,blocks,targets,api):
    """Return best and runner-up across distinct owners, and best one-owner alternative."""
    rows=len(targets)
    top=np.full(rows,MISSING,dtype=np.int64)
    unique=np.full(rows,-1,dtype=int)
    single=top.copy()
    index=unique.copy()
    def offer(delta,label,highest,choice):
        tie=(delta==highest)
        better=(delta>highest)
        choice[tie]=-1
        choice[better]=label
        highest[better]=delta[better]
    base=np.max(scores[:,blocks[0][1]],axis=1)
    check(np.all(base>=0),"negative support")
    legal=np.array([2<=t.n<=12 for t in targets])
    for j,(pattern,group) in enumerate(blocks[1:],1):
        s=scores[:,group]
        usable=legal if pattern==COPY else np.ones(rows,dtype=bool)
        first=s.argmax(axis=1)
        a=s[np.arange(rows),first]
        offer(np.where(usable & (a>=0),a-base,MISSING),j,single,index)
        if len(group)<2:
            continue
        s[np.arange(rows),first]=-1
        second=s.argmax(axis=1)
        b=s[np.arange(rows),second]
        delta=np.full(rows,MISSING,dtype=np.int64)
        for h in np.flatnonzero(usable & (b>=0)):
            delta[h]=api.call(int(a[h]),int(b[h]),int(base[h]),
                              int(ids[group[first[h]]]),int(ids[group[second[h]]]))
        offer(delta,j,top,unique)
    def pick(best,choice):
        return [(int(v),blocks[i][0]) if i>0 else (MISSING,())
                for v,i in zip(best,choice,strict=True)]
    return pick(top,unique),pick(single,index)

def candidates(d,source,targets,train_x,test_x,api,calibrate):
    tasks=sorted(set(r.task for r in source))
    idx={k:j for j,k in enumerate(tasks)}
    owners=defaultdict(list)
    for j,row in enumerate(source):
        owners[tag(d,row),idx[row.task]].append(j)
    order=[]
    starts=[]
    ids=[]
    groups=defaultdict(list)
    for (pattern,task),origins in sorted(owners.items()):
        groups[pattern].append(len(ids))
        ids.append(task)
        starts.append(len(order))
        order.extend(origins)
    ids=np.asarray(ids)
    blocks=list(groups.items())
    check(blocks[0][0]==() and len(tasks)<128,"baseline")
    matrix,meta=compress(train_x if calibrate else train_x+test_x)
    width=len(source)
    qmatrix=matrix if calibrate else matrix[width:]
    archive=matrix[order]
    lengths=np.diff(archive.indptr).astype(np.int64)
    queries=np.diff(qmatrix.indptr).astype(np.int64)
    multi=[]
    one=[]
    reuse=[]
    for h in range(0,len(targets),CHUNK):
        end=min(h+CHUNK,len(targets))
        subset=targets[h:end]
        overlap=(qmatrix[h:end]@archive.T).toarray().astype(np.int64)
        union=lengths[None,:]+queries[h:end,None]-overlap
        sim=(Q*overlap+union//2)//union
        equals=np.maximum.reduceat(sim,starts,axis=1)
        if calibrate:
            reuse.extend(collapse(equals,ids,blocks,subset,api)[0])
            owner_id=np.array([idx[r.task] for r in subset])
            equals[owner_id[:,None]==ids[None,:]]=-1
        else:
            check(all(r.task not in idx for r in subset),"disjoint tasks")
        strict,small=collapse(equals,ids,blocks,subset,api)
        multi.extend(strict)
        one.extend(small)
    return multi,one,reuse,dict(**meta,comparisons=len(targets)*len(source),groups=len(ids))


def threshold(rows,proposals):
    check(len(rows)==len(proposals),"every step")
    return max([0]+[delta for row,(delta,_) in zip(rows,proposals,strict=True) if len(row.y)<2])


def fit(root,libs):
    result={}
    api=Pair(libs)
    train={}
    for d,name in enumerate(DOMAINS):
        rows,views,meta=data(root,d,True)
        train[d]=rows,views
        info={}
        for key,x in views.items():
            strict,one,reuse,size=candidates(d,rows,rows,x,x,api,True)
            gate=threshold(rows,strict)
            raw=threshold(rows,reuse)
            check(all(len(r.y)>1 for r,(v,_) in zip(rows,strict,strict=True) if v>gate),
                  "calibration support")
            info[key]=dict(counts=size,cut=gate,reuse=raw,proposed=sum(v>gate for v,_ in strict),
                           order=digest(encode([strict,one,reuse])))
            print(name,key,size["entries"],gate,raw,file=sys.stderr,flush=True)
        result[name]=dict(views=info,training=meta)
    return train,dict(plan=PLAN,fit=digest((HERE/"intent_fit.py").read_bytes()),
                      calls=api.report(),domains=result)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(fit(*map(Path,sys.argv[1:]))[1]))
