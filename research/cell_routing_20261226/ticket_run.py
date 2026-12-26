"""Recreate the same training models before generating closed-loop test cases."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns as cpu

from ticket_env import body, need, play, runtime, scenario
from ticket_fit import SHOTS, demonstrate, parameters, policies

HERE = Path(__file__).resolve().parent
FIELDS = ("tasks","success","match","stopped","steps","calls","attempts","writes",
          "transient","errors","no_change","duplicate","bad_close","outside")
PANELS = ("id","short","long","retry")


def complete(metrics):
    return [int(metrics[k]) for k in FIELDS]


def bits(values):
    return format(sum(int(v)<<i for i,v in enumerate(values)),f"0{(len(values)+3)//4}x")


def outcome(api,cases,choose,refs):
    history = sha256()
    counts = Counter()
    perfect,stuck = [],[]
    for case in cases:
        result,actions,_ = play(api,case,choose)
        history.update(body([actions,complete(result)]))
        counts.update(result)
        perfect.append(result["success"])
        stuck.append(not result["stopped"])
    hits = [int(choose(x)==a) for trace in refs for x,a in trace]
    return dict(score=complete(counts),success=bits(perfect),timeouts=bits(stuck),
                trace=history.hexdigest(),imitation=sum(hits),decisions=len(hits))


def reference(api,cases):
    counts = Counter()
    history = sha256()
    refs = []
    for case in cases:
        result,actions,trace = play(api,case)
        refs.append(trace)
        counts.update(result)
        history.update(body([actions,complete(result)]))
    return dict(score=complete(counts),trace=history.hexdigest()),refs


def evaluate(api,models,panel):
    need(panel=="dev" or panel in PANELS,"panel")
    cases = [scenario(panel,j) for j in range(128 if panel=="dev" else 256)]
    names = [case.public_key() for case in cases]
    need(len(set(names))==len(cases),"distinct")
    teacher,refs = reference(api,cases)
    records = {}
    for name,choose in models.items():
        records[name] = outcome(api,cases,choose,refs)
    need(all(row["score"][FIELDS.index("outside")]==0 for row in records.values()),"write boundary")
    return dict(inputs=sha256(body(names)).hexdigest(),fields=list(FIELDS),teacher=teacher,students=records)


def train(api,reverse=False):
    start = cpu()
    train_rows = demonstrate(api)
    times = dict(demonstrate=cpu()-start)
    locked,all_models = {},{}
    for n in (reversed(SHOTS) if reverse else SHOTS):
        fitted,masks,parameters_only,used = parameters(train_rows,n)
        locked[str(n)] = parameters_only
        times[str(n)] = used
        arms = policies(fitted,masks,n==64)
        for k,method in arms.items():
            all_models[f"{n}_{k}"] = method
    return locked,all_models,times


def main(module,dest,panel,reverse=False):
    api = runtime(module)
    dest.mkdir(mode=0o700)
    locked,models,times = train(api,reverse)
    if panel!="dev":
        pinned = json.loads((HERE/"ticket_models.json").read_bytes())
        need(pinned==locked,"same training")
    (dest/"ticket_models.json").write_bytes(body(locked)+b"\n")
    t = cpu()
    result = evaluate(api,models,panel)
    times["rollouts"] = cpu()-t
    (dest/f"ticket_{panel}.json").write_bytes(body(result)+b"\n")
    (dest/f"time_{panel}.json").write_bytes(body(times)+b"\n")
    for k,v in result["students"].items():
        if "_part" not in k:
            print(k,v["score"][1:4],v["imitation"],v["decisions"])


if __name__=="__main__":
    main(sys.argv[1],Path(sys.argv[2]),sys.argv[3],sys.argv[4:]==["reverse"])
