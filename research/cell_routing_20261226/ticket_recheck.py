"""Separate rollout diagnostics for the exact newly requested closing subtask."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

from ticket_env import Session, scenario, need, body, runtime, CREATE, STOP
from ticket_run import complete, PANELS, train

HERE = Path(__file__).resolve().parent


def trace(api,panel,choose):
    output = Counter()
    records = sha256()
    for i in range(256):
        case = scenario(panel,i)
        s = Session(api,case)
        prior = {r["title"] for r in case.start["ticket_queue"]}
        required = {j for j,g in enumerate(case.requests) if g.state=="Closed" and g.title not in prior}
        issued = set()
        for _ in range(3+8*len(case.requests)):
            options = s.view.candidates()
            chosen = options[choose(s.view.features(options))]
            if chosen.op==CREATE:
                issued.add(chosen.pos)
            s.apply(chosen)
            if chosen.op==STOP:
                break
        m = s.evaluate()
        records.update(body([s.actions,complete(m)]))
        output["tasks"] += 1
        output["complete"] += m["success"]
        if required:
            output["requires"] += 1
            output["attempt_any"] += bool(issued&required)
            output["attempt_all"] += required.issubset(issued)
            output["ended_without"] += s.stopped and bool(required-issued)
    return dict(output),records.hexdigest()


def run(api):
    locked,functions,_ = train(api)
    need(locked==json.loads((HERE/"ticket_models.json").read_bytes()),"locked")
    result = {}
    for p in PANELS:
        expected = json.loads((HERE/f"ticket_{p}.json").read_bytes())["students"]
        result[p] = {}
        for name in ("64_pair","64_vote","64_bp541","64_bp542","64_bp543","64_point"):
            counts,check = trace(api,p,functions[name])
            need(check==expected[name]["trace"],"same execution")
            result[p][name] = counts
    return result


if __name__=="__main__":
    print(body(run(runtime(sys.argv[1]))).decode())
