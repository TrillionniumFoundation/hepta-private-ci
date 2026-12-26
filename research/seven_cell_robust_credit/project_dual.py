"""Independent, per-input price bound without the vote encoder or threshold search."""
from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path
import sys

from project_cases import item,load
from sense_prepare import HERE,check,digest


def verify(root):
    tasks,parts = load(root,"telecom")
    groups = defaultdict(list)
    raw = defaultdict(set)
    for k in parts["C"]:
        words,grams,gold = item(tasks[k])
        x = frozenset(words),frozenset(grams)
        raw[x].add(tasks[k]["user_scenario"]["instructions"]["reason_for_call"])
        groups[x].append(gold)
    check(len(groups)==3 and all(len(v)==1 for v in raw.values()),"same raw reasons")
    price = 3332
    details = []
    for goals in groups.values():
        tools = set.union(*goals)
        values = []
        for number in range(len(tools)+1):
            for q in combinations(sorted(tools),number):
                prediction = set(q)
                hits = sum(prediction==row for row in goals)
                total = 0
                for row in goals:
                    d = len(row)+number
                    total += 10000-(10000*len(row^prediction)+d-1)//d if d else 10000
                values.append(hits*price+total)
        details.append([len(goals),len(values),max(values)])
    nearest = json.loads((HERE/"project_C.json").read_bytes())["groups"]["telecom"]["used"]["nearest"]
    h,f = nearest["exact"]//16,nearest["sum"]//16
    certificate = sum(row[2] for row in details)
    check(nearest["n"]==len(parts["C"])*16 and (16*h,16*f)==(nearest["exact"],nearest["sum"]),
          "nearest")
    check(f+price*h==certificate,"attainment")
    return dict(cases=len(parts["C"]),groups=sorted(details),price=price,limit=certificate,
                raw_reasons=sum(map(len,raw.values())),floor=h,bound=f,code={name:digest(HERE/name)
                for name in ("project_cases.py","project_dual.py","gepa_cases.py","project_C.json")})


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
