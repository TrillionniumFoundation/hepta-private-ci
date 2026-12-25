"""Train set scores on forced account-disjoint inner predictions, never on estimated test utility."""
from collections import Counter
from dataclasses import astuple,dataclass
from math import comb
import json
from pathlib import Path
import sys
import numpy as np
from moments import solve,quantize
from prefix import Q,root,task_root
from .policy import fit,local,moments,SALT,flags
from .host import SOURCES,Session,changed,utterances,load,check,HERE


@dataclass(frozen=True)
class Handoff:
    text: str
    seen: tuple


def inputs(z):
    return [local(v,z.text) for v in z.seen]


def read_all(host,text):
    return Handoff(text,tuple(host.take(i) for i in range(len(host.mentions))))


def rank(z,w):
    scores = [sum(a*b for a,b in zip(row,w,strict=True)) for row in inputs(z)]
    ix = sorted(range(len(scores)),key=lambda j:-scores[j])
    return ix,[scores[i] for i in ix]


def fractional(scores,labels,k):
    check(1<=k<=len(scores)==len(labels),"width")
    if sum(labels)!=k:
        return 0.
    v = scores[k-1]
    if any((s>v and not y) or (s<v and y) for s,y in zip(scores,labels)):
        return 0.
    return 1/comb(scores.count(v),k-sum(s>v for s in scores))


def rows(z,w):
    ix,ordered = rank(z,w)
    obs = [z.seen[i] for i in ix]
    p = [t/Q for t in ordered]
    n = len(obs)
    count = sum(int(t.mentioned) for t in obs)
    x = []
    def view(v):
        return (int(v.mentioned),int(v.pending),int(v.delivered),
                min(3,v.title),int(v.full),min(3,v.options))
    m = np.array([view(v) for v in obs])
    for k in range(1,n+1):
        nxt = p[k] if k<n else 0
        gap = p[k-1]-nxt
        feat = [1,k,n,count,k/n,n-k,int(k==n),int(k==count),int(k==1),
                *(int(k==i) for i in range(2,7)),*flags(z.text),
                p[0],p[k-1],nxt,gap,abs(p[k-1]-.5),max(0,gap)**2,
                sum(p[:k]),sum(p[k:]),sum(t>=.5 for t in p),int(k==sum(t>=.5 for t in p)),
                *m[k-1],*(m[k] if k<n else np.zeros(6)),*m[:k].sum(axis=0),*m[k:].sum(axis=0)]
        feat += [int(k==1)*b for b in flags(z.text)]
        x.append(feat)
    return ix,ordered,np.array(x,dtype=np.float64)


def trials(tools,db,episodes,owners):
    for s in SOURCES[:2]:
        for ep in episodes[s]:
            key = task_root("retail",ep['task_id'])
            if key not in owners or ep['reward_info']['reward']!=1:
                continue
            uid = owners[key]
            label = changed([c for r in ep['messages'] if r['role']=='assistant'
                              for c in r.get('tool_calls') or []])&set(db.users[uid].orders)
            if not label:
                continue
            text = utterances(ep['messages'])
            host = Session(tools,db,uid,text,SALT)
            obs = read_all(host,text)
            host.finish(set())
            yield uid,obs,host.training_labels(label)


def learn(items):
    owners = sorted(set(uid for uid,_,_ in items))
    per = {}
    for uid in owners:
        examples = [(x,int(b)) for who,o,y in items if who==uid for x,b in zip(inputs(o),y,strict=True)]
        per[uid] = moments(examples)
    a,b = (sum(p[i] for p in per.values()) for i in range(2))
    full = quantize(solve(a,b[:,None]))[0]
    inner = {}
    for uid,(u,v) in per.items():
        inner[uid] = quantize(solve(a-u,(b-v)[:,None]))[0]
        check(all(np.array_equal(q,sum(p[i] for k,p in per.items() if k!=uid))
                  for i,q in enumerate((a-u,b-v))),"fold")
    design,response = [],[]
    counts = Counter()
    for uid,z,bits in items:
        order,sorted_scores,x = rows(z,inner[uid])
        counts[sum(bits)] += 1
        design.extend(x)
        for k in range(1,len(x)+1):
            v = fractional(sorted_scores,[bits[i] for i in order],k)
            response.append((v,int(k==sum(bits))))
    x,y = np.array(design),np.array(response)
    coeff = quantize(solve(x.T@x,x.T@y))
    check(all(np.isfinite(x.ravel())) and x.shape[0]==1040 and len(items)==300,"examples")
    prior = min(counts,key=lambda i:(-counts[i],i))
    info = dict(folds=len(owners),feature_width=x.shape[1],trials=len(items),rows=len(x),
                counts={str(k):v for k,v in sorted(counts.items())},
                fractional_sum=float(y[:,0].sum()),prior=prior,model=root([full,coeff]))
    return (full,coeff,prior),info


def prepare(repo):
    tools,db,episodes,owners,test = load(repo)
    original,profile = fit(tools,db,episodes,owners)
    check(profile==json.loads((HERE/'profile.json').read_bytes()),"profile")
    model,info = learn(list(trials(tools,db,episodes,owners)))
    check(model[0]==original['both'][0],"full membership")
    return (tools,db,episodes,test,model),info


def choices(z,model):
    full,coeff,prior = model
    ix,p,x = rows(z,full)
    scores = x@np.array(coeff,dtype=np.float64).T
    main,number = [int(j)+1 for j in scores.argmax(axis=0)]
    return dict(exact=set(ix[:main]),cardinality=set(ix[:number]),prior=set(ix[:prior]),
                first={ix[0]},exhaust={i for i,t in zip(ix,p,strict=True) if t>=Q//2})


if __name__=="__main__":
    print(json.dumps(prepare(Path(sys.argv[1]))[1],indent=2,sort_keys=True))
