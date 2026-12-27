"""Re-evaluate frozen policies with a common risk threshold. Original trajectories only for audit."""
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
from time import process_time_ns as cpu,perf_counter_ns as wall

from fresh_compare import Aggregate,Compare,GRID,decode,metrics
from fresh_splice import COHORTS,LAWS,HERE,S,WEIGHTS,budget,encode,setup,pin,wire
from offset_check import P,U,PIN,Offset
from pairlog import BATCH,ETA,block
from pairlog_run import put
from scale_audit import check
from strong_pair import ORDER,proposal,protocol

THRESHOLD = 1176250
check(ETA[2]==100*THRESHOLD)


def prepare(gen,archive,image,evaluation,source,new,out):
    global info,other,api,tape,fs,folder,dest
    folder,dest,fs = source,out,[]
    seal = (folder/"seal").read_bytes()
    check(seal==wire(protocol()))
    info = setup(gen,archive,image,fs)
    other = info[6](evaluation,seal)
    tape = (folder/"entropy").read_bytes()
    api = Offset(new)


def solve(world,arm,stats):
    interface,flow,actors,legal,argmax,choose,_,counts,_ = info
    model = actors["E6" if arm==ORDER[0] else "Q46"]
    def act(label,public,state,mask,key):
        check(mask==legal(public,state) and mask[0] and mask[4] and mask[5])
        pred = model.predict(public,state)
        stats["forward"] += 1
        a = argmax(pred,mask)
        if a<4:
            return a
        x = F(float(pred["bank"][7]))
        check(0<=x<=1)
        old = choose(a,max(0,x*S//1-3),min(S,-(-x*S//1)+3))
        charges = F(float(state["charges"]))
        cost = round(charges*U)
        check(0<=cost<=2*U and abs(charges-cost/F(U))<=F(1,2*U))
        low,high = x*P//1,-(-x*P//1)
        new = api(low,high,cost,U+THRESHOLD)
        check(new in (0,old))
        stats["terminal"] += 1
        stats["rounded"] += int(abs(charges-cost/F(U))>F(1,10**12))
        if new==0:
            stats["abstain"] += 1
            stats["early"] += int(state["tick"]<6)
        return new
    env = flow.ReachableOriginalPolicy(world,interface,actors["E6"],other,act,counts,budget)
    return {law:encode(env.evaluate(law,"candidate")["joint"]) for law in LAWS}


def batch(i):
    t = cpu()
    input_bytes = gzip.decompress((folder/f"joint{i:04d}.gz").read_bytes())
    receipt = block(folder,i)
    check(pin(input_bytes)==receipt["sha"])
    examples = json.loads(input_bytes)
    check(len(examples)==BATCH)
    calls = {k:Counter() for k in ORDER}
    digest = sha256()
    rows = []
    for offset,pair in enumerate(examples):
        for j,old in enumerate(pair):
            meta,world = proposal(info[0],tape,j,i*BATCH+offset)
            check(all(old[k]==v for k,v in meta.items()))
            arms = {}
            for arm in ORDER:
                z = solve(world,arm,calls[arm])
                for law in LAWS:
                    prior = old["laws"][law][arm]
                    check(decode(prior)[1]==decode(z[law])[1])
                arms[arm] = z
            rows.append(arms)
            digest.update(wire(arms))
    info[-1]()
    check(len(rows)==2*BATCH)
    raw = wire(rows)
    put(dest/f"output{i:04d}.gz",gzip.compress(raw,mtime=0))
    put(dest/f"report{i:04d}",wire(dict(batch=i,before=receipt["sha"],after=pin(raw),
                                        trace=digest.hexdigest(),calls=calls,cpu=cpu()-t)))
    return i


def lock(source,dest):
    receipt = (source/"complete").read_bytes()
    check(receipt==(HERE/"strong_receipt.json").read_bytes())
    q = json.loads(receipt)
    check(pin((source/"entropy").read_bytes())==q["entropy"])
    check(q["prefixes"][-1]["pairs"]==131072)
    spec = dict(pairs=131072,threshold=THRESHOLD,grid=U,prob=P,manifest=PIN,models=WEIGHTS,
                original=pin(receipt),internal={k:pin((HERE/k).read_bytes()) for k in
                  ("offset_check.py","offset_scan.py","fresh_compare.py","fresh_splice.py","strong_pair.py")})
    dest.mkdir(mode=0o700,exist_ok=True)
    key = dest/"lock"
    if not key.exists():
        put(key,wire(spec))
    check(not key.is_symlink() and key.read_bytes()==wire(spec))
    return spec


def run(start,stop,*paths):
    before = wall()
    check(0<=start<stop<=512)
    spec = lock(paths[-3],paths[-1])
    todo = [i for i in range(start,stop) if not (paths[-1]/f"report{i:04d}").exists()]
    with ProcessPoolExecutor(max_workers=min(6,max(len(todo),1)),mp_context=multiprocessing.get_context("spawn"),
                             initializer=prepare,initargs=paths) as pool:
        for i in pool.map(batch,todo):
            if i%16==15:
                print("batch",i+1,file=sys.stderr,flush=True)
    return dict(spec=pin(wire(spec)),finished=len(todo),start=start,stop=stop,wall=wall()-before)


if __name__=="__main__":
    os.umask(0o077)
    doc = run(int(sys.argv[1]),int(sys.argv[2]),*map(Path,sys.argv[3:]))
    print(json.dumps(doc,sort_keys=True))
