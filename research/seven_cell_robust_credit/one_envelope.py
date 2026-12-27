"""Finite tape only. Extend the abstention comparison to an interval of mixing weights."""
from fractions import Fraction as F
import json
from pathlib import Path

from scale_audit import check

S = 10**15
U = 10**12
HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def bounds():
    episode,ablate = read("one_summary"),read("one_ablation")
    check(ablate["arms"]==["unmixed","interval"])
    check(all(ablate[k]==episode[k] for k in ("pairs","signatures","raw_digest","grid","delta_labels")))
    check(episode["pairs"]==262144 and len(episode["groups"])==6 and
          episode["delta_labels"]==["mean","risk_reduction","calls_reduction","J"])
    out = {}
    for name,row in episode["groups"].items():
        item = ablate["groups"][name]
        check(item["child"]==row["child"] and item["group"]==row["group"])
        check(item["rows"]["equal_calls"]==item["group"])
        def box(rec):
            lo,hi = [[F(t,S) for t in rec[k+"_1e15"]] for k in ("lo","hi")]
            check(len(lo)==len(hi)==4 and all(0<=y-x<=F(1,S) for x,y in zip(lo,hi)))
            check(rec["empirical"]==(min(lo)>=0 and lo[-1]>0))
            return lo,hi
        low,high = box(row)
        a,b = box(item)
        check(min(low)>0 and b[0]<0 and a[1]>0 and a[2]==b[2]==0 and a[3]>0)
        # Parent-relative mean is affine, root p0=(1 + gain / cost)/8.
        root = [(1+low[0]/-a[0])/8,(1+high[0]/-b[0])/8]
        # Relative to the same network, mean+beta*risk is positive above break-even.
        beta = [-b[0]/b[1],-a[0]/a[1]]
        check(0<beta[0]<=beta[1]<F(1,4))
        check(F(1,4)<root[0]<=root[1])
        def cover(pair):
            x,y = pair
            return [x*U//1,-(-y*U//1)]
        # At p=1/4 the change from the registered mixture is at least
        # the change from the no-abstention policy at p=1/8 for risk and J.
        quarter = [low[i]+a[i] for i in range(4)]
        check(min(quarter)>0)
        out[name] = dict(zero_mean=cover(root),risk_price=cover(beta),
                         quarter_lower=[q*U//1 for q in quarter],
                         all_interval_J_over_unmixed=a[3]*U//1)
    def extremum(field,op):
        return [op(entry[field][i] for entry in out.values()) for i in range(2)]
    edge = extremum("zero_mean",min)
    check(edge[1]<U)
    return dict(units=U,registered=False,additional_worlds=0,groups=out,
                max_price_threshold=extremum("risk_price",max),common_root=edge,
                arm_labels=episode["delta_labels"],raw_digest=episode["raw_digest"])


if __name__=="__main__":
    print(json.dumps(bounds(),sort_keys=True,indent=2))
