"""Rebuild the approved heads, then freeze every slot decision without target scoring."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from . import train as t
from prefix import encoded,task_root

g,a=t.g,t.a
HERE,check=t.HERE,t.check
BUDGET=(1,2,3)
MODES=("visible","masked")
RULES=("skip","first","all","mentioned","mention_first","attribute")
FILES=("lock.json","act.py","test_act.py","score.py","test_score.py")


def tick():
    return time.process_time_ns(),time.monotonic_ns()


def elapsed(now):
    cpu,wall=tick()
    return dict(cpu=cpu-now[0],wall=wall-now[1])


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def strategy(heads):
    methods=RULES+tuple(sorted(heads))+("gate_retail",)+tuple("gate_air_"+str(k) for k in t.BUDGETS)
    check(len(methods)==len(set(methods)))
    return methods


def predict(name,heads,tags,mentions,budget,take):
    if name=="skip":
        return ()
    if name in RULES:
        return a.run(name,tags,mentions,budget,take,{})
    if name.startswith("gate_") and any(mentions):
        return a.run("mentioned",tags,mentions,budget,take,{})
    model=heads[name.removeprefix("gate_")]
    return a.run("set_full",tags,mentions,budget,take,{a.MAIN:{"set":model}})


@dataclass(frozen=True)
class Outcome:
    selected:tuple
    used:tuple
    profile:int
    limit:int


def execute(env,owner,cut,masked,heads,arm,budget):
    if cut is None or arm=="skip":
        return Outcome((),(),0,0)
    session=g.Session(*env,owner,cut.text,masked)
    proposed=predict(arm,heads,g.tags(cut.text),session.mentions,budget,session.take)
    chosen,used=session.finish(proposed)
    check(len(used)<=budget)
    return Outcome(chosen,used,1,min(len(session.mentions),budget))


@dataclass(frozen=True)
class Decision:
    source:str
    case:str
    trial:int
    owner:str
    prefix:object
    outputs:dict


def run(repo):
    start=tick()
    files=identity()
    model,heads,env=t.build(repo)
    check(json.loads(encoded(model))==json.loads((HERE/"lock.json").read_bytes()))
    eps,_,test,allowed=g.inventory(repo,env[1])
    check(not any(case.truth for case in test.values()))
    methods=strategy(heads)
    checks={mode:{budget:{arm:sha256() for arm in methods} for budget in BUDGET} for mode in MODES}
    calls=Counter()
    context=Counter()
    decisions=[]
    before=sha256(env[1].model_dump_json().encode()).digest()
    build=elapsed(start)
    stamp=tick()
    for source in g.SOURCES:
        for ep in eps[source]:
            uid=task_root("airline",ep["task_id"])
            if uid not in test:
                continue
            owner=test[uid].owner
            check(owner not in allowed)
            cut,reason=g.cut(ep["messages"],owner)
            status=reason if cut is None else "profile" if cut.profile else "external"
            context[status]+=1
            outputs={}
            for mode in MODES:
                for n in BUDGET:
                    for arm in methods:
                        decision=execute(env,owner,cut,mode=="masked",heads,arm,n)
                        outputs[mode,n,arm]=decision
                        calls["profiles"]+=decision.profile
                        calls["details"]+=len(decision.used)
                        checks[mode][n][arm].update(encoded([len(decisions),decision.selected,decision.used,
                                                            decision.profile,decision.limit]))
            decisions.append(Decision(source,uid,ep["trial"],owner,cut,outputs))
    check(len(decisions)==72 and len({d.owner for d in decisions})==6)
    check(len(set((d.source,d.case,d.trial) for d in decisions))==72)
    check(before==sha256(env[1].model_dump_json().encode()).digest())
    frozen={k:{n:{arm:h.hexdigest() for arm,h in arms.items()} for n,arms in config.items()}
            for k,config in checks.items()}
    check(files==identity())
    row=dict(files=files,counts=calls,context=context,candidates=methods,actions=frozen,
             episodes=len(decisions),predictions=len(decisions)*len(MODES)*len(BUDGET)*len(methods))
    return row,decisions,env,dict(fit=build,decide=elapsed(stamp),total=elapsed(start))


if __name__=="__main__":
    row,_,_,timing=run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,indent=2,sort_keys=True),file=f)
    print(json.dumps(row,sort_keys=True,indent=2))
