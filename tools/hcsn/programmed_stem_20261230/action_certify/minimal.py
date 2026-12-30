"""Exhaustive audit of this finite, observed XCalc alphabet. No UI in this script."""
from pathlib import Path
from itertools import product,combinations
from collections import Counter
import json
HERE=Path(__file__).resolve().parent
R=json.loads((HERE/"ROLES.json").read_bytes())
P=R["profiles"]


def distance(a,b):
    if len(a)!=len(b):
        raise ValueError("length")
    return sum(x!=y for x,y in zip(a,b))


def separation(code):
    return min(distance(a,b) for a,b in combinations(code,2))


def audit():
    rows=json.loads((HERE/"SEARCH.json").read_bytes())["traces"]
    def code(word):
        return [rows[word.translate(str.maketrans("+-*",p))] for p in P]
    stats={}
    for n in range(1,5):
        counter=Counter(separation(code("".join(w))) for w in product("+-*",repeat=n))
        stats[n]=dict(count=sum(counter.values()),best=max(counter),hist=dict(counter))
    samples={}
    for name in ("short","long"):
        ref=R[name]
        word="".join(k for k in ref["word"] if k in "+-*")
        traces=code(word)
        if [r[4:-1:2] for r in traces]!=ref["code"]:
            raise ValueError("trace changed")
        corruption=errors=ambiguous=0
        for i,row in enumerate(traces):
            for j in range(len(row)):
                for rotated in set(x[j] for x in traces)-{row[j]}:
                    v=row[:j]+[rotated]+row[j+1:]
                    match=[k for k,t in enumerate(traces) if distance(v,t)<=ref["radius"]]
                    corruption+=1
                    errors+=int(match!=[i])
                    ambiguous+=int(len(match)==1 and match[0]!=i)
        samples[name]=dict(distance=separation(traces),controls=len(traces[0]),left_clicks=2*len(traces[0]),
                           tests=corruption,not_corrected=errors,wrong_identity=ambiguous)
    if stats[1]["best"]!=0 or max(r["best"] for r in stats.values())>=3 or samples["long"]["not_corrected"]:
        raise ValueError("claimed bound failed")
    return dict(fixed_digit_family=stats,samples=samples,failed_distance=separation(R["failed"]["code"]))


if __name__=="__main__":
    print(json.dumps(audit(),indent=2,sort_keys=True))
