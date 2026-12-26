"""Calibrate or evaluate the E6 shared-bias edit using a checked HIA step receipt."""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from hashlib import sha256
from math import floor,ceil
from pathlib import Path
import sys,json,time
from bridge import LIMIT,solve

HERE=Path(__file__).resolve().parent
SCALE=65536
FIT=(391600723,512)
TEST=(981107352,2048)


def load(native, evidence):
    global g,ray,ctx,np,F,sha
    assert __debug__, "use assertions"
    for root, name, digest in (
        (native,"ray.py","47608dc8bbd526077f7003efcd6daffa532682eec00735075f085e4604bef5ca"),
        (evidence,"guard.py","f35f47bdecad65bb6a4527669503d0fa047e2c342858d63200cc0e8fe3ad9ec2")):
        if sha256((root/name).read_bytes()).hexdigest()!=digest:
            raise ValueError(f"source changed {name}")
    sys.path[:0]=[str(native.resolve()),str(evidence.resolve())]
    import guard as g
    import ray
    ctx,np,F=g.CTX,g.np,g.F


def choose(actor,p,s):
    q=actor.predict(p,s)["q"]
    assert np.isfinite(q).all()
    mask=ctx.legal(p,s)
    return int(np.argmax(np.where(mask,q,-np.inf))),q


def inventory(p):
    memo={}
    def visit(s):
        key=g.context.canonical(s)
        if key in memo:
            return memo[key][0]
        a,q=choose(g.BASE,p,s)
        if a in g.TERMINAL:
            closure=frozenset([a])
            row=None
        else:
            closure=frozenset().union(*(visit(z) for z in g.children(p,s,a)))
            legal=[i for i in g.TERMINAL if ctx.legal(p,s)[i]]
            b=max(legal,key=lambda i:q[i])
            margin=(F(float(q[a]))-F(float(q[b])))*SCALE
            step=ceil(margin) if b<a else floor(margin)+1
            assert step>=1
            row=(step,closure=={b},a,b)
        memo[key]=(closure,s,row)
        return closure
    visit(ctx.initial(p))
    return memo


def calibration(p):
    return [row[:2] for _,_,row in inventory(p).values() if row is not None]


def audit(p):
    counts=Counter()
    for _,s,row in inventory(p).values():
        if row is None:
            continue
        threshold,safe,a,b=row
        action,_=choose(SELECTED,p,s)
        counts["rows"]+=1
        counts["safe"]+=safe
        counts["safe_terminal"]+=safe and action==b
        counts["unsafe_change"]+=not safe and action!=a
        counts["unexpected"]+=action!=(b if STEP>=threshold else a)
    return counts


def plan(p):
    # Preserve the original five policies. The deterministic arm slot is
    # replaced, never used as a comparator under its former name.
    _,plans,counts=g.plan(p)
    chosen={}
    def visit(s):
        key=g.context.canonical(s)
        if key in chosen:
            return
        a,_=choose(SELECTED,p,s)
        chosen[key]=a
        if a not in g.TERMINAL:
            for z in g.children(p,s,a):
                visit(z)
    visit(ctx.initial(p))
    plans["deterministic"]=chosen
    return p,plans,audit(p)


def evaluate(args):
    global STEP,SELECTED
    expected=json.loads(args.result.read_bytes())
    inputs=args.thresholds.read_bytes()
    assert expected["rows_sha256"]==sha256(inputs).hexdigest()
    assert expected["source_sha256"]==sha256((HERE/"bridge.py").read_bytes()).hexdigest()
    assert expected["elf_sha256"]=="4339a4262ec2eaa36c9d3aa9a0fb5606b27691acce5e3e5966e49689fb5c5612"
    assert expected["result"]==solve(json.loads(inputs),ray,ray.intersect)
    STEP=expected["result"]["step"]
    delta=np.zeros((3,49))
    delta[:,48]=-STEP/SCALE
    candidate,receipt=g.codec.apply(g.E6,delta,F(5,8))
    model=g.codec.decode(candidate)
    del model["nominal_raw"]
    SELECTED=ctx.deploy["NumpyPolicy"](model)
    train=g.worlds.sample(*FIT,"ray-fit")
    test=g.worlds.sample(*TEST,"ray-test")
    previous=[(g.SEED,g.N),(g.ex.SEEDS["train"],g.ex.TRAIN_N),(g.ex.SEEDS["test"],g.ex.TEST_N)]
    prior=[p for seed,n in previous for p in g.worlds.sample(seed,n,"prior")]
    key=lambda p:g.context.canonical({k:p[k] for k in g.worlds.DOMAIN})
    assert len(set(map(key,train+test)))==len(train)+len(test)
    assert not set(map(key,prior)).intersection(map(key,train+test))
    with ProcessPoolExecutor(3) as pool:
        replay=[x for rows in pool.map(calibration,train,chunksize=16) for x in rows]
        assert json.loads(inputs)==[list(x) for x in replay]
        train_check=sum(pool.map(audit,train,chunksize=16),Counter())
        plans=list(pool.map(plan,test,chunksize=16))
    seal=sha256()
    for p,actions,_ in plans:
        seal.update((g.context.canonical([p,actions])+"\n").encode())
    with ProcessPoolExecutor(3,initializer=g.eval_init) as pool:
        scored=list(pool.map(g.score,plans,chunksize=16))
    metrics,checks,_=g.analyze([result for result,_ in scored])
    for tab in (metrics,checks):
        for values in tab.values():
            values["selected"]=values.pop("deterministic")
            values["full"]=values.pop("unguarded")
    assert g.codec.restore(candidate,g.E6,receipt)==g.E6
    assert g.codec.restore(g.CANDIDATE,g.E6,g.RECEIPT)==g.E6
    return dict(metrics=metrics,checks=checks,train_check=train_check,
                test_check=sum((record[2] for record in plans),Counter()),
                train=FIT,test=TEST,policy_sha256=seal.hexdigest(),step=STEP,
                training_receipt=receipt,full_receipt=g.RECEIPT,
                restored=True,production_adopted=False,
                score_cpu_seconds=sum(t for _,t in scored))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("fit","evaluate"))
    parser.add_argument("--native",type=Path,required=True)
    parser.add_argument("--evidence",type=Path,required=True)
    parser.add_argument("--thresholds",type=Path,default=HERE/"thresholds.json")
    parser.add_argument("--result",type=Path,default=HERE/"step.json")
    args=parser.parse_args()
    load(args.native,args.evidence)
    t=time.perf_counter()
    if args.mode=="fit":
        with ProcessPoolExecutor(3) as pool:
            rows=[r for w in pool.map(calibration,g.worlds.sample(*FIT,"ray-fit"),chunksize=16) for r in w]
        print(json.dumps(rows,separators=(",",":")))
    else:
        d=evaluate(args)
        d.update(wall_seconds=time.perf_counter()-t,
                 source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                 protocol_sha256=sha256((HERE/"PROTOCOL.md").read_bytes()).hexdigest())
        print(json.dumps(d,sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
