"""Separate total savings, hit count, unbalanced baselines and strict wins."""
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def require(ok):
    if not ok:
        raise ValueError("allocation record")


def review():
    groups = []
    evidence = sha256()
    for w in range(3):
        raw = (ROOT/f"memory_allocation{w}.json").read_bytes()
        evidence.update(raw)
        data = json.loads(raw)
        prior = json.loads((ROOT/f"retention_results{w}.json").read_bytes())
        require(data["wave"]==w and len(data["results"])==10)
        for t,record in zip(data["results"],prior["groups"],strict=True):
            for k in set(t)&set(record):
                require(t[k]==[record[k][v] for v in ("loss","hits","reads")])
            require(len(set(z[2] for z in t.values()))==1)
            groups.append(t)
    result = {}
    for key in sorted(groups[0]):
        change = [v[key][0]-v["slow"][0] for v in groups]
        hit = sum(v[key][1]-v["slow"][1] for v in groups)
        result[key] = dict(loss=sum(change),hits=hit,wins=sum(v<0 for v in change),
                           waves=[sum(change[k:k+10]) for k in (0,10,20)])
    subsets = {}
    for family in ("cycle","block","spoke"):
        items = [result[family+str(j)] for j in range(6)]
        subsets[family] = dict(loss_sum=sum(t["loss"] for t in items),
                               wins=sum(t["loss"]<0 for t in items),
                               joint=sum(t["loss"]<0 and t["hits"]>=0 for t in items))
    return dict(difference_to_slow=result,rotations=subsets,tape=evidence.hexdigest())


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
