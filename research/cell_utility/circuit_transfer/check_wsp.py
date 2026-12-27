"""Independent rational readback of the public nine-arm tables, no model replay."""
from fractions import Fraction as Q
from hashlib import sha1
from pathlib import Path
import itertools
import json
import sys


def check(ok):
    if not ok:
        raise ValueError("inconsistent public table")


def files(root):
    pins = json.loads(Path(__file__).with_name("wsp_inputs.json").read_bytes())
    for name,h in pins["files"]:
        raw = (root/name).read_bytes()
        check(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==h)
        yield json.loads(raw)


def check_all(stats,binding,summary,run,soft):
    check(stats["binding"]==binding)
    check(stats["pairs"]==binding["expected_pairs"]==512)
    check(stats["interval_coordinates"]==binding["family_size"]==109080)
    count = run["counts"]
    n = [v for k,v in count.items() if k.endswith("_full_Actor_predict_returns")]
    check(len(n)==9 and sum(n)==summary["original_experiment"]["Actor_calls"]==68515)
    check(run["complete_conditional_PMFs"]==summary["original_experiment"]["PMFs"]==1024*9*2)
    group = binding["groups"]
    arms = sorted({a for _,x,y in group for a in (x,y)})
    laws = ("learned","independent")
    check(len(arms)==9 and len(group)==72)
    check({(law,*sorted((a,b))) for law,a,b in group}==
          {(law,a,b) for law in laws for a,b in itertools.combinations(arms,2)})
    pending = {(law,x,y,c) for law,x,y in group for c in ("iid","ood","pooled")}
    bounds = {k:[] for k in ("mean","risk","calls","J")}
    hits = 0
    for r in stats["summaries"]:
        item = tuple(r[k] for k in ("law","candidate","parent","cohort"))
        check(item in pending and r["independent_observations"]==512)
        pending.remove(item)
        t = {k:Q(v) for k,v in r["lower_bounds"].items()}
        check(t.keys()==bounds.keys())
        for k,v in t.items():
            bounds[k].append(v)
        ok = min(t["mean"],t["risk"],t["calls"])>=0 and t["J"]>0
        check(ok==r["finite_sample_inequalities_pass"])
        hits += int(ok)
    check(not pending and hits==len(summary["passing_groups"]))
    best = {k:{"maximum":str(max(v)),"nonnegative":sum(a>=0 for a in v)} for k,v in bounds.items()}
    rows = {(r["law"],r["label"]):r for r in summary["all_pooled_arms"]}
    check(len(rows)==len(summary["all_pooled_arms"])==18)
    pooled = {}
    for law in laws:
        def interval(a,k):
            r = rows[law,a]
            check(r["cohort"]=="pooled" and r["worlds"]==1024)
            lo,hi = map(Q,r[k])
            check(lo<=hi)
            return lo,hi
        options = {}
        for a in arms:
            if a=="e6":
                continue
            diff = {}
            for k in bounds:
                u,v = interval(a,k)
                w,x = interval("e6",k)
                lo,hi = u-x,v-w
                if k in ("risk","calls"):
                    lo,hi = -hi,-lo
                diff[k] = [float(lo),float(hi),int(lo>0)-int(hi<0)]
            options[a] = diff
        pooled[law] = options
    cert = soft["methods"]["direct_ball"]
    gap = Q(cert["global_unit_ball_primal_upper_exact"])-Q(cert["global_unit_ball_dual_lower_exact"])
    check(0<=gap==Q(cert["global_suboptimality_upper_exact"])<Q("5.52e-16"))
    return dict(population_groups=len(stats["summaries"]),passing=hits,best=best,
                forward_calls=sum(n),complete_distributions=run["complete_conditional_PMFs"],
                gap=str(gap),reported_changes=soft["reported_direct_protected_action_failures"],
                protected=soft["protection_states"],pooled_oriented_delta_approx=pooled,
                policy_rerun=False,production=False)


if __name__=="__main__":
    print(json.dumps(check_all(*files(Path(sys.argv[1]))),sort_keys=True,separators=(",",":")))
