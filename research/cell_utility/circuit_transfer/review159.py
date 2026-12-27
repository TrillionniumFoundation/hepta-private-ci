"""Five-arm main-branch receipt and fixed mixtures, without assuming linear CVaR."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from math import factorial
from pathlib import Path
import json
import sys
from scan_steps import HERE,check,read,material


def recompute(m,earlier):
    r = m["audit/CLOCK_RUN_PUBLIC_RECEIPT.json"]
    n = m["audit/CLOCK_NATIVE_PUBLIC_RECEIPT.json"]
    i = m["audit/INDEPENDENT_CLOCK_AUDIT.public.json"]
    p = m["observed/PAIRED_STATISTICS.json"]
    h = m["observed/EMPIRICAL_POOLED_ENCLOSURES.json"]
    d = m["model_fosd/FOSD_HOLDOUT_DESIGN.json"]
    b = m["model_fosd/THREE_STUDY_ERROR_BUDGET.json"]
    qual = m["model_fosd/STATISTICS_QUALIFICATION.json"]
    state = m["wsp_continuation_20261226_29b5/E6_STATE_SOURCE_AUDIT.public.json"]
    check(state["charges_public_feature_zero_based_index"]==3 and not state["statement_current_encoder_omits_cumulative_charges"])
    check(state["physical_cache_key_contains_full_original_state"] and state["complete_original_state_passed_to_policy"])
    check(r["pairs"]==h["pairs"]==p["pairs"]==i["independent_paired_units"]==512)
    check(p["input_records"]==1024 and r["complete_conditional_PMFs"]==1024*2*5)
    check(r["candidate_frozen_unix_ns"]<r["holdout_started_unix_ns"])
    check(all(not r[k] for k in ("model_updates","checkpoint_writes","production_eligible","old_TRAIN_observation_reads",
                                 "old_holdout_reads","gated_full_prediction_word_mismatches")))
    check(not p["production_adoption"] and not p["current_population_qualification"])
    check(n["outcome"]=="proved" and n["independent_qualification_observation_checks"]==255 and not n["model_quality_claim"])
    check(n["core_canonical_sha256"]==i["core_canonical_sha256"])
    old = earlier["comparison/DIRECT_ADAM_PUBLIC_AUDIT.json"]
    counts = r["counts"]
    total = 0
    for label in ("direct","adam"):
        role = "gated_"+label
        gate = m["observed/GATED_"+label.upper()+".json"]
        check(gate["candidate_checkpoint"]==old["methods"][label]["candidate_checkpoint"]==r["models"][label])
        check(gate["parent_checkpoint"]==r["models"]["e6"] and old["parent_checkpoint_sha256"]==gate["parent_checkpoint"]["sha256"])
        check(gate["target_tick"]==4 and gate["role_map"]=={"0":"e6","1":label})
        check(gate["clock_kernel"]["sha256"]==n["native_sha256"] and gate["clock_object"]["sha256"]==n["object_sha256"])
        times = counts[role+"_native_clock_gate_attempts"]
        check(times==counts[role+"_full_Actor_predict_returns"])
        total += times
    check(total==counts["native_clock_gate_attempts"]==counts["native_clock_gate_returns"]==i["full_prediction_identity_checks"])
    check(total==counts["gated_parent_full_word_checks"]+counts["gated_candidate_full_word_checks"])
    cols = ("mean","risk","calls","J")
    laws = ("learned","independent")
    rows = {}
    for e in h["rows"]:
        key = e["cohort"],e["law"],e["label"]
        check(key not in rows and e["worlds"]==(1024 if key[0]=="pooled" else 512))
        a = {k:tuple(map(F,e[k])) for k in cols}
        check(all(lo<=hi for lo,hi in a.values()) and not e["population_confidence_interval"])
        for j in (0,1):
            check(a["J"][j]==a["mean"][j]-a["risk"][1-j]/4-a["calls"][1-j]/100)
        rows[key] = a
    check(set(rows)==set(product(("iid","ood","pooled"),laws,r["policies"])))
    key4 = lambda e:(e["cohort"],e["law"],e["candidate"],e["parent"])
    stats = {key4(e):e for e in p["summaries"]}
    check(len(p["summaries"])==len(stats)==len(h["differences"])==30)
    empirical = []
    for e in h["differences"]:
        cohort,law,candidate,parent = key4(e)
        check([law,candidate,parent] in p["binding"]["groups"])
        z = stats.pop(key4(e))
        check(z["independent_observations"]==512 and F(z["lower_bounds"]["J"])<0 and not z["finite_sample_inequalities_pass"])
        positive = True
        for k in cols:
            a,y = rows[cohort,law,candidate][k],rows[cohort,law,parent][k]
            if k in ("calls","risk"):
                a,y = y,a
            delta = [a[j]-y[1-j] for j in (0,1)]
            check(delta==list(map(F,e["improvement_intervals"][k])))
            positive &= delta[0]>0
        check(positive==e["empirical_joint_pass"])
        if positive:
            empirical.append(list(key4(e)))
    check(i["empirical_joint_passes"]==len(empirical) and i["finite_sample_joint_passes"]==0)
    # For any episode-level draw independent of its world, mean is linear in the mixing law.
    # Do not apply that identity to tail risk or to J.
    panel = {}
    for law in laws:
        parent = rows["pooled",law,"e6"]
        vals = {}
        for role in sorted(set(r["policies"])-{"e6"}):
            child = rows["pooled",law,role]
            hi = child["mean"][1]-parent["mean"][0]
            check(hi<0)
            vals[role] = dict(mean_upper=str(hi),display=[float(hi),float(child["J"][1]-parent["J"][0])])
        panel[law] = dict(arms=vals,loss_per_nonparent=str(-max(F(v["mean_upper"]) for v in vals.values())))
    exposure = {}
    for law in laws:
        gains = []
        for cohort in ("iid","ood"):
            a = rows[cohort,law,"gated_adam"]["mean"]
            z = rows[cohort,law,"e6"]["mean"]
            gains.append([a[j]-z[1-j] for j in (0,1)])
        # Ratio is monotone in each gain when the first is positive and the second negative.
        inside,outside = gains
        check(inside[0]>0>outside[1])
        limit = [x/(x-y) for x,y in zip(inside,outside,strict=True)]
        check(0<limit[0]<=limit[1]<1)
        for j,f in enumerate(limit):
            check((1-f)*inside[j]+f*outside[j]==0)
        exposure[law] = dict(fraction=list(map(str,limit)),display=float(limit[0]),
                             iid_lower=str(inside[0]),ood_lower=str(outside[0]),
                             min_iid_per_ood=(-outside[0]//inside[0])+1)
    error = F(0)
    for result in b["rows"]:
        x = result["fixed_log_factor"]
        v = sum(F(x**j,factorial(j)) for j in range(25))
        alpha = F(result["allocated_failure_allowance"])
        check(v==F(result["exp_positive_partial_sum"])>F(result["required_threshold"])==2*result["coordinates"]/alpha)
        check(F(result["strict_upper_on_failure_from_fixed_factor"])==2*result["coordinates"]/v<alpha)
        error += alpha
    check(error==F(b["combined_failure_allowance"])==F(1,20))
    check(d["complete_root_policy_PMFs"]==len(d["policies"])*d["pairs"]*4==14336)
    check(qual["passed"] and not qual["new_worlds"] and not qual["new_model_forwards"] and not qual["real_holdout_reads"])
    return dict(pmfs=10240,native=total,panel=panel,exposure=exposure,empirical=empirical,qualified=0,third_is_design=True)


def run(base):
    snap = json.loads((HERE/"main159.json").read_bytes())
    head = json.loads((HERE/"scan155.json").read_bytes())
    check(snap["prior"]==[v["main"] for v in head] and snap["current"][1]==snap["prior"][1])
    rev = snap["current"][0]
    check(snap["parent"]==snap["prior"][0] and len(snap["files"])==29)
    paths = dict(snap["files"])
    check(len(paths)==29 and sum(k.endswith(".md") for k in paths)==6)
    files = json.loads((HERE/"source159.json").read_bytes())
    check(all(row[0]==rev and paths[row[1]]==row[2] for row in files))
    root = base/"recheck159"/"delta"/rev
    for path,digest in paths.items():
        check(not Path(path).is_absolute() and ".." not in Path(path).parts)
        read(root/path,digest)
    m = material(base,"159")
    receipt = m["audit/CLOCK_RUN_PUBLIC_RECEIPT.json"]
    for role in ("gated_direct","gated_adam"):
        path, = [k for k in paths if k.endswith("/"+role.upper()+".json")]
        raw = (root/path).read_bytes()
        check(receipt["policies"][role]==dict(bytes=len(raw),sha256=sha256(raw).hexdigest()))
    return recompute(m,material(base,"155"))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
