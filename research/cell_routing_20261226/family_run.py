"""Fit in isolation, then compare on common unqueried starts. See CONTEXT_FAMILY_PLAN."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

from active_run import predict,STEPS,DOMAINS
from context_active import infer
from context_checks import Full,need
from context_family import cap,infer_family,tasks
from context_tree import continuation

TRIALS=range(4000,4064)
ARMS=("adaptive","family")
KINDS=DOMAINS+("dihedral","product")


def fit(v,law,arm):
    calls=[]
    def ask(p,q):
        calls.append((p,q))
        return law[p,q]
    if arm=="adaptive":
        models,trace,_=infer(v,ask)
        model=models[2]
        kind="elementary" if model else "rejected"
    else:
        model,trace,kind=infer_family(v,ask)
        if model is None:
            kind="rejected"
    frame=model.model() if model else None
    need(list(trace)==calls and len(trace)<=cap(v),"query order, uniqueness and budget")
    return trace,model,kind,frame


def evaluate(v,law,machine,digest,times):
    fitted=[]
    shared=set(product(range(v),repeat=2))
    for arm in ARMS:
        start=clock()
        candidate=fit(v,law,arm)
        times[arm][0]+=clock()-start
        shared.difference_update(candidate[0])
        fitted.append(candidate)
    held=sorted(shared)
    need(bool(held),"nonempty common holdout")
    truth=[continuation(law,x,STEPS) for x in held]
    result=[len(held)]
    for arm,target in zip(ARMS,fitted,strict=True):
        trace,model,kind,frame=target
        digest.update(bytes([len(trace)]))
        digest.update(bytes(t for (p,q),y in trace.items() for t in (p,q,y)))
        digest.update(kind.encode())
        if model is None:
            result.append([len(trace),0])
            continue
        digest.update(frame.input())
        perfect=all(model(*key)==z for key,z in law.items())
        if perfect:
            foil=dict(law)
            foil[held[0]]=(foil[held[0]]+1)%v
            altered=fit(v,foil,arm)
            need(target==altered and list(trace)==list(altered[0]),"foil changed fit")
            need(model(*held[0])!=foil[held[0]],"foil mismatch hidden")
        start=clock()
        outputs=[predict(frame if machine else model,p,machine) for p in held]
        times[arm][1]+=clock()-start
        first=whole=0
        for p,y,estimate in zip(held,truth,outputs,strict=True):
            digest.update(bytes(p+estimate))
            first+=estimate[0]==y[0]
            whole+=estimate==y
        result.append([len(trace),1 if kind=="elementary" else 2,int(perfect),first,whole])
    return result


def summarize(rows):
    summary={}
    for name,group in rows.items():
        record={"held":sum(x[0] for x in group)}
        for j,arm in enumerate(ARMS,1):
            q=[x[j][0] for x in group]
            valid=[x[j] for x in group if x[j][1]]
            counts=[sum(x[i] for x in valid) for i in (2,3,4)]
            record[arm]=dict(queries=sum(q),max_queries=max(q),accepted=len(valid),
                             exact=counts[0],foil_blind=counts[0],first=counts[1],whole=counts[2])
        summary[name]=record
    return summary


def run(v,machine=None):
    digest=sha256()
    rows={k:[] for k in KINDS}
    times={a:[0,0] for a in ARMS}
    for i in TRIALS:
        for name,law in tasks(v,i).items():
            rows[name].append(evaluate(v,law,machine,digest,times))
        if machine and (i+1)%16==0:
            print(v,i,digest.hexdigest()[:12],flush=True)
    return dict(v=v,steps=STEPS,seeds=[TRIALS.start,TRIALS.stop],records=rows,
                arms=list(ARMS),totals=summarize(rows),fit_decode_ns=times,
                trace_models_and_predictions=digest.hexdigest())


def replay(v):
    data=json.loads(Path(__file__).with_name(f"family_v{v}.json").read_bytes())
    need(data.pop("native")==Full.image and data.pop("elapsed_ns")>0,"native identity")
    direct=run(v)
    times=data.pop("fit_decode_ns")
    need(set(times)==set(ARMS) and all(len(row)==2 and min(row)>0 for row in times.values()),"time")
    direct.pop("fit_decode_ns")
    need(data==direct,"coordinate replay")
    print(v,data["trace_models_and_predictions"])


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
            with (directory/f"family_v{v}.json").open("xb") as f:
                f.write(raw)
            print(v,len(raw),sha256(raw).hexdigest(),flush=True)
    elif len(sys.argv)==1:
        for v in (4,8,16):
            replay(v)
    else:
        raise SystemExit("usage: family_run.py [kernel.so new_output_directory]")
