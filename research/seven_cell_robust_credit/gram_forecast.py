"""Open exported trees without labels from the evaluation phases; exhaustively check each action."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

from gram_train import KINDS,LOCK,MODELS,SEEDS
from sense_prepare import HERE,check,digest,dump,pin,put
from set_value_fit import inputs,posterior
from set_value_math import MASS,Q,solve,exhaustive
from set_value_native import Native

RULES = ("joint","majority","single")
PHASES = "BCS"


def reopen(model):
    tables = []
    for tree in model["forest"]:
        buckets = {}
        for index,items in tree["leaves"].items():
            unit,carry = divmod(Q,len(items))
            totals = Counter()
            for j,v in enumerate(items):
                totals[model["labels"][v]] += unit+int(j<carry)
            check(sum(totals.values())==Q,"leaf distribution")
            buckets[int(index)] = totals
        tables.append((tree["steps"],buckets))
    check(len(tables)==96,"tree budget")
    return tables


def infer(tables,vector):
    law = Counter()
    checks = 0
    for steps,leaves in tables:
        i = 0
        for _ in range(10):
            f,v,left,right = steps[i]
            if f==-2:
                law.update(leaves[i])
                break
            i = right if vector[f]>v else left
            checks += 1
        else:
            raise ValueError("depth")
    return dict(law),checks


def block(req):
    name,weights,ref,repeat,out = req
    expected = json.loads((HERE/"gram_train.json").read_bytes())
    model = json.loads((weights/name).read_bytes())
    check(digest(weights/name)==expected["fits"][name]["model"],"reopen tree file")
    tables = reopen(model)
    api = Native(ref)
    count = Counter()
    answers = {}
    try:
        for phase in PHASES:
            batch,_ = inputs(repeat/phase,phase)
            rows = []
            for i,(x,votes) in enumerate(batch["inputs"]):
                n = sum(v>=0 for v in votes)
                law,checks = infer(tables,x)
                if i%31==0:
                    check(law==posterior(model,x)["law"],"original loader")
                    count["original"] += 1
                result = solve(law,n,api)
                loss = exhaustive(law,n,result)
                count.update(inputs=1,branches=checks,leaves=96,subsets=1<<n,rounding_loss=int(loss>0))
                rows.append([*(result[0][k] for k in RULES),law.get(0,0)])
                check(all(0<=m<1<<n for m in rows[-1][:3]) and 0<=rows[-1][-1]<=MASS,"visible")
            answers[phase] = rows
        count.update(api.calls)
    finally:
        api.close()
    put(out/name,dump(answers))
    return name,dict(output=pin(dump(answers)),counts=count)


def run(repeat,weights,out):
    note = json.loads((HERE/"gram_train.json").read_bytes())
    check(note["plan"]==LOCK==digest(HERE/"GRAM_PLAN.md") and
          note["source"]==digest(HERE/"gram_train.py"),"locked training")
    keys = sorted(f"{seed}_{source}_{kind}" for seed in SEEDS for source in MODELS for kind in KINDS)
    check(keys==sorted(note["fits"]),"complete training")
    out.mkdir(mode=0o700)
    with ProcessPoolExecutor(max_workers=3) as pool:
        results = dict(pool.map(block,((k,weights,repeat/"kernel",repeat,out) for k in keys)))
    grand = Counter()
    for result in results.values():
        grand.update(result["counts"])
    for phase in PHASES:
        rows = json.loads((repeat/(phase+".out")).read_bytes())
        check(digest(repeat/(phase+".out"))==json.loads((HERE/f"set_value_forecast_{phase}.json").read_bytes())["output"],
              "previous run")
        old = [[*(r["choices"][k] for k in RULES),r["empty"]] for r in rows]
        check(old==json.loads((out/"731_extra_raw").read_bytes())[phase],"original predictions")
    return dict(source=digest(Path(__file__)),fit=digest(HERE/"gram_train.json"),outputs=results,
                phases=PHASES,rules=RULES,counts=grand)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
