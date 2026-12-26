"""Open frozen trees in a new process. Only numeric, unlabeled task inputs enter prediction."""
from collections import Counter
import json
from pathlib import Path
import sys

from context_fit import Context
from set_value_cases import PLAN
from set_value_fit import inputs,linear,posterior
from set_value_math import D,MASS,direct,exhaustive,solve
from set_value_native import Native
from sense_prepare import HERE,check,digest,dump,pin,put

METHODS = ("joint","majority","mode","nonempty","single","direct","linear","old","top","empty")


def read(name):
    return json.loads((HERE/name).read_bytes())


def fitted(path):
    record = read("set_value_fit.json")
    check(record["model"]==digest(path) and record["training"]==digest(HERE/"set_value_input_A.json")
          and record["plan"]==PLAN and record["code"]==digest(HERE/"set_value_fit.py"),"frozen learner")
    data = json.loads(path.read_bytes())
    check(len(data["forest"])==96 and len(data["labels"])==380 and
          pin(dump(data["forest"]))==record["topology"],"cold reload")
    return data


def installed(phase):
    if phase=="B":
        return None
    check(phase in ("C","S"),"held stage")
    b = read("set_value_B.json")
    check(b["phase"]=="B" and b["forecast"]==digest(HERE/"set_value_forecast_B.json") and
          b["model"]==digest(HERE/"set_value_fit.json") and b["stage_code"]==digest(HERE/"set_value_score.py"),
          "previous trial")
    return "joint" if b["adopt"] else "majority"


def forecast(model,packet,api,reference,prior,totals):
    x,votes = packet
    n = sum(v>=0 for v in votes)
    check(min(votes[:n],default=0)>=0 and max(votes[n:],default=-1)==-1,"visibility")
    info = posterior(model,x)
    law = info["law"]
    report = solve(law,n,api)
    decision,masks,scores = report
    shortfall = exhaustive(law,n,report)
    totals.update(checked=1,subsets=1<<n,active=n,filter=12,
                  visits=len(info["leaves"]),support=len(law),rounding_loss=int(shortfall>0))
    decision.update(direct=sum(int(w>0.5)<<k for k,w in enumerate(info["means"][:n])),
          linear=sum(bit<<k for k,bit in enumerate(linear(model,x)[:n])),
          old=reference.predict(prior["heads"],0,votes) if n else 0,top=int(n>0),empty=0)
    check(tuple(decision)==METHODS and all(0<=act<1<<n for act in decision.values()),"valid output")
    expected = [direct(y,law)[0] for y in decision.values()]
    check(expected[0]==max(scores)==max(expected),"conditional value")
    return dict(choices=decision,empty=law.get(0,0),expected=expected,loss=shortfall,
                leaves=pin(dump(info["leaves"])),posterior=pin(dump(law)))


def run(phase,packet,weights,kernel,shared,dest):
    model = fitted(weights)
    chosen = installed(phase)
    data,_ = inputs(packet,phase)
    prior = read("context_fit.json")
    check(digest(HERE/"context_fit.json")=="59550c112b69566118fea43a4c44086418a4d5fc2546e48ed2cfe27af572dd14",
          "old control")
    api = Native(kernel)
    reference = Context(shared)
    try:
        counts = Counter()
        output = [forecast(model,row,api,reference,prior["decisions"],counts) for row in data["inputs"]]
        if chosen is not None:
            for item in output:
                item["used"] = item["choices"][chosen]
        raw = dump(output)
        put(dest,raw)
        visits = Counter()
        for item in output:
            visits.update({k:int(a!=item["choices"]["joint"]) for k,a in item["choices"].items()})
        return dict(phase=phase,output=pin(raw),plan=PLAN,method=chosen,n=len(output),
             forecast=pin(dump([r["expected"] for r in output])),checks=counts,decision_calls=api.calls,
             old_calls=reference.work,max_shortfall=max(r["loss"] for r in output),units=MASS,
             model=digest(HERE/"set_value_fit.json"),tasks=digest(HERE/f"set_value_input_{phase}.json"),
             prior=None if phase=="B" else digest(HERE/"set_value_B.json"),
             disagreements=visits,scale=MASS*D,code={k:digest(HERE/k) for k in ("set_value_predict.py",
               "set_value_native.py","set_value_math.py","set_value_fit.py","set_value_cases.py",
               "set_value_kernel.json","context_fit.py","context_fit.json")})
    finally:
        api.close()
        reference.close()


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
