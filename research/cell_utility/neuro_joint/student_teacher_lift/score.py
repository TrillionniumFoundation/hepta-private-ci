"""Check the complete action lock first. The retrieval evaluation reads no later dialogue."""
from collections import Counter,defaultdict
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from . import act as a
from prefix import encoded

HERE,g,check=a.HERE,a.g,a.check
KEYS=("trials","exact","profiles","details","refused","empty","uncovered","omitted","surplus",
      "extra_select","unneeded_reads","early","oracle_covered","oracle_reads","explicit")
LINES=("anchor_4","air_4","pooled_4","retail","balanced_4","retail_equal_4","gate_air_4",
       "gate_retail","first","all","mentioned","mention_first","attribute","skip")


def metrics(decision,target,limit,direct,denied):
    selected,seen=set(decision.selected),set(decision.used)
    check(selected<=seen and len(seen)<=decision.limit<=limit and bool(target))
    available=max(target)<limit
    return Counter(trials=1,exact=int(selected==target),profiles=decision.profile,details=len(seen),
                   refused=int(denied),empty=int(not selected),
                   uncovered=int(not denied and not target<=seen),
                   omitted=int(target<=seen and not target<=selected),surplus=int(target<selected),
                   extra_select=len(selected-target),unneeded_reads=len(seen-target),
                   early=int(len(seen)<decision.limit),oracle_covered=int(available and not denied),
                   oracle_reads=(max(target)+1 if available and not denied else 0),explicit=int(direct))


def units(row):
    return 50*row["exact"]-row["details"]-row["profiles"]


def summary(row):
    tally={k:row[k] for k in KEYS}
    n=tally["trials"]
    check(n>0 and n==sum(row[k] for k in ("exact","refused","uncovered","omitted","surplus")))
    amount=units(tally)
    check(tally["oracle_covered"]>=tally["exact"])
    return dict(**tally,net=str(Q(amount,n*50)),
                before_profile=str(Q(amount+tally["profiles"],n*50)))


def paired(items):
    check(len(items)==6 and all(type(t)==int for t in items))
    observed=abs(sum(items))
    at_least=sum(abs(sum(a*b for a,b in zip(sign,items,strict=True)))>=observed
                 for sign in product((-1,1),repeat=len(items)))
    return dict(delta=str(Q(sum(items),50*12*6)),wins=sum(t>0 for t in items),
                ties=items.count(0),losses=sum(t<0 for t in items),extreme=at_least,flips=64)


COLUMNS=(*KEYS,"net","before_profile")
PAIR=("delta","wins","ties","losses","extreme","flips")


def pack(records,columns):
    return {arm:[data[k] for k in columns] for arm,data in records.items()}


def run(repo):
    start=a.tick()
    row,actions,env,_=a.run(repo)
    locked=(HERE/"actions.json").read_bytes()
    check(json.loads(encoded(row))==json.loads(locked))
    stamp=a.tick()
    # Only the official target set is needed now. No later teacher message is scored.
    _,_,truth,_=g.inventory(repo,env[1],scoring=True)
    cases=sorted(truth)
    summaries=defaultdict(Counter)
    paths=defaultdict(Counter)
    diagnostics=defaultdict(Counter)
    for event in actions:
        case=truth[event.case]
        check(case.owner==event.owner)
        for mode in a.MODES:
            direct=False
            if event.prefix:
                # Evaluate against an independent ordering in the scorer. No additional calls.
                text=event.prefix.text
                roster=env[1].users[event.owner].reservations
                explicit={k for k in roster if mode=="visible" and g.host.mentioned(text,k)}
                ids=sorted(roster,key=lambda z:(z not in explicit,g.root([g.SALT,z])))
                direct=bool(explicit)
                target={ids.index(k) for k in case.truth}
            else:
                target={256}
            for n in a.BUDGET:
                for arm in row["candidates"]:
                    raw=event.outputs[mode,n,arm]
                    values=metrics(raw,target,n,direct,event.prefix is None)
                    summaries[mode,n,arm].update(values)
                    paths[mode,n,arm,event.case].update(values)
                    if n==3 and arm in LINES:
                        diagnostics[mode,event.source,arm].update(values)
                        group="refused" if not event.prefix else "profile" if event.prefix.profile else "external"
                        diagnostics[mode,group,arm].update(values)
    reports={}
    for mode in a.MODES:
        full={}
        for n in a.BUDGET:
            totals={}
            for arm in row["candidates"]:
                val=summaries[mode,n,arm]
                check(val["trials"]==72 and all(paths[mode,n,arm,k]["trials"]==12 for k in cases))
                totals[arm]=summary(val)
            shifts={}
            for k in a.t.BUDGETS:
                key="anchor_"+str(k)
                for other in ("air_"+str(k),"pooled_"+str(k),"balanced_"+str(k),
                              "retail_equal_"+str(k),"retail","mention_first","gate_retail"):
                    raw=[units(paths[mode,n,key,case])-units(paths[mode,n,other,case]) for case in cases]
                    shifts[key+"/"+other]=paired(raw)
            full[n]=dict(totals=pack(totals,COLUMNS),comparison=pack(shifts,PAIR))
        details={f"{term}/{arm}":summary(val) for (z,term,arm),val in diagnostics.items() if z==mode}
        reports[mode]=dict(budgets=full,detail=pack(details,COLUMNS))
    primary=reports["visible"]["budgets"][3]["comparison"]["anchor_4/air_4"]
    return dict(source=sha256(locked).hexdigest(),primary=dict(zip(PAIR,primary,strict=True)),
                columns=COLUMNS,paired=PAIR,results=reports),dict(
        score=a.elapsed(stamp),total=a.elapsed(start))


if __name__=="__main__":
    report,timing=run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,indent=2,sort_keys=True),file=f)
    print(json.dumps(report,sort_keys=True,separators=(",",":")))
