"""Reconstruct the conditional distributions backwards and audit every projected batch."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
import gzip
from hashlib import sha256
import json
import multiprocessing
import os
from pathlib import Path
import sys
from time import process_time_ns as cpu

from fresh_reverse import solve
from fresh_splice import COHORTS,LAWS,setup,pin,wire
from functools import cache
from one_eighth import ORDER,protocol,proposal,put,SIZES
from pairlog import G,ETA,BATCH,block
from scale_audit import check


def fee_policy(public,arm,law,independent,info):
    interface,_,actors,legal,argmax,gate,_,_,_ = info
    ctx = interface.ctx
    parent = actors["E6"]
    model = actors["Q46" if arm=="interval" else "E6"]
    table = independent if law=="independent" else interface.planning["OwnTableLaw"](parent,ctx)
    oracle = ctx.Oracle(public,table,parent.artifact["confusion"])
    audit = Counter()
    @cache
    def visit(blob,spent):
        state = json.loads(blob)
        fee_now = F(float(state["charges"]))
        check(0<=fee_now<=2 and 0<=spent<=2)
        check(abs(fee_now-spent)<=F(state["tick"],2**52))
        audit["sum_diff"] += int(fee_now!=spent)
        selected = model.predict(public,state)
        mask = legal(public,state)
        check(mask==ctx.legal(public,state))
        old = a = argmax(selected,mask)
        audit["full"] += 1
        if old>=4:
            n,d = float(selected["bank"][7]).as_integer_ratio()
            x,y = n*10**9//d,(d-n)*10**9//d
            c = round(F(float(state["charges"]))*10**6)
            check(0<=c<=2000000)
            def g(w):
                return w-5*max(0,-w-1176250)
            a0,a1,s = g(10**6-c),g(-10**6-c),g(-c)
            values = {0:s*10**9,4:a0*y+a1*(10**9-y),5:a0*x+a1*(10**9-x)}
            a = max(values,key=values.get)
            def exact(x):
                return x-5*max(0,-x-F(941,800))
            pos,neg,wait = exact(1-spent),exact(-1-spent),exact(-spent)
            p = F(n,d)
            true = {0:wait,4:pos*(1-p)+neg*p,5:pos*p+neg*(1-p)}
            best = max(true,key=true.get)
            regret = true[best]-true[a]
            check(0<=regret<=F(61,10**7))
            audit["switch"] += int(a!=best)
            audit["strict_loss"] += int(regret>0)
            audit["terminal"] += 1
            audit["abstain"] += int(a==0)
        check(0<=a<=5 and mask[a])
        if a==0:
            return {(F(),1):F(1)}
        out = Counter()
        if a>=4:
            p = F(float(oracle.posterior(state)))
            correct = p if a==5 else 1-p
            audit["submit"] += 1
            out[F(1),1] = correct
            out[F(-1),1] = 1-correct
        else:
            options = [(F(float(p)),c) for p,c in ctx.outcomes(public,state,a,oracle)]
            total = sum(p for p,_ in options)
            check(total>0 and abs(total-1)<F(1,10**9))
            for w,event in options:
                if not w:
                    continue
                after = ctx.successor(public,state,a,event)
                fee = F(float(after["charges"]-state["charges"]))
                check(after["tick"]==state["tick"]+1<=6)
                for (r,n),mass in visit(wire(after),spent+fee).items():
                    out[r-fee,n+1] += mass*w/total
        check(sum(out.values())==1 and min(out.values())>=0)
        return {key:mass for key,mass in out.items() if mass}
    obj = visit(wire(ctx.initial(public)),F())
    visit.cache_clear()
    return obj,audit


def floor(v):
    return v.numerator//v.denominator


def projection(parent,child,j):
    base = Counter()
    for (reward,n),mass in parent.items():
        base[floor(-reward*G)] += floor(mass*G)
    c = []
    for eta in (ETA[j],ETA[2]):
        cost = sum((mass*max(F(0),F(-eta,G)-r) for (r,k),mass in child.items()),F(0))
        c.append(-floor(-cost*G*G))
    def total(m,key):
        return sum((k[key]*v for k,v in m.items()),F(0))
    return [floor(G*(total(child,0)-total(parent,0))),floor(G*(total(parent,1)-total(child,1))),
            c,[list(p) for p in sorted(base.items())]]


def boot(gen,archive,image,independent,dest,out,sha,seed):
    global models,other,tape,folder,subdir,fd
    folder,subdir,fd = dest,out,[]
    seal = (dest/"seal").read_bytes()
    tape = (dest/"entropy").read_bytes()
    check(seal==wire(protocol()) and pin(seal)==sha and pin(tape)==seed)
    models = setup(gen,archive,image,fd)
    other = models[6](independent,seal)


def backward(i):
    start = cpu()
    records = (folder/f"joint{i:04d}.gz").read_bytes()
    raw = gzip.decompress(records)
    chunk = block(folder,i)
    check(pin(raw)==chunk["sha"] and pin(wire(chunk["rows"]))==chunk["projection"])
    batch = json.loads(raw)
    check(len(batch)==BATCH)
    totals = Counter()
    h = sha256()
    verified = 0
    for pos in reversed(range(BATCH)):
        index = i*BATCH+pos
        for j in (1,0):
            ref = batch[pos][j]
            meta,task = proposal(models[0],tape,j,index)
            check(all(ref[k]==v for k,v in meta.items()))
            for law in reversed(LAWS):
                dist = {}
                for arm in reversed(ORDER):
                    cfg = list(models)
                    if arm=="parent_interval":
                        cfg[2] = dict(models[2],Q46=models[2]["E6"])
                    obj,audit = solve(task,"interval",law,other,cfg)
                    compact = [[str(r),k,str(p)] for (r,k),p in sorted(obj.items())]
                    check(compact==ref["laws"][law]["unmixed" if arm=="interval" else arm])
                    for label in ("submit","edits","harmful"):
                        check(audit[label]==ref["coverage"][law+"/"+arm].get(label,0))
                    totals.update(audit)
                    dist[arm] = obj
                    h.update(wire([meta,law,arm,compact]))
                    verified += 1
                extra,diag = fee_policy(task,"interval",law,other,models)
                totals.update({"risk_"+k:v for k,v in diag.items()})
                mass = Counter()
                for key,v in dist["interval"].items():
                    mass[key] += 7*v
                for key,v in extra.items():
                    mass[key] += v
                child = {k:v/8 for k,v in mass.items()}
                for k,obj in (("risk",extra),("interval",child)):
                    check(sum(obj.values())==1 and min(obj.values())>0)
                    compact = [[str(r),t,str(p)] for (r,t),p in sorted(obj.items())]
                    check(compact==ref["laws"][law][k])
                    h.update(wire([meta,law,k,compact]))
                    verified += 1
                check(projection(dist["parent_interval"],child,j)==chunk["rows"][pos][law][j])
    models[-1]()
    check(verified==16*BATCH)
    result = dict(batch=i,actions=totals,verified=verified,trace=h.hexdigest(),sha=chunk["sha"],
                  projection=chunk["projection"],source=pin(Path(__file__).read_bytes()),cpu_ns=cpu()-start)
    put(subdir/str(i),wire(result))
    return i


def run(n,gen,archive,image,eval_root,dest,out):
    check(n in SIZES)
    out.mkdir(mode=0o700,exist_ok=True)
    stamp = json.loads((dest/f"prefix{n}").read_bytes())
    check(stamp["pairs"]==n)
    sha,seed = [pin((dest/s).read_bytes()) for s in ("seal","entropy")]
    meta = dict(seal=sha,entropy=seed,replay=pin(Path(__file__).read_bytes()),
                reverse=pin(Path(__file__).with_name("fresh_reverse.py").read_bytes()))
    put(out/"lock",wire(meta))
    jobs = [i for i in range(n//BATCH) if not (out/str(i)).exists()]
    with ProcessPoolExecutor(max_workers=6,mp_context=multiprocessing.get_context("spawn"),initializer=boot,
                             initargs=(gen,archive,image,eval_root,dest,out,sha,seed)) as pool:
        for i in pool.map(backward,jobs):
            if i%16==15:
                print("reverse",BATCH*(i+1),file=sys.stderr,flush=True)
    totals = Counter()
    digest = sha256()
    time = 0
    batches = []
    for i in range(n//BATCH):
        raw = (out/str(i)).read_bytes()
        b = json.loads(raw)
        check(b["source"]==meta["replay"] and b["batch"]==i and b["verified"]==16*BATCH)
        totals.update(b["actions"])
        batches.append([i,b["sha"],b["projection"]])
        digest.update(bytes.fromhex(b["trace"]))
        time += b["cpu_ns"]
    check(pin(wire(batches))==stamp["batch_digest"])
    counts = stamp["counts"]
    check(totals["full"]==2*(counts["parent_interval_full"]+counts["interval_full"]) and
          totals["hia"]==2*(counts["interval_hia"]+counts["parent_interval_hia"]))
    check(totals["risk_full"]==2*counts["risk_forward"] and
          totals["risk_terminal"]==2*counts["risk_terminal"] and
          totals["risk_abstain"]==2*counts["risk_abstain"])
    return dict(**meta,pairs=n,verified=n*16,projection_checks=n*4,batch_digest=stamp["batch_digest"],
                reverse_trace=digest.hexdigest(),calls=totals,worker_cpu_ns=time)


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(run(int(sys.argv[1]),*map(Path,sys.argv[2:])),indent=2,sort_keys=True))
