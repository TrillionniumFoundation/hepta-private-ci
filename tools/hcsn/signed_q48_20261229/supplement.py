"""Separate decimal reference for secondary times. No use of sampled paths."""
import random,json
from .native import load
from .contrast import reference


def supplemental():
    s=load()
    r=s["rates"]
    change=[y-x for x,y in zip(s["rows"][0],s["rows"][-1])]
    rng=random.Random(2026122952)
    times=[2.**rng.uniform(-44.,44.) for _ in range(48)]
    return [dict(dt=t,decimal=str(reference(r,change,t,75))) for t in times]


if __name__=="__main__":
    print(json.dumps(supplemental(),indent=2))
