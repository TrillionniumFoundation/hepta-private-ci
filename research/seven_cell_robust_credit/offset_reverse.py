"""Replay all fee-aware abstentions by direct integer utility, without calling the new HIA head."""
from collections import Counter
from fractions import Fraction as F
from functools import cache
from hashlib import sha256
import gzip
import json
import os
from pathlib import Path
import sys

from concurrent.futures import ProcessPoolExecutor
import multiprocessing
from time import process_time_ns as cpu

from fresh_splice import COHORTS,LAWS,HERE,pin,setup,wire
from pairlog_run import put
from strong_pair import BATCH,ORDER,proposal,protocol
from scale_audit import check


def solve(public,arm,law,independent,info):
    interface,_,actors,legal,argmax,gate,_,_,_ = info
    ctx = interface.ctx
    parent = actors["E6"]
    model = actors["Q46" if arm=="interval" else "E6"]
    table = independent if law=="independent" else interface.planning["OwnTableLaw"](parent,ctx)
    oracle = ctx.Oracle(public,table,parent.artifact["confusion"])
    audit = Counter()
    @cache
    def visit(blob):
        state = json.loads(blob)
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
                for (r,n),mass in visit(wire(after)).items():
                    out[r-fee,n+1] += mass*w/total
        check(sum(out.values())==1 and min(out.values())>=0)
        return {key:mass for key,mass in out.items() if mass}
    obj = visit(wire(ctx.initial(public)))
    visit.cache_clear()
    return obj,audit


def init(gen,archive,terminal,independent,folder,target):
    global info,tape,dest,laws,opened
    dest,opened = target,[]
    seal = (folder/"seal").read_bytes()
    check(seal==wire(protocol()))
    tape = (folder/"entropy").read_bytes()
    check(pin(tape)==json.loads((HERE/"strong_receipt.json").read_bytes())["entropy"])
    info = setup(gen,archive,terminal,opened)
    laws = info[6](independent,seal)


def back(i):
    begin = cpu()
    expected = json.loads((dest/f"report{i:04d}").read_bytes())
    raw = gzip.decompress((dest/f"output{i:04d}.gz").read_bytes())
    check(pin(raw)==expected["after"] and expected["batch"]==i)
    table = json.loads(raw)
    check(len(table)==BATCH*2)
    calls = {k:Counter() for k in ORDER}
    for m in reversed(range(2*BATCH)):
        index = i*BATCH + m//2
        _,task = proposal(info[0],tape,m%2,index)
        for law in reversed(LAWS):
            for arm in reversed(ORDER):
                dist,counts = solve(task,arm,law,laws,info)
                pmf = [[str(x),n,str(p)] for (x,n),p in sorted(dist.items())]
                check(pmf==table[m][arm][law])
                calls[arm].update(counts)
    info[-1]()
    for arm in ORDER:
        for k,name in [("full","forward"),("abstain","abstain"),("terminal","terminal")]:
            check(calls[arm][k]==2*expected["calls"][arm].get(name,0))
    put(dest/f"back{i:04d}",wire(dict(batch=i,trace=pin(raw),calls=calls,cpu=cpu()-begin,
                                     source=pin(Path(__file__).read_bytes()))))
    return i


def run(start,end,gen,archive,terminal,independent,folder,image,dest):
    check(0<=start<end<=512)
    args = gen,archive,terminal,independent,folder,dest
    todo = [i for i in range(start,end) if not (dest/f"back{i:04d}").exists()]
    with ProcessPoolExecutor(max_workers=6,mp_context=multiprocessing.get_context("spawn"),
                             initializer=init,initargs=args) as pool:
        for i in pool.map(back,todo):
            if i%32==31:
                print("reverse",i+1,file=sys.stderr,flush=True)
    counts = {arm:Counter() for arm in ORDER}
    use = 0
    code = pin(Path(__file__).read_bytes())
    h = sha256()
    for i in range(start,end):
        x = json.loads((dest/f"back{i:04d}").read_bytes())
        check(i==x["batch"] and x["source"]==code)
        h.update(wire([i,x["trace"]]))
        use += x["cpu"]
        for arm in ORDER:
            counts[arm].update(x["calls"][arm])
    return dict(first=start,end=end,pmfs=8*BATCH*(end-start),calls=counts,trace=h.hexdigest(),
                source=code,cpu_ns=use)


if __name__=="__main__":
    os.umask(0o077)
    result = run(int(sys.argv[1]),int(sys.argv[2]),*map(Path,sys.argv[3:]))
    print(json.dumps(result,sort_keys=True,indent=2))
