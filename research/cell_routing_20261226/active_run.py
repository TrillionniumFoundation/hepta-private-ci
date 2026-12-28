"""Fresh fixed sample: only the query closure is visible while fitting."""
from dataclasses import replace
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

from context_active import infer,panel,recover
from context_checks import Full,need
from context_tree import continuation

STEPS=16
TRIALS=range(1000,1064)
ARMS=("margins","checked","adaptive")
DOMAINS=("group","permuted","rowwise","cyclic")


def predict(model,prefix,machine):
    if machine is None:
        p,q=prefix
        row=[]
        for _ in range(STEPS):
            p,q=q,model(p,q)
            row.append(q)
        return tuple(row)
    frame=replace(model,steps=STEPS,prompt=prefix)
    code,raw=machine(frame)
    need(code==0,"kernel status")
    w,sequence=frame.parse(raw)
    need(w==frame.weights,"frozen weights")
    return sequence


def evaluate(v,law,machine,digest):
    calls=[]
    def ask(x,y):
        calls.append((x,y))
        return law[x,y]
    arms,trace,why=infer(v,ask)
    need(list(trace)==calls,"query order")
    need(recover(v,trace)==arms[2],"trace rebuild")
    if arms[2] is not None:
        for e in trace:
            subset=dict(trace)
            del subset[e]
            need(recover(v,subset) is None,"missing observation reused")
    digest.update(bytes(x for (p,q),y in trace.items() for x in (p,q,y)))
    held=[x for x in product(range(v),repeat=2) if x not in trace]
    truth=[continuation(law,x,STEPS) for x in held]
    scores=[]
    for model in arms:
        if model is None:
            scores.append(None)
            digest.update(b"-")
            continue
        digest.update(model.model().input())
        frozen=model.model() if machine else model
        correct=all(model(*k)==y for k,y in law.items())
        first=tokens=all_steps=0
        for p,y in zip(held,truth,strict=True):
            estimate=predict(frozen,p,machine)
            digest.update(bytes(estimate))
            first+=estimate[0]==y[0]
            tokens+=sum(a==b for a,b in zip(y,estimate,strict=True))
            all_steps+=estimate==y
        scores.append([first,tokens,all_steps,int(correct)])
    return [len(trace),why,*scores]


def summarize(v,observations):
    result={}
    for domain,cases in observations.items():
        n=sum(v*v-q[0] for q in cases)
        sums=[]
        for j in range(len(ARMS)):
            accepted=[r[2+j] for r in cases if r[2+j] is not None]
            values=[sum(x[k] for x in accepted) for k in range(4)]
            sums.append(dict(accepted=len(accepted),first=values[0],tokens=values[1],
                             whole=values[2],perfect_tables=values[3]))
        result[domain]=dict(held=n,queries=len(cases)*v*v-n,arms=dict(zip(ARMS,sums)))
    return result


def run(v,machine=None):
    digest=sha256()
    records={d:[] for d in DOMAINS}
    for i in TRIALS:
        for name,law in panel(v,i).items():
            records[name].append(evaluate(v,law,machine,digest))
        if machine and (i+1)%8==0:
            print(v,i,digest.hexdigest()[:12],flush=True)
    return dict(v=v,steps=STEPS,seeds=[TRIALS.start,TRIALS.stop],records=records,arms=list(ARMS),
                totals=summarize(v,records),trace_models_and_predictions=digest.hexdigest())


if __name__=="__main__":
    if len(sys.argv)==3:
        kernel=Full(sys.argv[1])
        directory=Path(sys.argv[2])
        directory.mkdir()
        for v in (4,8,16):
            t=clock()
            data=run(v,kernel)
            data.update(native=kernel.image,elapsed_ns=clock()-t)
            raw=(json.dumps(data,sort_keys=True,separators=(",",":"))+"\n").encode()
            with (directory/f"active_v{v}.json").open("xb") as f:
                f.write(raw)
            print(v,len(raw),sha256(raw).hexdigest(),flush=True)
    elif len(sys.argv)==1:
        for v in (4,8,16):
            recorded=json.loads(Path(__file__).with_name(f"active_v{v}.json").read_bytes())
            need(recorded.pop("native")==Full.image and recorded.pop("elapsed_ns")>0,"native identity")
            need(recorded==run(v),"direct coordinate replay")
            print(v,recorded["trace_models_and_predictions"])
    else:
        raise SystemExit("usage: active_run.py [kernel.so new_output_directory]")
