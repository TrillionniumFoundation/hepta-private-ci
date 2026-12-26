"""An outcome-aware upper bound within the four registered prefix budgets."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from withheld_complete import solve

SOURCE = Path("cause_inputs_known.json")


def ceiling(uses,g,price):
    start = uses[0]
    step = next((i for i,x in enumerate(uses) if x!=start),None)
    upper = start*g
    if step is not None:
        upper += max(0,(1-2*start)*g-step*price)
    best = max(x*g-k*price for k,x in enumerate(uses))
    if upper!=best:
        raise ValueError("prefix optimum")
    return step,upper


def run():
    checked = 0
    for uses in product((0,1),repeat=4):
        for g in range(-1088,961):
            for price in (0,1,61,62,63,64,1088):
                ceiling(uses,g,price)
                checked += 1
    results = json.loads(Path("cause_value_known.json").read_bytes())
    if results["source"]!=sha256(SOURCE.read_bytes()).hexdigest():
        raise ValueError("outcomes")
    logs = []
    for k,item in enumerate(results["results"]):
        raw = Path(f"cause_agentd{k}.json").read_bytes()
        if sha256(raw).hexdigest()!=item["verification"]["sha256"]:
            raise ValueError("record")
        logs.append(json.loads(raw)["records"])
    rows = []
    for i,case in enumerate(json.loads(SOURCE.read_bytes())["cases"]):
        row = [x[i] for x in logs]
        longest = row[-1]
        y = tuple(int(g>0) for g in case["gains"])
        for k,record in enumerate(row):
            if record!=solve(y[:3+k]+y[6:]):
                raise ValueError("observed actions")
            end = 5+2*k
            if any(record[key][:end]!=longest[key][:end] for key in ("actions","scores")):
                raise ValueError("training prefix")
        uses = [item["recovered"][-1] for item in row]
        g = case["gains"][-1]
        step,upper = ceiling(uses,g,64)
        if upper!=max(item["values"][i] for item in results["results"]):
            raise ValueError("values")
        rows.append(dict(file=case["name"],uses=uses,g=g,first_flip=step,upper=upper,
                         benefit=upper-uses[0]*g))
    return dict(source=results["source"],checks=checked,rows=rows,
                total=sum(t["upper"] for t in rows),benefit=sum(t["benefit"] for t in rows))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
