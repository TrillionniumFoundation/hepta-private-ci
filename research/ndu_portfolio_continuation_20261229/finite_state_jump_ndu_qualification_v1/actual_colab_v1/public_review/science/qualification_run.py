"""Predetermined tasks; independent reference import occurs only after the discrete seal."""
import sys
import time
from cases import GRID_COUNTS,NUMERIC_ALLOWANCE
from decimal_backup import constants
from qualification_checks import sup,run_probes,run_policy_enumeration,run_bias,run_rejections
from semantic_witnesses import witnesses

def phase_a(models,kernel,budget,evidence):
    if "reference_flow" in sys.modules:raise ValueError("independent reference imported before seal")
    grids={};by_name={m["name"]:m for m in models}
    for m in models:
        for count in GRID_COUNTS:
            budget.check();delta=m["T"]/count;v=m["g"];policy=[];first=None
            for step in range(count):
                v,choice=kernel.step(m,v,delta,m["name"]+":N"+str(count)+":step"+str(step))
                if first is None:first=v
                policy.append(choice)
            row={"model":m["name"],"N":count,"delta":delta,"value":v,"first_step":first,
                 "policy":policy,"authority":"DENY_ALL","reference_not_read":True}
            grids[(m["name"],count)]=row;evidence.emit("DISCRETE_GRIDS",row)
    probes=run_probes(models,kernel,evidence)
    policies=run_policy_enumeration(by_name["two_state_control"],kernel,
        grids[("two_state_control",2)],evidence)
    biases=run_bias(by_name["decay_bias"],kernel,evidence)
    rejected=run_rejections(budget,evidence);semantics=witnesses(kernel,evidence)
    counts={"global_grid_cases":len(grids),"probe_cases":len(probes),"policy_cases":len(policies),
        "coherent_error_cases":len(biases),"rejections":len(rejected),"semantic_witnesses":len(semantics)}
    if counts!={"global_grid_cases":48,"probe_cases":8,"policy_cases":16,
                "coherent_error_cases":12,"rejections":18,"semantic_witnesses":6}:
        raise AssertionError("fixed108 case count")
    if (budget.counts["backup_calls"],budget.counts["nonlinear_solve_calls"],
            budget.counts["closed_solve_calls"])!=(3725,2553,1172):
        raise AssertionError("fixed backup and root-invocation counts")
    payload={"schema":"hepta.finite-jump-discrete-seal.v1","counts":counts,
        "work":dict(budget.counts),"artifacts":evidence.manifest(),
        "reference_module_loaded":"reference_flow" in sys.modules}
    if payload["reference_module_loaded"]:raise AssertionError("reference-before-seal")
    seal=evidence.write("DISCRETE_STAGE_SEAL.json",payload)
    return grids,counts,seal,time.monotonic()

def phase_b(models,grids,budget,evidence,sealed_at):
    if "reference_flow" in sys.modules:raise ValueError("reference unexpectedly preloaded")
    imported_at=time.monotonic()
    if imported_at<sealed_at:raise AssertionError("seal ordering")
    from reference_flow import reference,field,reference_constants
    evidence.write("REFERENCE_IMPORT_ORDER.json",{"sealed_at":sealed_at,
        "reference_import_started_at":imported_at,"post_seal_import":True})
    comparisons=[];references=[]
    for m in models:
        budget.check();ref=reference(m,budget,evidence);references.append(ref)
        h0=field(m,m["g"],budget);c=constants(m)
        b_ref,l_ref=reference_constants(m)
        constants_agree=(abs(c["B"]-b_ref)<=NUMERIC_ALLOWANCE
                         and abs(c["L"]-l_ref)<=NUMERIC_ALLOWANCE)
        previous_error=None
        for count in GRID_COUNTS:
            record=grids[(m["name"],count)];delta=record["delta"]
            alpha=1/(1+m["kappa"]*delta);geometric=(1-alpha**count)/(1-alpha)
            local=sup([v-x-delta*h for v,x,h in zip(record["first_step"],m["g"],h0)])
            local_bound=c["C_T"]*delta*delta
            observed=sup([v-r for v,r in zip(record["value"],ref["value"])])
            target_bound=c["C"]*delta*delta*geometric
            reference_bound=ref["exact_arithmetic_truncation_bound"]
            allowance=target_bound+reference_bound+NUMERIC_ALLOWANCE
            gates={"independent_B_L_agree":constants_agree,
                "initial_field_within_B":sup(h0)<=c["B"]+NUMERIC_ALLOWANCE,
                "local_defect_bound":local<=local_bound+NUMERIC_ALLOWANCE,
                "global_reference_comparison":observed<=allowance,
                "geometric_bound_below_linear":target_bound<=c["C"]*m["T"]*delta+NUMERIC_ALLOWANCE,
                "all_bounds_nonnegative":min(local_bound,target_bound,reference_bound)>=0}
            row={"model":m["name"],"N":count,"delta":delta,"constants":c,
                "initial_field":h0,"local_defect_observed":local,"local_exact_arithmetic_bound":local_bound,
                "value":record["value"],"reference_value":ref["value"],"observed_error":observed,
                "target_exact_arithmetic_bound":target_bound,"reference_truncation_bound":reference_bound,
                "numerical_comparison_allowance":NUMERIC_ALLOWANCE,"comparison_limit":allowance,
                "roundoff_bound":None,"observed_refinement_ratio":
                    previous_error/observed if previous_error is not None and observed>0 else None,
                "refinement_ratio_is_not_a_gate":True,"gates":gates,"passed":all(gates.values())}
            comparisons.append(row);evidence.emit("GLOBAL_COMPARISONS",row)
            previous_error=observed
            if not row["passed"]:raise ArithmeticError("fixed local/global comparison gate")
    fixed=(budget.counts["backup_calls"],budget.counts["nonlinear_solve_calls"],
        budget.counts["closed_solve_calls"],budget.counts["flow_evaluations"],
        budget.counts["reference_steps"])
    if len(comparisons)!=48 or fixed!=(3725,2553,1172,24584,24576):
        raise AssertionError("final fixed invocation and reference-step counts")
    result={"comparisons":comparisons,"reference_summaries":references,
        "roundoff_bound":None,"observational_Decimal_comparisons":True}
    evidence.write("NUMERICAL_COMPARISONS.json",result)
    return result
