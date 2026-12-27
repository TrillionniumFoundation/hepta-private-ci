"""Predeclared development gate, matching the earlier BANK7 root contract."""
from fractions import Fraction as F
from projection import need
from terminal_substitution import exact

WORLDS=tuple(f"{s}_{i:02d}" for s in ("iid","ood") for i in range(16))
LAWS=("learned","independent")
PRIMARY="PROJECTED_BELIEF"
def summarize_primary(records):
    """Pass only the fixed primary arm's 64 complete roots; no best-arm selection."""
    need(type(records) is list and len(records)==64,"all64 root records")
    by={}
    for r in records:
        need(r["mode"]==PRIMARY and r["world"] in WORLDS and r["law"] in LAWS,
             "predeclared primary/world/law")
        key=(r["world"],r["law"]);need(key not in by,"unique root")
        by[key]=r
    need(set(by)=={(w,l) for w in WORLDS for l in LAWS},"complete paired root family")
    groups={}
    for split in ("iid","ood"):
        for law in LAWS:
            rows=[by[(w,law)] for w in WORLDS if w.startswith(split+"_")]
            values=[exact(r["result"]["delta_primary_exact"]) for r in rows]
            groups[split+"/"+law]={"worlds":16,"mean_delta_primary_exact":str(sum(values,F(0))/16)}
    means=[F(r["mean_delta_primary_exact"]) for r in groups.values()]
    primary=all(v>=0 for v in means) and any(v>0 for v in means)
    cvar=all(exact(r["result"]["risk_delta"]["lower_CVaR_5_percent"])>=0 for r in records)
    loss=all(exact(r["result"]["risk_delta"]["negative_probability"])<=0 for r in records)
    return {"schema":"CB85-predeclared-development-gate-v1","primary_mode":PRIMARY,
       "groups":groups,"four_group_mean_nonnegative_and_one_strict":primary,
       "all64_root_lower_CVaR5_nondecreasing":cvar,
       "all64_root_negative_probability_nonincreasing":loss,
       "development_gate":primary and cvar and loss,
       "all64_root_ES0_nonincreasing_report_only":all(
          exact(r["result"]["risk_delta"]["expected_shortfall_at_zero"])<=0 for r in records),
       "equal_weight64_mean_delta_exact":str(sum(
          (exact(r["result"]["delta_primary_exact"]) for r in records),F(0))/64),
       "world_level_pairs":32,"law_evaluations_per_world":2,
       "statistical_independence_proved":False,"independent_state_samples_claimed":False,
       "finite_exposed_development_only":True,"automatic_adoption":False,
       "diagnostic_mode_selection_allowed":False}
