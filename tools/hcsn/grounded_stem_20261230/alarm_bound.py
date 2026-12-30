"""Sharp empirical ceiling of any two-output-only action policy. No refitting at inference."""
from pathlib import Path
import json,itertools
HERE=Path(__file__).resolve().parent


def bound(t):
    score=0
    rule=0
    cells=[]
    for i,j in itertools.product(range(4),repeat=2):
        counts=[row[i][j] for row in t]
        n=sum(counts)
        # No requirement to keep an expert answer. The synthesized answer may be any of the four.
        u=[7*counts[k]-6*n for k in range(3)]+[0]
        score+=max(u)
        rule+=u[i]
        if n:
            cells.append([i,j,n,u[i],max(u),u.index(max(u))])
    return dict(oracle=score,rule=rule,headroom=score-rule,cells=cells)


def run():
    old=json.loads((HERE/"alarm_results.json").read_bytes())
    post=json.loads((HERE/"alarm_post.json").read_bytes())
    out={}
    for k,raw in post.items():
        ref=old["panels"][k]["all"]["scores"]
        t=raw["tensor"]
        if any(type(v)!=int or v<0 for plane in t for row in plane for v in row):
            raise ValueError("invalid count")
        for y,i in itertools.product(range(4),repeat=2):
            if sum(t[y][i])!=ref["rules"]["table"][y][i] or sum(row[i] for row in t[y])!=ref["guard_main"]["table"][y][i]:
                raise ValueError("marginal")
        if sum(int(k)*v for k,v in raw["histogram"].items())!=ref["guard_main"]["utility"]-ref["rules"]["utility"]:
            raise ValueError("utility")
        result=bound(t)
        if result["rule"]!=ref["rules"]["utility"]:
            raise ValueError("rule baseline")
        out[k]=result
    return out


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
