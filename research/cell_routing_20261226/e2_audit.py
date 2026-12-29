"""Read back the six matched readout comparisons without torch or the data set."""
from hashlib import sha256
from math import isclose, isfinite
import json
from pathlib import Path
from statistics import median
import sys


def need(ok):
    if not ok:
        raise ValueError("inconsistent E2 report")


def check(data):
    need(data["fixed_paths"]==21 and data["width"]==6 and data["step"]==.02)
    need(data["l2"]==.001 and data["tolerance"]==2e-6)
    need(data["active"] is False and data["test_used"] is False)
    need([s["seed"] for s in data["seeds"]]==[2801,2802,2803])
    need(data["archive"]["counts"]==[64,32] and data["archive"]["ids"]==
         "9512e99e3133f745fb438ab843266eafd105758a41dd8c9bee515425a252a6f3")
    rows = []
    for seed in data["seeds"]:
        cost = seed["prepared_ns"]
        need(type(cost) is int and cost>0 and seed["hidden_invariant"] is True)
        need([r["eta"] for r in seed["records"]]==[0,1])
        for item in seed["records"]:
            m = item["methods"]
            need(set(m)=={"initial","zero","direct","lbfgs","adam"})
            for name,y in m.items():
                v = y["evaluation"]
                a = y["train_audit"]
                need(sum(v["counts"])==128 and all(type(x) is int and x>=0 for x in v["counts"]))
                need(all(isfinite(v[k]) and v[k]>=0 for k in ("greedy_cost","root_loss")))
                need(0<=a["value_error"]<1e-10 and 0<=a["grad_error"]<1e-10)
                if name in ("initial","zero"):
                    continue
                r = y["runs"]
                need(len(r)==3 and y["median_ns"]==median(t["ns"] for t in r))
                for run in r:
                    need(type(run["ns"]) is int and run["ns"]>0)
                    need(all(isfinite(run[k]) and run[k]>=0 for k in ("objective","gradient")))
                    need({k:q for k,q in run.items() if k!="ns"}==
                         {k:q for k,q in r[0].items() if k!="ns"})
                    need(isclose(a["autograd_norm"],run["gradient"],abs_tol=1e-10))
                    need((run["status"]=="precision")==(run["gradient"]<=data["tolerance"]))
                    need(isclose(run["suboptimality_upper"],run["gradient"]**2/(2*data["l2"])))
            d,l,b = (m[v]["runs"][0] for v in ("direct","lbfgs","adam"))
            need(d["status"]==l["status"]=="precision")
            need(b["status"]=="budget" and b["updates"]==1024)
            need((item["eta"]==0)==(d["updates"]==1))
            need((item["eta"]==0)==(d["mean_solution_gradient"]<=data["tolerance"]))
            # Compare with both one-sided error certificates, allowing roundoff.
            need(-l["suboptimality_upper"]-1e-12<=d["objective"]-l["objective"]
                 <=d["suboptimality_upper"]+1e-12)
            dt,lt = m["direct"]["median_ns"],m["lbfgs"]["median_ns"]
            rows.append(dict(seed=seed["seed"],eta=item["eta"],speed=lt/dt,
                             with_cache=(lt+cost)/(dt+cost),steps=d["updates"],
                             objectives=abs(d["objective"]-l["objective"]),
                             greedy=abs(m["direct"]["evaluation"]["greedy_cost"]-
                                        m["lbfgs"]["evaluation"]["greedy_cost"])))
    return rows


if __name__=="__main__":
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name("e2_solve.json")
    buf = path.read_bytes()
    if len(sys.argv)==1:
        need(sha256(buf).hexdigest()=="e61404d119af67fe292829025c39285a7e837a5f4ba5233630a576eb8b668a8a")
    print(json.dumps(check(json.loads(buf)),allow_nan=False,sort_keys=True))
