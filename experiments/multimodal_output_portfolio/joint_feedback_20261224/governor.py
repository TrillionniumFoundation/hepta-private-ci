"""Nonanticipating last-step stop and a separate expanded-menu comparison."""
import argparse
from collections import Counter
import io
import json
from math import fsum
from pathlib import Path
import sys
import time
import zipfile

from residual import generate, score, predict, CODEC
from saved import check, decode, charge
from analyze import EVAL, TRAIN, SCHEDULES, schedule, measure, summary, paired, pooled
from prepare import BANK, BANK_JSON, bound, sha, dump, write
from test_bridge import run, oracle, structural_units


def no_change(t, k, payload):
    """k is the first of the two terminal children at the last decision."""
    check(k >= 9 and k%2 == 1 and k < 73,"last decision")
    i = (k-1)//8
    return all(charge(child)>charge(i)
               and all(payload[x] == payload[y] for x,y in zip(t[child]["cache"],t[i]["cache"]))
               for child in (k,k+1))


def guard(tree, routes, payload):
    # Both tapes at the same live state must share a choice, before the second sign.
    chosen = {}
    for j in routes:
        i = (j-1)//8 if j>8 else j
        if not i:
            check(routes==[0]*4,"root policy")
            return routes
        group = (j-1)%8//2 if j>8 else -1
        key = tree[i]["key"]
        check(chosen.setdefault(key,group)==group, "public-history decision")
    decisions = {}
    for i in range(1,9):
        key = tree[i]["key"]
        group = chosen.get(key,-1)
        if group>=0 and no_change(tree,8*i+2*group+1,payload):
            decisions[key] = True
    return [(j-1)//8 if j>=9 and decisions.get(tree[(j-1)//8]["key"]) else j for j in routes]


def replay(t,v,binary):
    rows = [(r["key"],s,r["cache"]) for r,s in zip(t,v)]
    ce,units,actual = run(binary,rows)
    want,paths = oracle(v)
    check(units==structural_units(rows) and actual==paths and abs(want-ce)<2e-14, "native")
    return paths


def mass(paths):
    return {k:v/4 for k,v in Counter(paths).items()}


def select(t,train,payload,binary,old):
    v = predict(t,train,"conditional")
    src = replay(t,v,binary)
    check({str(k):x for k,x in mass(src).items()}==old,"earlier decision")
    revised = guard(t,src,payload)
    w = v.copy()
    for k in range(9,73,2):
        if no_change(t,k,payload):
            w[k] = w[k+1] = w[(k-1)//8]
    rerun = replay(t,w,binary)
    check(guard(t,rerun,payload)==rerun,"dominance")
    return dict(old=src,guarded=revised,rerun=rerun)


def evaluate(trees, decisions, cases, fixed, expanded):
    obs = {k:[] for k in ("old","guarded","rerun","fixed","copy","char","word","train_menu")}
    changed = 0
    savings = []
    for i in cases:
        tree = trees[i]
        for a,b in zip(decisions[i]["old"],decisions[i]["guarded"]):
            check(tree[a]["q"]==tree[b]["q"] and charge(b)<=charge(a), "pathwise identity")
            changed += int(a!=b)
            savings.append(float(charge(a)-charge(b)))
        for k in ("old","guarded","rerun"):
            obs[k].append(measure(tree,i,mass(decisions[i][k])))
        for k,p in [("fixed",schedule(fixed)),("copy",{0:1}),("char",{1:1}),("word",{2:1}),
                    ("train_menu",expanded)]:
            obs[k].append(measure(tree,i,p))
    return dict(policies={k:summary(v) for k,v in obs.items()},
                saved_tapes=changed,total_tapes=len(savings),
                expected_fee_saving=fsum(savings)/len(savings),
                saved_excess_per_stop=max(savings),
                comparisons={a+"_minus_"+b:paired(obs[b],obs[a]) for a,b in
                (("guarded","old"),("guarded","fixed"),("rerun","fixed"),
                 ("guarded","train_menu"),("rerun","train_menu"))})


def experiment(bank,trained,old,binary,out):
    start = time.monotonic()
    out.mkdir(mode=0o700)
    module, = (trained/"source").rglob("neural_media_codecs.py")
    bound(module.read_bytes(),CODEC)
    sys.path.insert(0,str(module.parent.resolve()))
    import neural_media_codecs as codec
    with zipfile.ZipFile(io.BytesIO(bound(bank.read_bytes(),BANK))) as panel:
        packets=json.loads(bound(panel.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
        def fetch(x):
            return bound(panel.read(x["name"]),x["sha256"])
        manifest = json.loads((trained/"private_manifest.json").read_bytes())
        def saved(name):
            return bound((trained/name).read_bytes(),manifest[name])
        def target(i):
            return [decode(m,fetch(p)) for m,p in enumerate(packets[i]["targets"])]
        train = {i:target(i) for i in TRAIN}
        decisions,trees,decoded,media={},{},{},{}
        previous = json.loads((old/"actions.json").read_bytes())
        for i,packet in enumerate(packets):
            corpus = [r[0] for j,r in train.items() if i!=j]
            trees[i],decoded[i] = generate(i,packet,fetch,corpus,saved,codec,out)
            file = f"media_{i:02d}.zip"
            check((out/file).read_bytes()==(old/file).read_bytes(),"same byte bank")
            with zipfile.ZipFile(out/file) as z:
                data = [z.read(name) for name in z.namelist()]
                media[i] = {sha(x):x for x in data}
        for i in TRAIN:
            score(trees[i],decoded[i],train[i])
            for r in trees[i]:
                r["gross"] = {i:r["gross_value"]}
        def value(p):
            return pooled([measure(trees[i],i,p) for i in TRAIN])
        fixed = max(SCHEDULES,key=lambda s:value(schedule(s)))
        check(list(fixed)==previous["selected"],"same schedule")
        key,expanded = max([("original_fixed",schedule(fixed)),("char",{1:1}),("word",{2:1})],
                           key=lambda x:value(x[1]))
        for i in range(16):
            decisions[i] = select(trees[i],[trees[j] for j in TRAIN if j!=i],media[i],
                                  binary,previous["policies"][str(i)]["conditional"])
        write(out/"policy.json",dump(dict(decisions=decisions,base=fixed,extra=key)))
        for i in EVAL:
            score(trees[i],decoded[i],target(i))
            for r in trees[i]:
                r["gross"] = {i:r["gross_value"]}
    return dict(train=evaluate(trees,decisions,TRAIN,fixed,expanded),
                evaluation=evaluate(trees,decisions,EVAL,fixed,expanded),
                fixed=fixed,expanded=key,native_tables=288,wall_s=time.monotonic()-start)


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    for name in ("bank","trained","old","binary","out","result"):
        ap.add_argument(name,type=Path)
    a = ap.parse_args()
    r = experiment(a.bank,a.trained,a.old,a.binary.resolve(),a.out)
    with a.result.open("x") as f:
        print(json.dumps(r,indent=2,sort_keys=True,allow_nan=False),file=f)
