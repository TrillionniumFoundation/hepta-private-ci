"""Score actual terminal conditions on larger unseen combinations after the fit lock."""
from dataclasses import dataclass
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

from ...data import require
from .simulator import HERE,Local
from .fit import HEALTHY,SUBSETS,LIMITS,prepare,emit

CORE = ("net","stump","near","fixed","hand")


@dataclass(frozen=True)
class Counter:
    passed: bool
    diagnostics: int
    requests: int
    checks: int
    dropped: int
    harm: int


def run(initial,model,cap=15,drop=False,retry=False):
    require(6<=cap<=15,"online budget")
    user = initial.copy()
    asked = checks = requests = dropped = 0
    for _ in range(1+int(retry)):
        # The policy is a pure function of the eight replies or the empty view.
        view = user.read() if model.needs_answers else None
        read_cost = 5 if model.needs_answers else 0
        asked += read_cost
        selected = SUBSETS[model.choose(view)]
        for j in selected[:cap-read_cost-1]:
            requests += 1
            if drop and requests==1:
                dropped += 1
            else:
                user.request(j)
        checks += 1
        reported = user.available()
        if reported:
            break
    outcome = user.terminal()
    require(outcome==reported,"response vs terminal assertion")
    require(asked+requests+checks<=checks*cap,"request cap")
    # Offline audit is isolated from the actual policy and scored device.
    before = initial.copy().read()
    after = user.copy().read()
    harm = sum(a==healthy and b!=healthy for a,b,healthy in zip(before,after,HEALTHY))
    return Counter(outcome,asked,requests,checks,dropped,harm)


def pair(first,second):
    require(len(first)==len(second),"paired tasks")
    return dict(both=sum(a.passed and b.passed for a,b in zip(first,second)),
                first_only=sum(a.passed and not b.passed for a,b in zip(first,second)),
                second_only=sum(not a.passed and b.passed for a,b in zip(first,second)),
                neither=sum(not a.passed and not b.passed for a,b in zip(first,second)))


def summarize(rows):
    n = len(rows)
    fields = ("diagnostics","requests","checks")
    totals = {k:sum(getattr(r,k) for r in rows) for k in fields}
    passed = sum(r.passed for r in rows)
    cost = sum(totals.values())
    return dict(total=n,passed=passed,rate=passed/n,harm=sum(r.harm for r in rows),
                worsened=sum(r.harm>0 for r in rows),dropped=sum(r.dropped for r in rows),
                calls=cost,mean_calls=cost/n,mean={k:v/n for k,v in totals.items()},**totals)


def main_results(data):
    score = {k:summarize(v) for k,v in data.items()}
    pairs = {k:pair(data["net"],v) for k,v in data.items() if k!="net"}
    priors = {}
    for cap in LIMITS:
        reference = data["both"+str(cap)]
        priors[str(cap)] = {key:pair(reference,data[key+str(cap)])
                            for key in ("gpt","claude","uniform")}
    return dict(models=score,net_vs=pairs,both_vs=priors)


def study(repo):
    report,times,(library,cases,policies) = prepare(repo)
    require(report==json.loads((HERE/"lock.json").read_text()),"training summary mismatch")
    start = clock()
    groups = {k:[Local(library,c) for c in records] for k,records in cases.items()}
    users = groups["four"]+groups["many"]
    n = len(groups["four"])
    require(len(users)==161 and n==69,"holdout")
    times["init_ns"] = clock()-start
    start = clock()
    data = {k:[run(u,p) for u in users] for k,p in policies.items()}
    main = dict(all=main_results(data),
                four=main_results({k:v[:n] for k,v in data.items()}),
                many=main_results({k:v[n:] for k,v in data.items()}))
    times["main_ns"] = clock()-start
    start = clock()
    curves = {}
    for name in CORE:
        curves[name] = {}
        for budget in range(6,16):
            rows = [run(u,policies[name],cap=budget) for u in users]
            if budget==15:
                require(rows==data[name],"budget replay")
            curves[name][str(budget)] = summarize(rows)
    times["curves_ns"] = clock()-start
    start = clock()
    stresses = {}
    for name in CORE:
        once = [run(u,policies[name],drop=True) for u in users]
        twice = [run(u,policies[name],drop=True,retry=True) for u in users]
        a,b = summarize(once),summarize(twice)
        stresses[name] = dict(once=a,twice=b,twice_vs_once=pair(twice,once),
                              extra=b["calls"]-a["calls"],gain=b["passed"]-a["passed"])
    times["stress_ns"] = clock()-start
    scores = main["all"]["models"]
    net = all(scores["net"]["passed"]>scores[k]["passed"] for k in ("hand","stump"))
    blend = all(v["first_only"]>v["second_only"]
                for items in main["all"]["both_vs"].values() for v in items.values())
    return dict(main=main,curves=curves,drop_first=stresses,
                net_superior=net,blend_superior=blend),times


if __name__=="__main__":
    data,times = study(Path(sys.argv[1]))
    print(json.dumps(times,sort_keys=True,indent=2),file=sys.stderr)
    emit(data)
