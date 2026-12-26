"""Independent student replay for every frozen temporal routing policy."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from action_edge import ALL,BITS,BUDGETS,K,MASKS,NAMES,SEED,control,families,live,recover
from action_edge_fit import LOCK
from choice_compare import test_tape
from method_data import NONE,sha
from method_eval import paired
from method_stage import sources
from prefix import HERE,require

PIN = "2c630115f1441575e90172d14ad0699764e220fcb2e46c67675b0c978c25b844"
PRIMARY = "1/3"


def frozen():
    raw = (HERE/"action_edge_fit.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN,"frozen edges")
    fit = json.loads(raw)
    require(sources(LOCK)==fit["code"] and set(fit["summary"])==set(NAMES),"identity")
    return fit


def rating(d,c,mask,active,f):
    decision,used = live(d.base,d.group,c,active,mask)
    require(np.array_equal(used,(c.weight&mask)!=0) and int(used.sum())==f.cost[mask],"traffic")
    call = d.label!=NONE
    ok = decision==d.label
    correct = call&ok
    pos = int(call.sum())
    neg = len(ok)-pos
    wrong = call&c.gate&~ok
    fp = ~call&c.gate
    fn = call&~c.gate
    require(np.array_equal(~ok,wrong|fp|fn),"error classes")
    groups = int(d.group.max())+1
    count = lambda take:np.bincount(d.group[take],minlength=groups)
    perfect = count(~ok)==0
    constraints = f.feasible&((mask&f.on)==f.on)&((mask&f.off)==0)
    require(np.array_equal(perfect,constraints) and perfect.sum()==f.complete[mask],"first-error identity")
    first = np.full(groups,len(ok),int)
    np.minimum.at(first,d.group[~ok],np.flatnonzero(~ok))
    first = first[first<len(ok)]
    t = np.stack([count(take) for take in (~call,call,~call&ok,correct)]+[perfect.astype(int)],axis=1)
    return dict(mask=mask,reads=int(used.sum()),eligible=int(c.eligible.sum()),
                disagreements=int((used&(decision!=c.baseline)).sum()),
                total=int(ok.sum()),perfect=int(perfect.sum()),exact=int(correct.sum()),
                fp=int(fp.sum()),fn=int(fn.sum()),wrong=int(wrong.sum()),
                first=[int(v[first].sum()) for v in (fp,fn,wrong)],
                balanced=((1-fp.sum()/neg)+correct.sum()/pos)/2,logged=int(f.logged[mask]),
                action_digest=sha(decision.astype("<i4")),read_digest=sha(used)),t


def random_reference(f,dev,budget,mask):
    t = F(budget)
    devcost = BITS@np.array(dev["buckets"])
    allowed = devcost*t.denominator<=dev["eligible"]*t.numerator
    require(allowed[mask],"budget")
    possible = f.complete[allowed]
    expense = f.cost[allowed]
    n = len(possible)
    return dict(n=n,mean_success=str(F(int(possible.sum()),n)),mean_cost=str(F(int(expense.sum()),n)),
                min=int(possible.min()),max=int(possible.max()),larger=int((possible>f.complete[mask]).sum()),
                ties=int((possible==f.complete[mask]).sum()),
                overspend=int(f.cost[mask])*t.denominator>int(f.cost[-1])*t.numerator)


def run(work,root,folder,reverse):
    fit = frozen()
    w,heads = recover(work)
    d,gate = test_tape(root,folder)
    c = control(d.base,d.group,d.depth,d.catalog,gate,w,fit["threshold"])
    records,checks,totals,links = {},{}, {},{}
    for name,f in families(d,c,heads,reverse):
        dev = fit["summary"][name]
        labels = {"closed":0,"open":ALL}
        uniforms = {}
        for b in BUDGETS:
            for key in ("dialogue","position"):
                labels[key+" "+b] = dev["selected"][b][key]["mask"]
            uniforms[b] = random_reference(f,dev,b,labels["dialogue "+b])
        controls = np.random.default_rng(SEED).choice(MASKS,size=6,replace=False).tolist()
        selected = set(labels.values())
        test = sorted(selected|set(controls),reverse=reverse)
        cases = {}
        for m in test:
            summary,t = rating(d,c,m,heads[name],f)
            if m in selected:
                cases[m] = summary
                totals[name,m] = t
        links[name] = labels
        records[name] = dict(policies=labels,results=cases,random=uniforms,breakdown=f.summary,
                             controls=controls,verified=len(test),all_masks_maximum=int(f.complete.max()),
                             fixed_buckets=c.volume.tolist(),digest=[sha(v) for v in (f.cost,f.complete,f.logged)])
        a = totals[name,labels["dialogue "+PRIMARY]]
        for key in ("closed","open","position "+PRIMARY):
            checks[name+" minus "+key] = paired(a,totals[name,labels[key]],SEED+1)
    selected = lambda k:totals[k,links[k]["dialogue "+PRIMARY]]
    for key in ("bp","newton"):
        checks["pair minus "+key] = paired(selected("pair"),selected(key),SEED+1)
        require(np.array_equal(totals[key,0],totals["pair",0]),"closed controls")
    require(records["pair"]["results"][0]["perfect"]==676,"prior whole-dialogue result")
    return dict(fit=PIN,code=sources(("action_edge_eval.py","choice_compare.py")),
                panel=d.identity(),gate=sha(gate),bucket=sha(c.weight),arms=records,paired=checks)


if __name__=="__main__":
    print(json.dumps(run(*(Path(v) for v in sys.argv[1:4]),bool(int(sys.argv[4]))),
                     sort_keys=True,separators=(",",":")))
