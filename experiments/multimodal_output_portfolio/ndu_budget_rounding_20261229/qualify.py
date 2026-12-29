"""Frozen-policy rounding qualification; no training or action enumeration."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time
import traceback

import numpy as np

from .rounding import MAX_U32, canonical_policy, error_bound, floor_policy, hia_cases, record
from ..residual_controller_20261229.policy_residual import PolicyBatch, Profile, quantize

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def verify():
    raw = (HERE/"SOURCE_FREEZE.json").read_bytes(); freeze = json.loads(raw)
    for group in ("scientific_sources","fixed_inputs"):
        for name, digest in freeze[group].items():
            if hashlib.sha256((REPO/name).read_bytes()).hexdigest() != digest:
                raise ValueError("frozen input changed: "+name)
    return json.loads((HERE/"PRE_RUN_PROTOCOL.json").read_text()), hashlib.sha256(raw).hexdigest()


def policy_inputs(spec):
    source = REPO/spec["policy_input_dir"]
    report = json.loads((source/"QUALIFICATION.json").read_text())
    if not report["all_passed"] or report["source_freeze_sha256"] != spec["conditional_freeze"]:
        raise ValueError("prior conditional qualification identity/gate failed")
    with np.load(source/"CONDITIONAL_POLICIES.npz",allow_pickle=False) as arrays:
        policies = list(arrays["q"])
    rows = report["contexts"]
    if len(policies) != 60 or len(rows) != 60:
        raise ValueError("expected all sixty previously qualified policies")
    profiles = [Profile(budget=r["budget"],deadline_probability=r["deadline"],service_cost=r["price"]) for r in rows]
    labels = [dict(kind="previous_conditional",index=i) for i in range(60)]
    rng = np.random.default_rng(spec["random_seed"])
    for i in range(spec["random_policies"]):
        early = rng.multinomial(1024,rng.dirichlet(np.ones(5)))[:4]
        carry = 1024-int(early.sum())
        late = [rng.multinomial(carry,rng.dirichlet(np.ones(5)))[:4] for _ in range(4)]
        policies.append(np.vstack((early,late))/1024)
        profiles.append(profiles[(17*i)%60]); labels.append(dict(kind="dyadic_general",index=i))
    return profiles,policies,labels


def admission_checks():
    zero = np.zeros((5,4)); failures = []
    for units in (0,-1,MAX_U32+1,True,1.5,np.int64(12)):
        try:
            floor_policy(zero,units); failures.append("bad units accepted: "+repr(units))
        except ValueError:
            pass
    bad=[]
    negative=zero.copy(); negative[1,0]=-1e-20; bad.append(negative)
    nonfinite=zero.copy(); nonfinite[0,0]=np.nan; bad.append(nonfinite)
    early=zero.copy(); early[0,0]=1+1e-10; bad.append(early)
    late=zero.copy(); late[1,0]=1+3e-13; bad.append(late)
    bad.append(np.zeros((4,4)))
    for i,q in enumerate(bad):
        try:
            floor_policy(q,12); failures.append("bad policy accepted: "+str(i))
        except ValueError:
            pass
    tiny=zero.copy(); tiny[1,0]=1+1e-14; repaired=floor_policy(tiny,12)
    if not repaired["repairs"][0]>0 or repaired["counts"][1][0] != 12:
        failures.append("explicit tiny late repair failed")
    return dict(cases=len(bad)+6+1,failures=failures,
                tiny_late_removed=[record(x) for x in repaired["repairs"]])


def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--output-dir",type=Path,required=True)
    args=parser.parse_args(); args.output_dir.mkdir(parents=True,exist_ok=False)
    spec,freeze_sha=verify(); start=time.perf_counter()
    report=dict(schema="hepta.ndu-budget-rounding-qualification.v1",all_passed=False,
        source_freeze_sha256=freeze_sha,training_steps=0,dynamic_program_calls=0,
        hia_execution_performed=False,full_floating_point_error_bound=None,rows=[])
    try:
        profiles,policies,labels=policy_inputs(spec)
        canonical=[canonical_policy(q) for q in policies]
        q=np.array([[[float(x) for x in row] for row in p] for p,_ in canonical])
        evaluated=PolicyBatch(profiles).evaluate(q)
        converted=[]; converted_profiles=[]; baseline=[]; plans=[]; workload=[]; mapping=[]
        for index,(profile,original) in enumerate(zip(profiles,policies)):
            for units in spec["units"]:
                plan=floor_policy(original,units); bounded=error_bound(profile,plan)
                floor=np.asarray(plan["counts"],dtype=float)/units
                old,early,final=quantize(q[index],units)
                old_counts=np.vstack((early,final-early))
                old_errors=[sum(abs(x-Fraction(int(k),units)) for x,k in zip(row,counts))
                            for row,counts in zip(plan["policy"],old_counts)]
                old_bound=error_bound(profile,dict(errors=old_errors))
                row=dict(policy_index=index,label=labels[index],units=units,
                    context=dict(budget=profile.budget,deadline=profile.deadline_probability,price=profile.service_cost),
                    counts=plan["counts"],carry=plan["carry"],late_remaining=plan["late_remaining"],
                    representation_repair=[record(x) for x in plan["repairs"]],
                    early_error=bounded["early_error"],late_error=bounded["late_error"],
                    service_lipschitz_upper=bounded["service_lipschitz_upper"],
                    exact_rounding_bound=bounded["rounding_bound"],baseline_exact_bound=old_bound["rounding_bound"],
                    baseline_counts=old_counts.tolist())
                report["rows"].append(row); plans.append((bounded,old_bound))
                converted.append(floor); converted_profiles.append(profile); baseline.append(old)
                if index in spec["hia_policy_indices"] and units in spec["hia_units"]:
                    cases=hia_cases(plan); begin=len(workload); workload.extend(cases)
                    mapping.append(dict(policy_index=index,units=units,case_start=begin,case_count=5,
                                        early_returned_carry=plan["carry"],late_returned=plan["late_remaining"]))
        floor_evaluation=PolicyBatch(converted_profiles).evaluate(np.array(converted))
        baseline_evaluation=PolicyBatch(converted_profiles).evaluate(np.array(baseline))
        for index,row in enumerate(report["rows"]):
            parent=row["policy_index"]; value=float(evaluated["value"][parent])
            floor_value=float(floor_evaluation["value"][index]); old_value=float(baseline_evaluation["value"][index])
            bound,old_bound=plans[index]; gap=float(evaluated["gap"][parent])
            floor_gap=float(floor_evaluation["gap"][index])
            diff=abs(value-floor_value); old_diff=abs(value-old_value)
            row.update(continuous_value=value,floor_value=floor_value,baseline_value=old_value,
                floor_value_change=floor_value-value,baseline_value_change=old_value-value,
                floor_minus_baseline_value=floor_value-old_value,
                continuous_observed_gap=gap,floor_observed_gap=floor_gap,
                observed_gap_plus_rational_rounding=gap+bound["upper"],
                observed_min_combined_gap=min(floor_gap,gap+bound["upper"]),
                observed_rounding_slack=bound["upper"]-diff,baseline_observed_slack=old_bound["upper"]-old_diff,
                observed_f64_check=(diff<=bound["upper"]+spec["numerical_tolerance"]
                                    and old_diff<=old_bound["upper"]+spec["numerical_tolerance"]))
        report["admission"]=admission_checks()
        report["summary"]=dict(policies=len(policies),plans=len(plans),hia_workload_cases=len(workload),
            max_representation_repair=max(float(x) for _,repairs in canonical for x in repairs),
            minimum_observed_rounding_slack=min(r["observed_rounding_slack"] for r in report["rows"]),
            minimum_baseline_slack=min(r["baseline_observed_slack"] for r in report["rows"]),
            floor_worse_than_baseline=sum(r["floor_minus_baseline_value"] < -spec["numerical_tolerance"] for r in report["rows"]),
            floor_better_than_baseline=sum(r["floor_minus_baseline_value"] > spec["numerical_tolerance"] for r in report["rows"]),
            max_observed_root_residual=float(max(evaluated["root_residual"].max(),floor_evaluation["root_residual"].max(),baseline_evaluation["root_residual"].max())),
            numerical_checks_failed=sum(not r["observed_f64_check"] for r in report["rows"]))
        report["all_passed"]=(report["summary"]["plans"]==736 and len(workload)==100
            and not report["admission"]["failures"] and report["summary"]["numerical_checks_failed"]==0)
        np.savez_compressed(args.output_dir/"ROUNDING_POLICIES.npz",canonical=q,floor=np.array(converted),
                            baseline=np.array(baseline),floor_value=floor_evaluation["value"],floor_z=floor_evaluation["z"])
        (args.output_dir/"HIA_WORKLOAD.json").write_text(json.dumps(dict(schema="hepta.hia.agent.workload.v1",
            cases=workload,warmup_iterations=1,repetitions=1),indent=2)+"\n")
        (args.output_dir/"HIA_CASE_MAP.json").write_text(json.dumps(mapping,indent=2)+"\n")
    except Exception:
        report["failure"]=traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"]=time.perf_counter()-start
        (args.output_dir/"QUALIFICATION.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="rows"}),flush=True)
    if not report["all_passed"]:
        raise ArithmeticError("rounding qualification failed; original results retained")


if __name__ == "__main__":
    main()
