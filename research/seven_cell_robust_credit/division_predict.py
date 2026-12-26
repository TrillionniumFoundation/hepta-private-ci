"""Cold reload, paired intervention and exhaustive independent action checks."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

from division_fit import PLAN,MODELS,SEEDS,ROLES,PAIRS,HALF
from division_wide import Choice,N
from gram_forecast import PHASES,infer
from sense_prepare import HERE,check,digest,dump,put,pin
from set_value_fit import inputs
from set_value_math import D,Q,MASS,solve,parts,exhaustive
from set_value_native import Native


def restore(path,receipt):
    check(digest(path)==receipt["model"],"model identity")
    data = json.loads(path.read_bytes())
    labels,forest = data["labels"],data["forest"]
    check(len(labels)==receipt["rows"] and len(forest)==HALF,"size")
    output = []
    for tree in forest:
        leaf = {}
        for key,indices in tree["leaves"].items():
            weights = Counter()
            per,left = divmod(Q,len(indices))
            for j,i in enumerate(indices):
                weights[labels[i]] += per+int(j<left)
            check(sum(weights.values())==Q,"unit")
            leaf[int(key)] = weights
        output.append((tree["steps"],leaf))
    return output


def conditional(c,n,api,counts):
    # Keep the original empty mass here so the existing sum-of-mass contract holds.
    law = {m:2*w for m,w in c.items()}
    _,masks,values = solve(law,n,api)
    den = 2*D*(N-c.get(0,0))
    if not n or not den:
        counts["no_options" if not n else "no_positive"] += 1
        return 0,0,den
    length = max(range(1,n+1),key=lambda k:api.order(values[k],k))
    return masks[length],values[length],den


def validate(c,n,gates,actions):
    # Compute conditional means with a common denominator. Search every admissible action.
    residual = N-c.get(0,0)
    if not n or not residual:
        check(not any(actions),"empty fallback")
        return 0
    totals = {}
    for z in range(1,1<<n):
        value = 0
        for y,mass in c.items():
            if y:
                value += (D//(z.bit_count()+y.bit_count()))*2*(z&y).bit_count()*mass
        totals[z] = value
    top = min(totals,key=lambda z:(-totals[z],z.bit_count(),parts(z)))
    for blank,selected in zip(gates,actions,strict=True):
        expect = top if totals[top]*(N-blank)>blank*residual*D else 0
        check(expect==selected,"full subset comparison")
    return len(totals)


def evaluate(tables,packet,api,wide,counts):
    x,votes = packet
    n = sum(v>=0 for v in votes)
    laws = {}
    for letter,model in tables.items():
        result,work = infer(model,x)
        check(sum(result.values())==N and (letter!="P" or not result.get(0)),"distribution")
        laws[letter] = result
        counts[letter+"_branches"] += work
    pooled = dict(Counter(laws["L"])+Counter(laws["M"]))
    answer = solve(pooled,n,api)
    counts["pool_loss"] += int(exhaustive(pooled,n,answer)>0)
    row = [answer[0]["joint"]]
    gates = [laws[k].get(0,0) for k in ("L","G")]
    for label in ("M","P"):
        best,value,den = conditional(laws[label],n,api,counts)
        pair = [best if wide.choose(value,den,p) else 0 for p in gates]
        counts["conditional_subsets"] += validate(laws[label],n,gates,pair)
        row.extend(pair)
        counts["denied_tie"] += sum(int(value*(N-p)==den*p and den>0) for p in gates)
    counts.update(rows=1,pooled_subsets=1<<n,tree_visits=4*HALF)
    return row+[pooled.get(0,0),*gates]


def block(request):
    name,fit,repeat,kernel,dest = request
    info = json.loads((HERE/"division_fit.json").read_bytes())
    sources = {role:restore(fit/(name+"_"+role),info["fits"][name+"_"+role]) for role in ROLES}
    api,wide = Native(repeat/"kernel"),Choice(kernel)
    counts = Counter()
    groups = {}
    try:
        for phase in PHASES:
            packet,_ = inputs(repeat/phase,phase)
            groups[phase] = [evaluate(sources,r,api,wide,counts) for r in packet["inputs"]]
        counts.update(api.calls)
        counts["wide"] = wide.total
    finally:
        api.close()
        wide.close()
    put(dest/name,dump(groups))
    return name,dict(output=pin(dump(groups)),counts=counts)


def run(fit,repeat,kernel,dest):
    note = json.loads((HERE/"division_fit.json").read_bytes())
    check(note["design"]==PLAN==digest(HERE/"DIVISION_PLAN.md") and
          note["source"]==digest(HERE/"division_fit.py"),"design")
    names = sorted(f"{seed}_{source}" for seed in SEEDS for source in MODELS)
    dest.mkdir(mode=0o700)
    with ProcessPoolExecutor(max_workers=3) as workers:
        results = dict(workers.map(block,((name,fit,repeat,kernel,dest) for name in names)))
    total = Counter()
    for record in results.values():
        total.update(record["counts"])
    total["subsets_checked"] = total["pooled_subsets"]+total["conditional_subsets"]
    return dict(source=digest(Path(__file__)),fit=digest(HERE/"division_fit.json"),
                kernel=digest(HERE/"division_kernel.json"),helper=digest(HERE/"division_wide.py"),
                choices=PAIRS,results=results,counts=total)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
