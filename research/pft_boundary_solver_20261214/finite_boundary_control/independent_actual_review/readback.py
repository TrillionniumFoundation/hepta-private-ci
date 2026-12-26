"""Read frozen finite-control output; never import or run scientific modules.

Checks use the returned endpoint distributions and previously derived scalar
identities. No matrix exponential, backward solve, policy solve, path enumeration,
message reduction, or original qualification is run here.
"""

from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path

ROOT = Path("/workspace/scratch/27970ba03330")
SOURCE = ROOT/"hepta-private-ci/research/pft_boundary_solver_20261214/finite_boundary_control"
OUT = Path(__file__).resolve().parent
EXPECTED_Z = ["17/32","19/64","97/128","23/128","57/64","31/256"]
COUNTS = [(27,12,16,1),(729,72,96,6),(81,54,72,6),(19683,324,432,27),(729,243,324,27),(6561,972,1296,108)]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def mul(values):
    value = F(1)
    for x in values:
        value *= x
    return value


def dec(value):
    return Decimal(value.numerator)/Decimal(value.denominator)


def response(state, family, sign):
    pieces = [F(1+sign*(j-1),2) for j in state]
    return mul(pieces) if family=="AND" else 1-mul(1-x for x in pieces)


def main():
    original = (SOURCE/"results.first.json").read_bytes()
    result = json.loads(original)
    freeze = read(SOURCE/"SOURCE_MANIFEST.json")
    review = read(ROOT/"theory-audit/finite_control_review_20261214/SOURCE_AT_REVIEW.json")
    config = read(SOURCE/"fixed_inputs.json")
    checks = {}
    sources = {}
    for name, item in freeze["files"].items():
        raw = (SOURCE/name).read_bytes()
        sources[name] = len(raw)==item["bytes"] and sha(raw)==item["sha256"] and item==review["files"][name]
    checks["five_frozen_source_hashes_equal_static_review"] = len(sources)==5 and all(sources.values())
    checks["reported_four_execution_source_hashes"] = len(result["source_sha256"])==4 and all(value==freeze["files"][name]["sha256"] for name,value in result["source_sha256"].items())
    checks["preexecution_manifest_and_review_binding"] = freeze["scientific_execution_started"] is False and sha((ROOT/"theory-audit/finite_control_review_20261214/STATIC_REVIEW.zh-CN.md").read_bytes())==freeze["review_sha256"]
    checks["six_original_cases_all_passed"] = result["passed"] and result["failure"] is None and len(result["cases"])==len(config["cases"])==6
    checks["original_comparison_protocol"] = config["comparison"]=={"mpmath_digits":80,"absolute_tolerance":"1e-60"} and config["beta"]=="3/4"
    beta = F(config["beta"])
    per_case = []
    sums = [0,0,0,0]
    with localcontext() as arithmetic:
        arithmetic.prec = 100
        tolerance = Decimal(config["comparison"]["absolute_tolerance"])
        for number,(case,wanted) in enumerate(zip(result["cases"],config["cases"])):
            labels = {}
            name = wanted["name"]
            count,horizon = len(wanted["rates"]),wanted["steps"]
            states = list(product(range(3),repeat=count))
            size = 3**count
            epsilon = F(wanted["epsilon"])
            p = list(map(F,case["terminal_reference"]))
            q = list(map(F,case["terminal_controlled"]))
            initial_h = list(map(F,case["h_initial_all_states"]))
            z = F(case["normalizer"])
            y = [response(state,wanted["family"],1) for state in states]
            future = [response(state,wanted["family"],-1) for state in states]
            g = [epsilon+(1-epsilon)*value for value in y]
            labels["case_identity"] = case["name"]==name and case["config"]==wanted
            labels["all_nine_original_criteria_true"] = case["passed"] and len(case["checks"])==9 and all(case["checks"].values())
            labels["finite_shapes"] = len(p)==len(q)==len(initial_h)==case["joint_states"]==size and case["time_snapshots"]==horizon+1
            labels["endpoint_probability_normalization_exact"] = min(p)>0 and min(q)>0 and sum(p)==sum(q)==1
            analytic_p = []
            for state in states:
                factors = []
                for j,rate in zip(state,wanted["rates"]):
                    a = F(1,2**(3*rate*horizon))
                    factors.append((1+2*a)/3 if j==1 else (1-a)/3)
                analytic_p.append(mul(factors))
            labels["reference_endpoint_matches_middle_state_symmetry_formula"] = p==analytic_p
            labels["normalizer_independent_preexecution_value"] = z==F(EXPECTED_Z[number])==sum(a*b for a,b in zip(p,g))
            labels["endpoint_tilt_exact"] = all(qi*z==pi*gi for pi,qi,gi in zip(p,q,g))
            labels["initial_potential_bounds_and_fixed_initial_value"] = min(initial_h)>=epsilon and max(initial_h)<=1 and initial_h[(size-1)//2]==z
            observed = (case["enumerated_paths"],case["message_packets_checked"],case["instantaneous_edges_checked"],case["zero_factor_packets"])
            formula = (size**horizon,count*size*(horizon+1),4*count*3**(count-1)*(horizon+1),count*3**(count-1))
            labels["precomputed_combinatorial_counts_exact"] = observed==COUNTS[number]==formula
            sums = [a+b for a,b in zip(sums,observed)]
            before = sum(a*b for a,b in zip(p,y))
            after = sum(a*b for a,b in zip(q,y))
            variance = sum(a*(b-before)**2 for a,b in zip(p,y))
            analytic_mean = F(1,2**count) if wanted["family"]=="AND" else 1-F(1,2**count)
            analytic_variance = mul(F(5,12)-F(1,6*2**(3*rate*horizon)) for rate in wanted["rates"])-F(1,4**count)
            labels["mean_variance_and_same_input_gain_exact"] = (before==F(case["same_input_output_before"])==analytic_mean
                and after==F(case["same_input_output_after"])
                and variance==F(case["variance"])==analytic_variance
                and after-before==F(case["same_input_gain"])==(1-epsilon)*variance/z
                and variance>0 and after>before)
            future_before = sum(a*b for a,b in zip(p,future))
            future_after = sum(a*b for a,b in zip(q,future))
            covariance = sum(prob*(one-before)*(two-future_before) for prob,one,two in zip(p,y,future))
            analytic_covariance = mul(F(1,12)+F(1,6*2**(3*rate*horizon)) for rate in wanted["rates"])-F(1,4**count)
            labels["other_input_covariance_and_output_change_exact"] = (future_before==F(case["other_input_output_before"])==analytic_mean
                and future_after==F(case["other_input_output_after"])
                and covariance==analytic_covariance<0
                and future_after-future_before==(1-epsilon)*covariance/z<0)
            entropy = case["entropy"]
            terminal_kl = sum(dec(qi)*(dec(qi/pi)).ln() for pi,qi in zip(p,q))
            terminal_cost = -dec(beta)*sum(dec(qi)*dec(gi).ln() for qi,gi in zip(q,g))
            optimum = -dec(beta)*dec(z).ln()
            observed_log_diffs = {
                "terminal_kl":abs(terminal_kl-Decimal(entropy["terminal_kl"])),
                "recorded_path_kl_vs_endpoint_kl":abs(terminal_kl-Decimal(entropy["path_kl"])),
                "terminal_cost":abs(terminal_cost-Decimal(entropy["terminal_cost"])),
                "optimum":abs(optimum-Decimal(entropy["optimum"])),
                "objective_identity":abs(terminal_cost+dec(beta)*terminal_kl-optimum),
            }
            labels["independent_decimal_entropy_readback_with_original_tolerance"] = all(value<=tolerance for value in observed_log_diffs.values()) and terminal_kl>=0
            labels["recorded_diagnostics_respect_original_scope"] = (Decimal(entropy["comparison_tolerance"])==tolerance
                and Decimal(entropy["chain_identity_defect"])<=tolerance
                and Decimal(entropy["objective_identity_defect"])<=tolerance
                and entropy["strict_machine_bound_claimed"] is False)
            minimum,maximum = F(case["rate_min"]),F(case["rate_max"])
            labels["reported_global_rate_extrema_within_proven_domain"] = min(wanted["rates"])*epsilon<=minimum<=maximum<=max(wanted["rates"])/epsilon
            per_case.append({"name":name,"passed":all(labels.values()),"checks":labels,"normalizer":str(z),
                             "counts":dict(zip(["paths","messages","edges","zero_packets"],observed)),
                             "same_input_gain":str(after-before),"other_input_change":str(future_after-future_before),
                             "variance":str(variance),"covariance":str(covariance),
                             "entropy_readback_absolute_differences":{key:str(value) for key,value in observed_log_diffs.items()}})
        checks["all_six_independent_endpoint_readbacks"] = all(case["passed"] for case in per_case)
        checks["all_four_expected_totals"] = sums==[27810,1677,2236,175]

        coupling = result["coupling_counterexample"]
        base_case = next(case for case in result["cases"] if case["name"]==config["coupling"]["baseline"])
        e = F(coupling["passive_terminal_l1"])
        one_step = F(coupling["one_step_operator_difference"])
        many_steps = F(coupling["multi_step_operator_difference"])
        hdiff = F(coupling["positive_difference_exact"])
        tv = F(coupling["tilted_terminal_tv"])
        epsilon = F(base_case["config"]["epsilon"])
        horizon = base_case["config"]["steps"]
        eta = F(config["coupling"]["mixture_weight"])
        rates = base_case["config"]["rates"]
        # For this reset-to-top kernel, the minimum one-step probability of
        # reaching the reset state occurs from the all-bottom state.
        minimum_to_top = mul(F(1,3)-F(1,2**(rate+1))+F(1,6*2**(3*rate)) for rate in rates)
        checks["coupling_one_step_reset_identity_exact"] = one_step==2*eta*(1-minimum_to_top)
        checks["coupling_reported_exact_scalar_bounds"] = (coupling["passed"] is True
            and 0<hdiff<=horizon*one_step
            and 0<e<=many_steps<=F(coupling["telescoping_bound"])==horizon*one_step
            and 0<tv<=F(coupling["tv_upper_bound"])==min(F(1),e/epsilon)
            and F(coupling["value_upper_bound"])==beta*e/epsilon)
        # A scalar last-reset identity, not a matrix power or control solve:
        # no reset has probability a^H; last reset k steps ago has eta*a^k.
        a = 1-eta
        base_z = F(base_case["normalizer"])
        reset_means = [epsilon+(1-epsilon)*mul((1+F(1,2**(rate*k)))/2 for rate in rates)
                       for k in range(horizon)]
        coupled_z = a**horizon*base_z+eta*sum((a**k*reset_means[k] for k in range(horizon)),F(0))
        coupled_value = abs(dec(beta)*(dec(coupled_z/base_z)).ln())
        coupling_value_diff = abs(coupled_value-Decimal(coupling["value_difference"]))
        checks["coupling_value_from_independent_scalar_reset_identity"] = coupling_value_diff<=tolerance
        checks["coupling_value_diagnostic_original_tolerance"] = coupling["value_diagnostic_passed"] is True and Decimal(coupling["value_difference"])<=dec(beta*e/epsilon)+tolerance
        rate_counterexample = result["shared_rate_counterexample"]
        checks["shared_rate_structural_counterexample"] = rate_counterexample["passed"] is True and list(map(F,rate_counterexample["right_rates"]))==[F(2),F(3,2)] and rate_counterexample["single_shared_rate_possible"] is False

    rejection_reasons = {
        "invalid_rate":"rate","invalid_steps":"steps","invalid_epsilon":"epsilon","invalid_family":"family",
        "invalid_factor_shape":"factor shape","nonstochastic_kernel":"not stochastic",
        "backward_inconsistency":"backward inconsistency","duplicate_cell":"message snapshot",
        "missing_cell":"message count","stale_epoch":"message snapshot",
    }
    checks["all_ten_retained_rejections_exact"] = len(result["rejections"])==10 and {x["name"]:x["reason"] for x in result["rejections"]}==rejection_reasons and all(x["rejected"] is True for x in result["rejections"])
    report = {
        "schema":"hepta.finite-control.independent-actual-readback.v1","passed":all(checks.values()),
        "checks":checks,"top_level_check_count":len(checks),"per_case":per_case,
        "exact_combinatorial_totals":dict(zip(["paths","messages","edges","zero_packets"],sums)),
        "source_checks":sources,"result_bytes":len(original),"results_sha256":sha(original),
        "freeze_manifest_sha256":sha((SOURCE/"SOURCE_MANIFEST.json").read_bytes()),
        "source_sha256":sha(Path(__file__).read_bytes()),
        "coupling":{"scalar_last_reset_normalizer":str(coupled_z),"independent_log_value_difference":str(coupled_value),
                    "difference_from_recorded_log_value":str(coupling_value_diff),
                    "reported_tilted_tv":str(tv),"reported_tv_upper_bound":coupling["tv_upper_bound"],
                    "full_coupled_terminal_vector_returned":False},
        "observed_execution":result["execution"],
        "limits":[
            "No scientific modules imported and no scientific qualification, matrix power, control solve, path enumeration or message reduction rerun.",
            "Only returned endpoint distributions and prederived scalar identities are recomputed; unreturned per-step/path/message records are source-and-result checks, not independently re-enumerated.",
            "The coupled full endpoint vector/operator matrices were not serialized; their reported scalar inequalities and a separate scalar last-reset value identity were checked.",
            "Decimal 100-digit log readback uses the original 1e-60 comparison tolerance and is a diagnostic, not an outward machine-error enclosure.",
            "Six finite parameter-edit models with virtual common snapshots; no LLM, two-host asynchronous control, deployment, privacy or training-speed claim.",
        ],
    }
    with (OUT/"READBACK.first.json").open("x") as handle:
        json.dump(report,handle,ensure_ascii=False,indent=2);handle.write("\n")
    print(json.dumps({"passed":report["passed"],"top_level_checks":len(checks),"per_case_checks":[len(case["checks"]) for case in per_case],
                      "failed":[key for key,value in checks.items() if not value],
                      "case_failed":{case["name"]:[key for key,value in case["checks"].items() if not value] for case in per_case if not case["passed"]},
                      "totals":report["exact_combinatorial_totals"],"coupling":report["coupling"],
                      "path":str(OUT/"READBACK.first.json")},ensure_ascii=False,indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
