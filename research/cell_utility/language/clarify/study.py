"""Count assisted and unassisted successes separately. No tool authority."""
from fractions import Fraction
import json
from math import comb
from pathlib import Path
import sys
import numpy as np

from prefix import root
from hia_online.check import require
from student.retail import EMAIL,ZIP,WRITES,partitions,source_tools,required
from ..chain import continuation,execute,GOALS
from ..intent import HERE,label,read
from ..scope.study import additional,masks,record
from ..selective.controls import block,train

BUDGETS = (0,16,32,64,128,256,None)


def chance(total,live,missing,allow):
    """Probability of losing no more than allow successes under uniform missingness."""
    require(0<=live<=total and 0<=missing<=total,"population")
    lo = max(0,missing+live-total)
    hi = min(missing,live,allow)
    if hi<lo:
        return Fraction(0)
    if hi==min(missing,live):
        return Fraction(1)
    return Fraction(sum(comb(live,k)*comb(total-live,missing-k) for k in range(lo,hi+1)),
                    comb(total,missing))


def sensitivity(prompts,live,noncancel,extra_target,base,done):
    require(0<=live<=extra_target<=prompts and 0<=noncancel<=prompts,"cohort")
    answers = {}
    for rate in (5,10,20,50):
        b = rate*prompts//100
        s = chance(prompts,live,b,base+live-85)
        answers[str(rate)] = dict(failures=b,worst_writes=base+max(0,live-b),
            worst_completed=done+2*max(0,extra_target-b),wrong_cancel_max=min(noncancel,b),
            uniform_pass=float(s),numerator=str(s.numerator),denominator=str(s.denominator))
    return dict(prompts=prompts,autonomous=base,assisted_ceiling=live,total_ceiling=base+live,
                completed_ceiling=done+2*extra_target,sensitivity=answers)


def select(texts,pred,base,margin,cal):
    """Rank all prompts without reading labels, task identities or order status."""
    indices = [i for i,p in enumerate(pred) if p==3 and base[i] in (1,2)]
    by_hash = {i:root(["neutral-v1",texts[i]]) for i in indices}
    ratio = {i:Fraction(int(margin[base[i]][i]),cal[str(base[i])]["cut"]) for i in indices}
    return dict(precision=sorted(indices,key=lambda i:(-ratio[i],by_hash[i])),
                blind=sorted(indices,key=by_hash.get))


def eligible(repo,texts,truth):
    _,db = source_tools(repo)
    pool = partitions(db,repo/"data/tau2/results/final")["B"]
    live = np.zeros(len(texts),dtype=bool)
    for i,(s,y) in enumerate(zip(texts,truth,strict=True)):
        if y==3:
            continue
        position = int(root(["pair-v1",s]),16)
        account = pool[position%len(pool)]
        kind = (EMAIL,ZIP)[(position//len(pool))%2]
        t = continuation(db,account,GOALS[y],True,kind)
        live[i] = required(t,db.orders[t.order]) in WRITES
    return live


def run(csv,repo,work,binary):
    dev,ev,_ = read(csv)
    raw = [s for s,_ in ev]
    n = len(raw)
    base,texts,m,evidence,gap = train(dev,raw,additional(),return_margins=True)
    previous = json.loads((HERE/"scope/results.json").read_bytes())
    checks = list(map(masks,texts))
    proposals,ranks,stress = {},{},{}
    for k in ("last","L6","lexical"):
        p = block(base,np.array([item[k] for item in checks]))
        probes = record(p,n,m)
        require(probes==previous["arms"][k]["probe"],"probe change")
        stress[k] = dict(autonomous_mistakes=probes["extra_changes"]+
                         probes["denied_changes"]+probes["prohibitions"]["mutations"],
                         questions_on_all_probes=int(((base[n:]!=p[n:])&(p[n:]==3)).sum()))
        proposals[k] = p[:n]
        ranks[k] = select(raw,p[:n],base[:n],gap,evidence["negative"])
    # No target, synthetic account information or later approvals above this line.
    truth = np.array([label(k) for s,k in ev])
    live = eligible(repo,raw,truth)
    require(live.sum()==94,"eligible change")
    proposals["universal"] = np.full(n,3)
    ranks["universal"] = dict(all=list(range(n)))
    verify = dict(oracle=truth)
    result = {}
    for k,p in proposals.items():
        ready = (p==truth)&(truth!=3)
        delta = ((p==1)|(p==2))&(p!=truth)
        r = dict(wrong_mutations=int(delta.sum()),autonomous_completed=2*int(ready.sum()),
                 autonomous=int(live[ready].sum()),reports={})
        if k!="universal":
            require(r["autonomous"]==previous["arms"][k]["granted"] and
                    r["autonomous_completed"]==previous["arms"][k]["completed"],"autonomous count")
        for ranking,order in ranks[k].items():
            require(len(set(order))==len(order) and all(p[i]==3 for i in order),"invalid questions")
            table = {}
            for cap in ((None,) if k=="universal" else BUDGETS):
                ids = np.array(order[:cap],dtype=int)
                row = sensitivity(len(ids),int(live[ids].sum()),int((truth[ids]!=1).sum()),
                    int((truth[ids]!=3).sum()),r["autonomous"],r["autonomous_completed"])
                table["all" if cap is None else str(cap)] = row
                if (cap is None and ranking=="precision") or (k,cap,ranking)==("last",128,"precision"):
                    v = p.copy()
                    v[ids] = truth[ids]
                    verify[k if cap is None else "pilot"] = v
            r["reports"][ranking] = table
        result[k] = r
    actual = execute(raw,truth,verify,repo,work,binary)
    for k,o in actual["arms"].items():
        if k=="oracle":
            continue
        owner,cap = ("last","128") if k=="pilot" else (k,"all")
        analytic = result[owner]["reports"]["precision"][cap]
        require(o["completed"]==analytic["completed_ceiling"] and not o["refusal_effects"] and
                o["granted"]==analytic["total_ceiling"],"counterfactual accounting")
    primary = result["last"]["reports"]["precision"]["128"]
    passed = not (result["last"]["wrong_mutations"] or stress["last"]["autonomous_mistakes"]) and (
              primary["sensitivity"]["10"]["worst_writes"]>=85)
    return dict(arms=result,probes=stress,simulator=actual,passed=passed)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
