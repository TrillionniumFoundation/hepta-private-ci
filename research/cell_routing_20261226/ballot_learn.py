"""Use only whole-episode training receipts, deduplicate by task and check causal replay."""
from pathlib import Path
from math import factorial
import json
import sys

import numpy as np

from ballot_audit import TEACHERS,load,report
from ballot_inputs import digest
from ballot_panel import bonus,lock
from open_admit import agree,bp,decisions,withdrawn
from open_decoder import BASE,body,require
from open_stream import PrefixHead,direct,select,targets
from open_tasks import LETTERS,examples,features

RULES = ("empty","s","q","first","gold")
METHODS = ("ridge","bp")


def catalog():
    require(body(lock())+b"\n"==(BASE/"ballot_held.json").read_bytes(),"stable panel")
    items = list(examples())+bonus()
    terms,x = features(items)
    prior,old = features(list(examples()))
    require(terms==prior and np.array_equal(old,x[:142]) and x.shape==(654,246),"frozen features")
    return items,x


def receipts(sources,ledger):
    plans,replay = report(sources)
    docs = json.loads(body(ledger))
    for key in TEACHERS:
        for row in docs["models"][key]["arms"].values():
            seen = row.pop("sdk")
            require(seen=={k:row["groups"][k]["count"][:3] for k in ("train","test")},"SDK check")
    require(docs==replay,"receipt content")
    items = list(examples())
    logs = {}
    for key in TEACHERS:
        # Execution was verified in ballot_audit.py. Only the accepted sequence leaves this function.
        logs[key] = [p if p==items[i][2] else None for i,p in enumerate(plans[key]["paired"][:64])]
    return logs


def window(logs,rule,script):
    require(rule in RULES and set(logs)==set(TEACHERS) and
            all(len(x)==64 for x in logs.values()),"window")
    require((script is not None)==(rule=="gold"),"script control")
    if script is not None:
        require(len(script)==64,"script length")
    for i in range(64):
        if rule=="gold":
            yield script[i]
            continue
        take = TEACHERS if rule=="first" else (rule,) if rule in TEACHERS else ()
        actions = {logs[k][i] for k in take if logs[k][i] is not None}
        require(len(actions)<=1,"inconsistent acceptance")
        value = next(iter(actions),None)
        if value is not None:
            require(type(value) is str and value and value=="".join(sorted(set(value))) and
                    set(value)<=set(LETTERS[:4]),"actual tools")
        yield value


def learn(x,teacher):
    # The teacher iterator is advanced only after the pre-update prediction is on record.
    require(x.ndim==2 and len(x)>=64 and np.isfinite(x).all(),"features")
    active = PrefixHead(x.shape[1],64)
    ids = []
    actions = []
    first = []
    tape = []
    err = 0.
    def dataset():
        return x[ids],np.asarray(actions,dtype=np.float64).reshape(-1,4)
    for i in range(64):
        guess = active.score(x[i])
        pred = select(guess)
        first.append(pred)
        before = active.n
        check = direct(*dataset(),x[i:i+1])
        err = max(err,agree(guess[None,:],check))
        record = next(teacher)
        if record is not None:
            y = targets(record)
            active.add(x[i],y)
            ids.append(i)
            actions.append(y)
        tape.append([i,before,pred,active.n])
    require(next(teacher,"exhausted")=="exhausted" and active.n==len(ids),"stop")
    train,y = dataset()
    after = active.score(x[64:])
    err = max(err,agree(after,direct(train,y,x[64:])))
    plans = dict(ridge=decisions(after),bp=decisions(bp(train,y,x[64:])))
    return plans,first,dict(accepted=ids,n=len(ids),actions=y.sum(axis=0).astype(int).tolist(),
                            tape=digest(tape),online=digest(first),max_error=err)


def measure(plans,rows):
    require(len(plans)==len(rows),"plan count")
    total = [0]*7
    for p,(k,t,g) in zip(plans,rows,strict=True):
        w = 24//factorial(len(g))
        score = [1,int(p==g),len(p),int(not p),int(p==g)*w,len(p)*w,w]
        total = [a+b for a,b in zip(total,score,strict=True)]
    return total


def benefit(left,right,rows):
    gain = lose = both = neither = net = 0
    for a,b,(_,_,g) in zip(left,right,rows,strict=True):
        ok,ref = a==g,b==g
        gain += ok and not ref
        lose += ref and not ok
        both += ok and ref
        neither += not ok and not ref
        net += (int(ok)-int(ref))*(24//factorial(len(g)))
    return [gain,lose,both,neither,net]


def erase(logs,items,x):
    # Keep a second independent replay in the original teacher-withdrawal implementation.
    # A missing row is encoded as an empty rejected placeholder for this check only.
    stream = {k:[(p or "","finish",p is not None,None) for p in row] for k,row in logs.items()}
    return {k:withdrawn("first",items[:64],stream,x,k) for k in TEACHERS}


def study(items,x,logs):
    require(len(items)==len(x)==654 and all((k=="train")==(i<64) for i,(k,_,_) in enumerate(items)),
            "split")
    plans = {}
    metrics = {}
    for rule in RULES:
        labels = [g for k,q,g in items[:64]] if rule=="gold" else None
        post,early,meta = learn(x,window(logs,rule,labels))
        meta["prefix"] = measure(early,items[:64])
        meta["arms"] = {}
        for key,v in post.items():
            sets = [measure(v[j:j+64],items[j+64:j+128]) for j in range(78,590,64)]
            hold = measure(v[78:],items[142:])
            require(hold==list(map(sum,zip(*sets,strict=True))) and hold[-1]==2880,"held weight")
            meta["arms"][key] = dict(probe=measure(v[:78],items[64:142]),held=hold,groups=sets,
                                     actions=digest(v))
        plans[rule] = dict(prefix=early,**post)
        metrics[rule] = meta
    gains = {}
    for key in METHODS:
        gains[key] = {k:benefit(plans["first"][key][78:],plans[k][key][78:],items[142:])
                      for k in TEACHERS}
    clears = all(gains["ridge"][k][-1]>0 for k in TEACHERS)
    return plans,dict(requests=digest(items),training=digest(logs),withdrawals=erase(logs,items,x),
                      sources=metrics,held_contrast=gains,passes=clears)


def start(a,b,doc):
    sources = load(a,b)
    ledger = json.loads(Path(doc).read_bytes())
    logs = receipts(sources,ledger)
    items,x = catalog()
    plans,data = study(items,x,logs)
    data["upstream"] = digest(ledger)
    data["plans"] = digest(plans)
    return items,plans,data


if __name__=="__main__":
    items,plans,data = start(*sys.argv[1:4])
    root = Path(sys.argv[4])
    root.mkdir(mode=0o700)
    (root/"plans.json").write_bytes(body(plans)+b"\n")
    (root/"analysis.json").write_bytes(body(data)+b"\n")
    print(data["plans"],data["passes"])
