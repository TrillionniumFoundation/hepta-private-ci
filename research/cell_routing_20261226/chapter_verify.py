"""Recompute every displayed contrast. Importing this file requires no Torch."""
from itertools import product
import json
import math
from pathlib import Path
import statistics
import sys

from chapter_replication import ARMS,BASE,BOOK,FOLDER,HERE,MANIFEST,PLAN,SEEDS,SET,check,digest

A = "b95a8b48402ea05116ed9465c37aa70e6770792c3432dddc8a02ec1e1f76f700"
B = "285d091606f46dbc62d3c1be349b2061a8ec577e5f4974ddbb6785af861f201f"
C = "d8bbaad6ee92fb5c1fb5edd33ec82c62a015ac4fc5cd943e7362b85a3c4b01ae"
PRIOR = "ebdcdec6443f5ea84cd94a5f6db8dfbfbf865d75a6e6cf63ccb701d87df15618"
MASS = "7df623fd2d300a4d235d6ee5bd396c9a28258d3a0ccb29abdb054506eba153f8"
TARGETS = dict(zip(("reset","carry","en-US","fr-FR","de-DE","it-IT"),
                   (23638,23638,68696,86005,78717,76116),strict=True))


def frozen(file,pin):
    check(digest(file)==pin,"identity "+str(file))
    return json.loads(Path(file).read_bytes())


def report(train,score,merge,control):
    check(train["plan"]==score["plan"]==PLAN and train["base"]==BASE and
          score["train"]==A and merge["scores"]==B and train["settings"]==SET and
          train["book"]==BOOK and train["manifest"]==MANIFEST and score["archive"]==MASS,
          "bindings")
    check(not any(v["settlement"] for v in (train,score,merge)) and
          not train["production"] and not score["production"] and
          not merge["online_users"] and not merge["erasure_attested"],"claims")
    check(train["script"]==digest(HERE/"chapter_replication.py") and
          all(score["scripts"][k]==digest(HERE/k) for k in ("chapter_counts.py","chapter_score.py"))
          and merge["source"]==digest(HERE/"chapter_merge.py"),"source")
    check(train["chapter_ids"]==[r["sha256"] for r in control["source"]["chapters"]],"chapters")
    check(score["orders"]==[1,4,8] and set(score["panels"])==set(TARGETS),"panels")
    check(len(train["rows"])==16,"schedule")
    arms = {(r["seed"],r["name"]):r for r in train["rows"]}
    check(set(arms)==set(product(SEEDS,ARMS)),"coverage")
    reference = {}
    for v in control["runs"]:
        past = v["training"]
        now = arms[2931,v["profile"]]
        reference[v["profile"]] = dict(delta=now["nll"]-past["test"]["nll_nats_per_byte"],
                        checkpoint_equal=past["checkpoint_sha256"]==now["weights"],
                        same_draws=sum(x["sha"]==y["generated_sha256"] for x,y in
                                       zip(now["generation"],past["generations"],strict=True)))
    results = {}
    mismatch = []
    for seed,r,t in zip(SEEDS,score["rows"],merge["rows"],strict=True):
        check(seed==r["seed"]==t["seed"] and set(r["arms"])==set(ARMS),"ordering")
        check([v["removed"] for v in t["results"]]==[None,0,1,2,3] and
              t["results"][0]["sha"]==r["bank"]["sha"] and r["bank"]["total"]==204800 and
              [v["targets"] for v in t["results"]]==[204800]+[153600]*4,"leave-one")
        layers = r["bank"]["layers"]
        check(len(layers)==9 and all(v["order"]==i and v["updates"]==3200*(65-max(i,1))
              for i,v in enumerate(layers)),"layers")
        check(sum((3+x["order"])*x["contexts"]+9*x["edges"] for x in layers)==t["results"][0]["bytes"],
              "encoded length")
        for name in ARMS:
            a = arms[seed,name]
            check(a["updates"]==204800 and a["targets"]==23638 and
                  a["params"]==(29312 if name=="gru" else 25088) and a["gradient"] and
                  a["changed"] and a["seconds"]>0 and a["windows"]==r["stream"],"arm")
            check([v[0] for v in a["validation"]]==[0,100,200,300,400] and
                  min(a["validation"],key=lambda v:v[1])[0]==a["best"],"selection")
            check(len(a["generation"])==2 and
                  all(x["size"]==64 and x["err"]<=2e-4 for x in a["generation"]),"generation")
            check(r["arms"][name]["reload"]==a["nll"],"reload")
            mismatch.append(abs(a["nll"]-r["arms"][name]["results"]["reset"]["nll"]))
        results[seed] = {}
        for panel,n in TARGETS.items():
            check(score["panels"][panel]["targets"]==n,"targets")
            row = r["static"][panel]
            point = dict(zip(("bigram","k1","k4","k8"),(row["bigram"],*row["scores"]),strict=True))
            for name in ARMS:
                q = r["arms"][name]["results"][panel]
                check(q["targets"]==n,"alignment")
                point[name] = q["nll"]
                point[name+"+k8"] = q["mixed"]
                check(q["mixed"]<=min(q["nll"],point["k8"])+math.log(2)+1e-10 and
                      q["mixed"]<=(q["nll"]+point["k8"])*.5+1e-10,"convex")
            check(all(0<x<math.inf for x in point.values()),"finite")
            results[seed][panel] = point
    check(max(mismatch)<2e-5,"batch agreement")
    keys = results[2931]["reset"].keys()
    means = {p:{k:statistics.mean(results[z][p][k] for z in SEEDS[1:]) for k in keys}
             for p in TARGETS}
    wins = {}
    for name in ARMS:
        for left,right in ((name,"gru"),(name,"k8"),(name+"+k8",name),(name+"+k8","k8")):
            if left==right:
                continue
            wins[left+" vs "+right] = {p:sum(results[z][p][left]<results[z][p][right]
                  for z in SEEDS[1:]) for p in TARGETS if p!="carry"}
    return dict(inputs=[A,B,C,PRIOR],recheck=reference,max_rebatch_diff=max(mismatch),
                means=means,wins=wins,training_runs=16,generated_bytes=2048,
                settlement=False,independent_users=False)


def read(prior):
    return [frozen(HERE/f,pin) for f,pin in (
          ("chapter_train.json",A),("chapter_scores.json",B),("chapter_merge.json",C))]+[frozen(prior,PRIOR)]


if __name__=="__main__":
    prior = Path(sys.argv[1]) if len(sys.argv)>1 else HERE.parents[1]/FOLDER/"memory_v2/results/MEMORY_AGGREGATE.json"
    print(json.dumps(report(*read(prior)),sort_keys=True,separators=(",",":"),allow_nan=False))
