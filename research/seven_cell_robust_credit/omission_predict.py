"""Compute paired policies on frozen unlabeled feature packets, then record identities."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

from division_wide import Choice,N
from gram_forecast import PHASES,infer
from omission_fit import ARMS,NAMES,PLAN
from return_fit import proposer,tables
from return_predict import read
from sense_prepare import HERE,check,digest,dump,pin,put
from set_value_fit import inputs
from set_value_math import D,exhaustive,solve
from set_value_native import Native


def block(params):
    key,fit,packets,lib,out,objects = params
    models = {}
    for label,stamp in objects.items():
        groups = read(fit/key/label,stamp["model"])
        models[label] = [tree for g in groups for tree in tables(g["forest"],g["labels"])]
        check(len(models[label])==48,"same deployment budget")
    check(set(models)==set(ARMS[1:])|{"L","M","G"},"treatment set")
    api = Native(packets/"kernel")
    wide = Choice(lib)
    visits = {name:Counter() for name in models}
    rows = {}
    pooled = Counter()
    try:
        for stage in PHASES:
            packet,_ = inputs(packets/stage,stage)
            output = []
            for x,votes in packet["inputs"]:
                width = sum(v>=0 for v in votes)
                measures = {}
                for role in ("L","M","G"):
                    law,work = infer(models[role],x)
                    visits[role].update(queries=48,branches=work)
                    check(sum(law.values())==N,"tree mass")
                    measures[role] = law
                total = dict(Counter(measures["L"])+Counter(measures["M"]))
                report = solve(total,width,api)
                gap = exhaustive(total,width,report)
                pooled.update(queries=1,subsets=1<<width,rounded_loss_count=int(gap>0))
                picks = [report[0]["joint"]]
                blank = measures["G"].get(0,0)
                for arm in ARMS[1:]:
                    action,value,den = proposer(models[arm],x,width,api,visits[arm])
                    check(den==2*D*N,"nonempty member models")
                    use = wide.choose(value,den,blank)
                    check(use==int(value*(N-blank)>den*blank),"strict decision")
                    picks.append(action if use else 0)
                check(all(0<=k<1<<width for k in picks),"directory width")
                output.append(picks)
            rows[stage] = output
        check(all(v["queries"]==pooled["queries"]*48 for v in visits.values()),"query alignment")
        payload = dump(rows)
        put(out/key,payload)
        return key,dict(output=pin(payload),calls=api.calls,comparisons=wide.total,
                        branches={k:v["branches"] for k,v in visits.items()},pooled=pooled,
                        member_subsets=sum(v["checked_actions"] for v in visits.values()))
    finally:
        api.close()
        wide.close()


def run(fit,packets,lib,out):
    manifest = HERE/"omission_fit.json"
    receipt = read(manifest,"11ab526df510978345a794c863680510324cfc37c81a8fc77cdb5918bf559c70")
    check(receipt["source"]==digest(HERE/"omission_fit.py") and receipt["helper"]==digest(HERE/"return_fit.py")
          and receipt["plan"]==PLAN==digest(HERE/"OMISSION_PLAN.md") and
          sorted(receipt["records"])==sorted(NAMES),"training lock")
    out.mkdir(mode=0o700)
    jobs = ((k,fit,packets,lib,out,receipt["records"][k]["objects"]) for k in NAMES)
    with ProcessPoolExecutor(max_workers=3) as pool:
        data = dict(pool.map(block,jobs))
    counts = {}
    for k in ("calls","branches","pooled"):
        terms = Counter()
        for d in data.values():
            terms.update(d[k])
        counts[k] = terms
    for k in ("member_subsets","comparisons"):
        counts[k] = sum(d[k] for d in data.values())
    return dict(fit=digest(manifest),source=digest(Path(__file__)),arms=ARMS,counts=counts,
                results=data)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
