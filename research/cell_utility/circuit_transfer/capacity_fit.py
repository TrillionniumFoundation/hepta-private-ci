"""Seal quota allocations. The only deployment statistic passed in is the demand."""
import json
import sys
from verified_graph import validate
from hub_fit import transfers
from capacity_problem import Problem,demand,HUB


def fit(training,idx,sizes):
    p = Problem(training,idx,sizes)
    return dict(groups=[[i,b,sizes[i,b]] for i,b in p.keys],scale=p.scale,
                risk=p.fit(),mean=p.fit(risk=False),free=p.fit(capped=False),
                two=p.fit(choices=HUB))


def run(root):
    _,panels = validate(root)
    return {k:fit(p,idx,demand(t,held)) for k,p,idx,t,held in transfers(panels)}


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),separators=(",",":"),sort_keys=True))
