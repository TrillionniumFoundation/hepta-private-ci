"""Causal readout, active-source removal and a BP control using identical examples."""
import json
from pathlib import Path
import sys

import numpy as np

from ballot_learn import benefit,measure
from open_admit import agree,bp,decisions
from open_decoder import body,require
from open_stream import PrefixHead,direct,select,targets
from open_tasks import LETTERS,features
from three_audit import accepted,read
from three_panel import N,TEACHERS,digest,streams

MODES = ("ridge","bp")
LABELS = [str(i) for i in range(8)]+["full"]


def inputs():
    train,held = streams()
    items = train+held
    vocab,x = features([("train" if i<N else "held",t,g) for i,(k,t,g) in enumerate(items)])
    expected,y = features([("train",t,"") for k,t,g in train])
    require(vocab==expected and np.array_equal(x[:N],y),"training dictionary")
    return items,vocab,x


def union(logs,subset):
    require(type(subset) is int and 0<=subset<8 and set(logs)==set(TEACHERS) and
            all(len(v)==N for v in logs.values()),"cohort")
    for i in range(N):
        values = set()
        for j,key in enumerate(TEACHERS):
            if subset&(1<<j):
                p = logs[key][i]
                if p is not None:
                    require(type(p) is str and p and p=="".join(sorted(set(p))) and
                            set(p)<=set(LETTERS[:4]),"admitted set")
                    values.add(p)
        require(len(values)<=1,"conflicting support")
        yield next(iter(values),None)


def data(x,examples):
    ids = [i for i,p in enumerate(examples) if p is not None]
    return ids,x[ids],np.array([targets(examples[i]) for i in ids],np.float64).reshape(-1,4)


def reset(x,records,head,logs,subset):
    # Check each one-source withdrawal separately, including sources that owned duplicate successes.
    out = {}
    base,z,y = data(x,records)
    for j,k in enumerate(TEACHERS):
        if not subset>>j&1:
            continue
        remaining = list(union(logs,subset^(1<<j)))
        keep,fit,ans = data(x,remaining)
        require(set(keep)<=set(base),"support loss")
        model = PrefixHead(x.shape[1],N)
        for r,t in zip(z,y,strict=True):
            model.add(r,t)
        agree(model.score(x),head.score(x))
        for pos in range(len(base)-1,-1,-1):
            if remaining[base[pos]] is None:
                model.remove(pos)
        require(model.n==len(keep),"withdrawal")
        gap = agree(model.score(x),direct(fit,ans,x))
        out[k] = dict(after=model.n,removed=len(base)-model.n,err=gap,
                      held=digest(decisions(model.score(x[N:]))))
    return out


def learning(x,source):
    require(x.ndim==2 and x.shape[0]==640 and np.isfinite(x).all(),"row count")
    head = PrefixHead(x.shape[1],N)
    queue = []
    trace = []
    pre = []
    worst = 0.
    for i in range(N):
        value = head.score(x[i])
        pre.append(select(value))
        ids,z,y = data(x,queue)
        require(len(ids)==head.n,"prefix")
        worst = max(worst,agree(value[None,:],direct(z,y,x[i:i+1])))
        p = next(source)
        queue.append(p)
        if p is not None:
            head.add(x[i],targets(p))
        trace.append([i,len(ids),pre[-1],head.n])
    require(next(source,"end")=="end","scope")
    ids,z,y = data(x,queue)
    scores = head.score(x[N:])
    worst = max(worst,agree(scores,direct(z,y,x[N:])))
    plans = dict(early=pre,ridge=decisions(scores),bp=decisions(bp(z,y,x[N:])))
    return queue,head,plans,dict(n=len(ids),ids=digest(ids),prefix=digest(trace),error=worst,
                              classes=y.sum(axis=0).astype(int).tolist())


def by_group(p,held):
    s = measure(p,held)
    seq = [measure(p[i:i+64],held[i:i+64]) for i in range(0,512,64)]
    sizes = []
    for j in range(1,5):
        use = [i for i,row in enumerate(held) if len(row[2])==j]
        sizes.append(measure([p[i] for i in use],[held[i] for i in use]))
    require(s==list(map(sum,zip(*seq,strict=True)))==list(map(sum,zip(*sizes,strict=True))) and
            s[-1]==2880,"group totals")
    return dict(overall=s,groups=seq,sizes=sizes,plan=digest(p))


def compare(items,vocab,x,logs):
    require(len(items)==640,"requests")
    train,held = items[:N],items[N:]
    plans,methods = {},{}
    for label in LABELS:
        source = (r[2] for r in train) if label=="full" else union(logs,int(label))
        records,head,v,meta = learning(x,source)
        if label!="full":
            meta["removal"] = reset(x,records,head,logs,int(label))
        meta["training"] = measure(v["early"],train)
        for mode in MODES:
            meta[mode] = by_group(v[mode],held)
        plans[label] = v
        methods[label] = meta
    for group in range(8):
        for name,record in methods[str(group)]["removal"].items():
            other = str(group^(1<<TEACHERS.index(name)))
            require(record["held"]==methods[other]["ridge"]["plan"] and
                    record["after"]==methods[other]["n"],"peer withdrawal")
    gain = {key:{str(g):benefit(plans["7"][key],plans[str(g)][key],held)
                 for g in range(1,7)} for key in MODES}
    clear = min(v[-1] for v in gain["ridge"].values())>0
    return plans,dict(dictionary=[len(vocab),digest(vocab)],requests=digest(items),training=digest(logs),
                      plans=digest(plans),methods=methods,paired=gain,clear=clear)


def main(src):
    receipt = json.loads((Path(src)/"three_ledger.json").read_bytes())
    logs = accepted(read(src),receipt)
    items,vocab,x = inputs()
    plans,out = compare(items,vocab,x,logs)
    out["source"] = digest(receipt)
    for label in LABELS[:8]:
        require(out["methods"][label]["n"]==receipt["train"]["unions"][int(label)],"admission count")
    return items,plans,out


if __name__=="__main__":
    items,plans,summary = main(sys.argv[1])
    dest = Path(sys.argv[2])
    dest.mkdir(mode=0o700)
    (dest/"summary.json").write_bytes(body(summary)+b"\n")
    # Store compact per-request four-bit actions for verification by a separate implementation.
    def encode(p):
        return "".join(format(sum(1<<LETTERS.index(c) for c in s),"x") for s in p)
    compressed = {k:{a:encode(v) for a,v in group.items()} for k,group in plans.items()}
    (dest/"outputs.json").write_bytes(body(compressed)+b"\n")
    print(summary["plans"],summary["clear"])
