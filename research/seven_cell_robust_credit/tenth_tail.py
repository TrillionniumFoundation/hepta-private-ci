"""Fixed root shifts. Check aggregate identities and a simultaneous mass envelope at one sample size."""
from fractions import Fraction as F
from hashlib import sha1
import json
from pathlib import Path
import sys

from scale_audit import check

ROOT = "research/wsp_continuation_20261226_29b5/root_terminal_32768/"
INDEX = Path(__file__).resolve().with_name("tenth_index.json")
LAWS = ("learned","independent")
ARMS = ("b17","ball_direct","ball_adam","full_mlp_adam")
N = 32768
R = F(1,25)
TAIL = F(1,20)


def read(root,name,index):
    path = ROOT+name+".public.json"
    raw = (root/path).read_bytes()
    header = b"blob "+str(len(raw)).encode()+b"\0"
    check(index["changed"][path]==dict(bytes=len(raw),blob=sha1(header+raw).hexdigest()))
    return json.loads(raw)


def audit(root):
    idx = json.loads(INDEX.read_bytes())
    check(idx["main"]=="48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf")
    stats,summary,review = [read(root,k,idx) for k in ("STATISTICS","ROOT_TERMINAL_SUMMARY",
                                              "independent_statistics_review/REVIEW")]
    check(summary["observed_worlds"]==dict(IID=0,OOD=N) and len(summary["rows"])==8)
    check(len(stats["coordinates"])==10 and stats["complete"] and stats["final_endpoint_only"])
    check(stats["production_eligible"] is False and not stats["auxiliary_compute_priced_in_original_J"])
    check(F(review["previous_ledger_upper"])+F(1,1000)==F(review["combined_ledger_upper"])<F(1,20))
    check(len(review["coordinate_summary"])==10)
    points = {}
    for rec,item in zip(stats["coordinates"],review["coordinate_summary"],strict=True):
        k = rec["law"],rec["coordinate"]
        check(k==(item["law"],item["coordinate"]) and k not in points)
        x = F(rec["empirical_mean"])
        check(rec["count"]==N and x==F(item["mean_exact"]))
        lo = F(rec["mixture_lower"])
        check(lo==F(item["evidence_lower"]) and rec["passed"]==item["passed"]==(lo>=10000))
        check(F(rec["target"])==(F(1,10) if k[1]=="tail" else F(1,10000)))
        points[k] = x,rec["passed"]
    out = {}
    for t in LAWS:
        old,ok = points[t,"tail"]
        check(ok and old==F(summary["tail"][t]["parent_OOD_root_tail_exact"]))
        child = {}
        for a in ARMS:
            value,yes = points[t,a]
            new = old-value/2
            sample, = [r for r in summary["rows"] if (r["law"],r["proposal"])==(t,a)]
            check(new==F(sample["candidate_OOD_root_tail_exact"]) and 0<=new<=1)
            check(value==F(sample["OOD_mean_delta_exact"])==F(sample["empirical_OOD_J_delta_exact"]))
            check(value/2==F(sample["empirical_equal_mixture_J_delta_exact"]))
            check(F(sample["calls_delta_exact"])==F(sample["empirical_OOD_and_equal_mixture_risk_delta_exact"])==0)
            check(yes==sample["conditional_model_quality_pass"]==(a!="b17"))
            child[a] = new
        out[t] = dict(parent=old,**child)
    empirical = min(min(v.values()) for v in out.values())
    lower = empirical-R
    sufficient = TAIL/lower
    check(sufficient<F(1,5))
    # Rational upper bound for ten times exp(-2 n R^2).
    x = 2*N*R*R
    top = term = F(1)
    for i in range(1,221):
        term *= x/i
        top += term
    check(F(10)/top<F(1,10**44))
    return dict(main=idx["main"],worlds=N,tail={t:{k:str(m) for k,m in v.items()} for t,v in out.items()},
                minimum=str(empirical),tolerance=str(R),lower=str(lower),sufficient_weight=str(sufficient),
                weight_up_1e9=-(-sufficient*10**9//1),units=10**9,coordinates=len(points),
                fixed_design_bound_below="1e-44",new_samples=0,registered=False,global_ledger_changed=False)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
