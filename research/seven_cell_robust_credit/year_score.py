"""Receive each irreversible batch before revealing that batch's delayed input. No outcome is sent back."""
from fractions import Fraction
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

from sense_prepare import HERE,check,digest,dump,pin,put
from year_clock import read_past,outcome
from year_data import MEMBERS,PLAN,TOTAL,group,series
from year_online import OUTPUTS

STEPS = 5


def replay(stack,kernel,train,ticket,values,out):
    command = [sys.executable,"-B","-E","-s",HERE/"year_online.py",stack,kernel,train,ticket]
    rounds = []
    with subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as task:
        for j in range(STEPS):
            current = task.stdout.read(TOTAL*len(OUTPUTS))
            check(len(current)==TOTAL*len(OUTPUTS),"batch")
            put(out/("order_"+str(j)),current)
            rounds.append(current)
            if j+1<STEPS:
                # The purchase decision is fixed before the lagged observation is released.
                task.stdin.write(values[:,j].astype("<i8").tobytes())
                task.stdin.flush()
        task.stdin.close()
        note = json.loads(task.stdout.read())
        check(task.wait()==0,"inference")
    check(note["order"]==list(OUTPUTS) and len(note["frames"])==STEPS,"order")
    for j,item in enumerate(note["frames"]):
        prefix = values[:,j-1].astype("<i8").tobytes() if j else b""
        check(item["actions"]==pin(rounds[j]) and item["visible"]==pin(prefix) and item["t"]==j,"delivery")
    result = np.frombuffer(b"".join(rounds),dtype=np.uint8).reshape(STEPS,TOTAL,-1)
    check(result.max()<=1,"binary")
    return result,note


def assess(decisions,cost,strata,active):
    rows = np.flatnonzero(active)
    values = cost[:,rows,2]
    base = int(cost[:,rows,0].sum())
    total = int(values.sum())
    layers = sorted(set(strata[rows].tolist()))
    stats = {}
    ref = decisions[:,:,OUTPUTS.index("parent")][:,rows]
    for k,name in enumerate(OUTPUTS):
        q = decisions[:,:,k][:,rows]
        vector = np.sum(q*values,axis=0)
        relative = vector-np.sum(ref*values,axis=0)
        buys = int(q.sum())
        score = int(vector.sum())
        expense = buys*64
        loss = int(np.where(q,cost[:,rows,1],cost[:,rows,0]).sum())
        check(score==base-loss-expense,"accounting")
        stats[name] = dict(gain=score,buys=buys,fee=expense,loss=loss,reads_bytes=8*buys,
                           wins=int((relative>0).sum()),ties=int((relative==0).sum()),
                           losses=int((relative<0).sum()),worst=int(relative.min()),
                           worst_id=int(rows[relative.argmin()])+1,
                           changed=int(np.count_nonzero(q!=ref)),
                           changed_series=int(np.any(q!=ref,axis=0).sum()))
    paid = decisions[:,:,OUTPUTS.index("issued")]
    uniform = Fraction()
    for g in layers:
        chosen = active & (strata==g)
        buys = int(paid[:,chosen].sum())
        pool = cost[:,chosen,2]
        uniform += Fraction(buys*int(pool.sum()),int(pool.size))
    return dict(n=len(rows),points=values.size,available=total,oracle=int(values.clip(min=0).sum()),
                uniform=[uniform.numerator,uniform.denominator],policies=stats)


def sources(kind,repo,past):
    if kind=="test":
        return np.array([x for _,x in series(repo,"Test")],dtype="<i8")
    check(kind in ("synthetic","perturb"),"stage")
    values = np.array([x[-6:] for _,x,_ in past],dtype="<i8")
    if kind=="perturb":
        values[:,4:] = values[:,4:]//2
    return values


def run(kind,repo,stack,kernel,train,out,ticket):
    check(digest(HERE/"year_validate.json")==ticket and digest(HERE/"YEAR_PLAN.md")==PLAN,"frozen B")
    approved = json.loads((HERE/"year_validate.json").read_bytes())
    spec = json.loads((HERE/"year_data.json").read_bytes())
    check(digest(train/"past")==spec["files"]["past"],"archive")
    past = list(read_past(train/"past"))
    values = sources(kind,repo,past)
    check(values.shape==(TOTAL,6),"time range")
    out.mkdir(mode=0o700)
    actions,note = replay(stack,kernel,train,ticket,values,out)
    cost = np.zeros((STEPS,TOTAL,3),dtype=np.int64)
    strata = np.empty(TOTAL,dtype=np.int16)
    targets = [v for vs in spec["samples"] for v in vs]
    jobs = []
    for i,x,s in past:
        j = i-1
        g = group(len(x))
        strata[j] = g
        policy = approved["decisions"][g]
        chain = [x[-1]]+values[j].tolist()
        for step in range(STEPS):
            old,signal,truth = chain[step:step+3]
            cost[step,j] = outcome(old,signal,truth,s)
            row = dict(zip(OUTPUTS,actions[step,j].tolist(),strict=True))
            check(row["parent"]==row[policy["parent"]] and row["issued"]==row[policy["selected"]],"use")
            if i in targets:
                jobs.append([i,step,g,s,old,signal,truth,row["issued"],int(cost[step,j,2])])
    check(len(jobs)==30 and set(t[0] for t in jobs)==set(targets),"host sample")
    put(out/"jobs",dump(jobs))
    put(out/"cost",cost.astype("<i8").tobytes())
    all_rows = assess(actions,cost,strata,strata>=0)
    parts = [assess(actions,cost,strata,strata==g) for g in range(3)]
    policy = all_rows["policies"]
    ref = policy["issued"]["gain"]
    tests = {k:ref>policy[k]["gain"] for k in ("parent","skip","all","instant","recent","raw","slow","wide")}
    tests.update(allocated=ref>Fraction(*all_rows["uniform"]),
                 adopted=any(v["selected"]=="dual" for v in approved["decisions"]),
                 attribution=policy["dual"]["gain"]>policy["misbound"]["gain"])
    sample = dict(n=len(jobs),buys=sum(v[7] for v in jobs),net=sum(v[7]*v[8] for v in jobs),
                  ids=sorted(targets),orders=digest(out/"jobs"))
    return dict(code=digest(Path(__file__)),kind=kind,plan=PLAN,ticket=ticket,
                member=MEMBERS["Test"] if kind=="test" else None,future=pin(values.tobytes()),online=note,
                scores=digest(out/"cost"),aggregate=all_rows,layers=parts,conditions=tests,
                passed=all(tests.values()),sample=sample)


if __name__=="__main__":
    result = run(sys.argv[1],*map(Path,sys.argv[2:7]),sys.argv[7])
    print(json.dumps(result,indent=2,sort_keys=True))
