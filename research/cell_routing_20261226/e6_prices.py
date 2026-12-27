"""Independent analysis of empirical weights, prices and timing scopes on public E6 summaries."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys

PINS = {
    "DIRECT_ADAM_PUBLIC_AUDIT.json": "d05e6ed9f1e48001b37af5cac4c5faaa965b0c0750691fa4536d51918b5770d8",
    "PROTOCOL.json": "9d1cd3ad614469449724de3a73a84b4845198ca9415c6190d1842922fb63ba2a",
    "EMPIRICAL_POOLED_ENCLOSURES.json": "e683e42b091cde89617464ba4453633bc5ac76399b0367b0eadb9430fb4cef9d",
    "PAIRED_STATISTICS.json": "7f8d80ef16b28880bc4ba45a91be32093df72e684b417ac3d39963e08842ef2a"
}
PARTS = ("mean","risk","calls","J")
SCALE = 10**12


def require(x):
    if not x:
        raise ValueError("frozen public E6 summary")


def interval(a,b):
    """Outward rounding on a 10^-12 decimal lattice."""
    require(a<=b)
    lo,hi = a*SCALE,b*SCALE
    return [lo.numerator//lo.denominator,-((-hi.numerator)//hi.denominator)]


def root(mean,extra,saving):
    require(saving[0]>0)
    values = [-(u+v)/w for u,v,w in product(mean,extra,saving)]
    return interval(min(values),max(values))


def joint(row):
    return row["J"]>0 and all(row[k]>=0 for k in PARTS[:3])


def costs(doc):
    a,d = (doc["methods"][s] for s in ("adam","direct"))
    for v in (a,d):
        require([z["tick"] for z in v["cases"]]==list(range(6)))
        subset = [z for z in v["cases"] if z["candidate_valid_in_saved_anchor"]]
        best = max(subset,key=lambda z:(z["component_gains"]["J_lower"],-z["stored_delta_L2"],-z["tick"]))
        require(v["selected_tick"]==best["tick"]==4 and best["changed_rows"]==2)
    require(a["cases"][4]["component_gains"]==d["cases"][4]["component_gains"])
    require(all(u["safe_targets"]==v["safe_targets"] for u,v in zip(a["cases"],d["cases"],strict=True)))
    rows = a["cases"]
    total = sum(r["optimizer_CPU_seconds"] for r in rows)
    projection = sum(r["projection"]["CPU_seconds"] for r in rows)
    na = doc["derived_counts"]
    require(0<projection<total<a["internal_CPU_seconds"] and
            abs(total-na["adam_optimizer_internal_CPU_seconds_sum"])<1e-10 and
            abs(projection-na["adam_QP_path_projection_CPU_seconds"])<1e-10)
    for k,v in (("QP_calls","adam_QP_calls"),("QP_iterations","adam_QP_iterations"),
                ("full_constraint_checks","adam_full_constraint_checks")):
        require(sum(r["projection"][k] for r in rows)==na[v])
    require(sum(r["optimizer_update_gradient_evaluations"] for r in rows)==na["adam_updates"]==6144)
    require(abs(sum(r["LP_solver_wall_seconds"] for r in d["cases"])-na["direct_LP_solver_wall_sum"])<1e-10)
    require(na["direct_Python_process_CPU_seconds"] is None and na["direct_solver_CPU_seconds"] is None)
    return dict(cpu_ratio=a["internal_CPU_seconds"]/d["internal_CPU_seconds"],
                wall_ratio=a["internal_wall_seconds"]/d["internal_wall_seconds"],
                projection_share=projection/total,projection_total=projection/a["internal_CPU_seconds"],
                adam_internal_less_projections=a["internal_CPU_seconds"]-projection,
                direct_internal=d["internal_CPU_seconds"],process_ratio=None)


def analyze(audit,emp,stats):
    require(emp["pairs"]==stats["pairs"]==128 and stats["interval_coordinates"]==9090)
    require(all(audit["methods"][k]["candidate_checkpoint"]==stats["binding"]["candidate_bindings"][k]
                for k in ("direct","adam")))
    require(not stats["production_adoption"] and not emp["production_eligible"])
    ref = {(v["law"],v["cohort"],v["label"]):v for v in emp["rows"]}
    require(len(ref)==len(emp["rows"])==18)
    out = {}
    empirical = finite = 0
    declines = []
    def key(v):
        return tuple(v[k] for k in ("law","cohort","candidate","parent"))
    indexed = {key(v):v for v in stats["summaries"]}
    require(len(indexed)==len(stats["summaries"])==len(emp["differences"])==18)
    for v in emp["differences"]:
        law,group,who,old = k = key(v)
        before,after = ref[law,group,old],ref[law,group,who]
        require(not any(v["identity"].values()))
        vals = {}
        for part in PARTS:
            # Keep a common utility sign, reversing risk and calls exactly once.
            lhs,rhs = (after,before) if part in ("mean","J") else (before,after)
            lo,hi = map(F,lhs[part])
            a,b = map(F,rhs[part])
            vals[part] = (lo-b,hi-a)
            require(vals[part]==tuple(map(F,v["improvement_intervals"][part])))
        mean,risk,calls,J = map(vals.get,PARTS)
        require(J==tuple(x+y/4+z/100 for x,y,z in zip(mean,risk,calls,strict=True)))
        yes = joint({part:vals[part][0] for part in PARTS})
        require(yes==v["empirical_joint_pass"])
        empirical += int(yes)
        row = indexed.pop(k)
        bound = {p:F(row["lower_bounds"][p]) for p in PARTS}
        passed = joint(bound)
        require(row["independent_observations"]==128 and passed==row["finite_sample_inequalities_pass"])
        finite += int(passed)
        if old=="e6":
            require(mean[1]<0)
            declines.append(-mean[1])
        out["/".join(k)] = dict(delta={p:interval(*r) for p,r in vals.items()},
            call_price_at_risk_quarter=root(mean,[x/4 for x in risk],calls),
            risk_price_at_call_cent=root(mean,[x/100 for x in calls],risk),
            empirical=yes,finite=passed)
    require(not indexed and len(declines)==12)
    return dict(cost=costs(audit),comparisons=out,summary=dict(empirical=empirical,finite=finite,
                mean_losses=len(declines),minimum_certified_loss=interval(min(declines),min(declines))),
                scale=SCALE)


def review(comparison,holdout):
    names = ("DIRECT_ADAM_PUBLIC_AUDIT.json","EMPIRICAL_POOLED_ENCLOSURES.json","PAIRED_STATISTICS.json")
    docs = {}
    for n,pin in PINS.items():
        raw = ((holdout if n in names[1:] else comparison)/n).read_bytes()
        require(sha256(raw).hexdigest()==pin)
        docs[n] = json.loads(raw)
    return analyze(*(docs[k] for k in names))


if __name__=="__main__":
    print(json.dumps(review(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
