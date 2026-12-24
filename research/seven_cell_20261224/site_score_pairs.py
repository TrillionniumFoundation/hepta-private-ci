"""Separate read of the Site A outcome column, after freezing both studies."""
from collections import Counter
import json
from pathlib import Path
import sys

from room_data import check,digest,encode,Q
from room_forecast import ARMS
from room_score import score
from site_data import FRONTIER,HERE,label,raw,read,sensor
from site_pairs import ALL,FEE,select


def grade(archive,folder):
    model = read(HERE/"site_policy.json")
    meta = read(HERE/"site_forecasts.json")
    check(meta["policy"]==digest((HERE/"site_policy.json").read_bytes()),"policy")
    for f,h in meta["sources"].items():
        check(digest((HERE/f).read_bytes())==h,"sources")
    forecasts = {}
    for k in ALL:
        data = (folder/(k+".json")).read_bytes()
        check(digest(data)==meta["stream"][k]["digest"],"stream")
        forecasts[k] = json.loads(data)
    rows = [[*sensor(r),label(r)] for r in raw(archive)[FRONTIER:]]
    check(digest(encode([r[:2] for r in rows]))==meta["features"],"outcome join")
    initial = Counter(x for x,z,y in rows[::2])
    states = {i:dict(episodes=initial[i],loss={}) for i in range(8)}
    scores = {}
    for k,arr in forecasts.items():
        t,a = select(model,k)
        scores[k] = score(rows,arr,t,FEE,a)
        check(scores[k]["first"]+scores[k]["second"]==meta["stream"][k]["reads"],"read count")
        per = Counter()
        for j,((_,_,y),(p,buy,_,_)) in enumerate(zip(rows,arr,strict=True)):
            per[rows[j-j%2][0]] += (p-Q*y)**2+FEE*Q*buy
        check(sum(per.values())==scores[k]["cost_q44"],"billing")
        for i,item in states.items():
            item["loss"][k] = per[i]
    arms = (*ARMS,"pooled_first")
    best = min(arms,key=lambda k:scores[k]["cost_q44"])
    diff = sum(x[1]!=y[1] for x,y in zip(forecasts["combined"],forecasts["pooled_first"],strict=True))
    return dict(rows=len(rows),positive=sum(r[2] for r in rows),states=states,
                outcomes=digest(encode([r[2] for r in rows])),
                freeze=digest((HERE/"site_forecasts.json").read_bytes()),scores=scores,
                decision_differences_vs_pooled_first=diff,best_control=best,
                passed=bool(diff and scores["combined"]["cost_q44"]<scores[best]["cost_q44"]))


if __name__=="__main__":
    print(json.dumps(grade(sys.argv[1],Path(sys.argv[2])),sort_keys=True,indent=2))
