"""Construct a lower and a feasible upper solution on the same authorized scope graph."""
from pathlib import Path
from ..witness.check import check,LIMIT,read,args,timed,save,need
from ..witness.lower import SCALE
from .bounds import upper
from .choose import solve

HERE = Path(__file__).parent


def run(folder,model,repo):
    def empty():
        return [[0]*54 for _ in range(54)]
    low,high,calls = empty(),empty(),empty()
    def record(i,j,a,x,y,t):
        b = upper(x,y,t)
        need(0<=a<=b)
        low[i][j] += a
        high[i][j] += b
        calls[i][j] += 1
    w = check(folder,model,repo,record)
    need(w==read(HERE.parent/"witness"/"results.json"))
    d = read(HERE.parent/"directory"/"panel.json")["direct"]
    need(all(not v for k,v in d.items() if k.endswith("_multiple")))
    need(d["near_active"]==sum(map(sum,calls)) and d["similar_active"]==d["random_active"]==0)
    need(max(map(sum,calls))<=16)
    need(all(d[k+"_active"]==d[k+"_correct"] for k in ("registered","rewrite")))
    output = {}
    for which,symmetric in (("directed",False),("mutual",True)):
        bound = solve(low,LIMIT,symmetric)
        feasible = solve(high,LIMIT,symmetric)
        cut = feasible["cut"]
        kept = []
        for i,row in enumerate(calls):
            kept.append(sum(n for j,n in enumerate(row) if [i,j] not in cut and
                            (not symmetric or [j,i] not in cut)))
        output[which] = dict(required=bound,attainable=feasible,remaining=kept,
                             proved=bound["count"]==feasible["count"])
    edges = [dict(src=i,dst=j,uses=n,lower=low[i][j],upper=high[i][j])
             for i,r in enumerate(calls) for j,n in enumerate(r) if n]
    return dict(cases=edges,denominator=SCALE,cap=LIMIT,solutions=output,
                lower=sum(map(sum,low)),upper=sum(map(sum,high)),adoptions=0)


if __name__=="__main__":
    f,m,r,o = args()
    z,cost = timed(lambda:run(f,m,r))
    save(o/"results.json",z)
    save(o/"time.json",cost)
    for tag,q in z["solutions"].items():
        print(tag,q["required"]["count"],q["attainable"]["count"],sum(q["remaining"]))
