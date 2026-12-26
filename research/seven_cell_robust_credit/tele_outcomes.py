"""Paired sensitivity by independent input block and action mapping, without IID assumptions."""
from pathlib import Path
import json
import sys

from sense_prepare import HERE,check,digest


def audit(file):
    rows = json.loads(file.read_bytes())["items"]
    check([(v[0],v[1]) for v in rows]==[(i,j) for i in range(6) for j in range(8)],"cross")
    def reduce(keep):
        selected = [v[6:] for v in rows if keep(*v[:2])]
        scores = [sum(column) for column in zip(*selected,strict=True)]
        return dict(n=len(selected),deltas=scores,all_uses=sum(scores))
    blocks = [reduce(lambda g,m:g==i) for i in range(6)]
    arms = [reduce(lambda g,m:m==j) for j in range(8)]
    leaves = [reduce(lambda g,m:g!=i) for i in range(6)]
    remain = [reduce(lambda g,m:g!=i and g!=j) for i in range(6) for j in range(i+1,6)]
    exact = reduce(lambda g,m:m<6)
    return dict(code=digest(HERE/"tele_outcomes.py"),source=digest(file),blocks=blocks,arms=arms,
                leave_one=leaves,leave_two_min=min(x["all_uses"] for x in remain),
                matched_orders=exact,all=reduce(lambda g,m:True))


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
