"""Cross-budget invariants for the full product of all eight binary labels."""
from collections import Counter
from itertools import product
import json
from pathlib import Path

from withheld_complete import sequence,verify


def run():
    stats = json.loads(Path("withheld_full.json").read_bytes())
    tables = []
    total,history = Counter(),Counter()
    prefix = 0
    for k in ("0","1","2","3","limits"):
        raw = Path("withheld_grid"+("" if k=="0" else k)+".json").read_bytes()
        y = list(map(tuple,sequence(k)))
        if stats[k]!=verify(raw,y):
            raise ValueError("receipt")
        cases = dict(zip(y,json.loads(raw)["records"],strict=True))
        if k=="limits":
            for label,row in cases.items():
                if row!=tables[len(label)-5][label]:
                    raise ValueError("threshold replicate")
            continue
        total.update(stats[k]["totals"])
        history.update(stats[k]["history"])
        tables.append(cases)
    changes = Counter()
    for y in product(range(2),repeat=8):
        full = tables[3][y]
        for k in range(3):
            index = y[:3+k]+y[6:]
            item = tables[k][index]
            if item["rounds"][0]!=full["rounds"][0]:
                raise ValueError("first round")
            end = 5+2*k
            if any(item[key][:end]!=full[key][:end] for key in ("actions","scores")):
                raise ValueError("training")
            prefix += 1
        actions = tuple(t[y[:3+k]+y[6:]]["recovered"][1] for k,t in enumerate(tables))
        changes["".join(map(str,actions))] += 1
    return dict(totals=total,history=history,common_prefixes=prefix,actions_by_budget=changes,
                same_prefixes=sum(stats[str(k)]["comparisons"] for k in range(4)))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
