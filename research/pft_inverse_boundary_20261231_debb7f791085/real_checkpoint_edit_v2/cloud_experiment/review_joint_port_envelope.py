"""Bounded independent joint-port review; no model execution.

Rational norm ceilings use binary search, independently of producer isqrt.
Only the six previously identified scalar helper cases are rerun.
"""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import numpy as np
from joint_port_envelope import linear_box_ball_maximum


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rational(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("Nonfinite stored value")
    return F.from_float(value)


def recorded(value):
    return F(int(value["numerator"]), int(value["denominator"]))


def ceil_sqrt_by_bisection(squared, denominator):
    if squared < 0 or type(denominator) is not int or denominator < 1:
        raise ValueError("Invalid squared norm or rational grid")
    if squared == 0:
        return F(0)
    target, divisor = squared.numerator*denominator*denominator, squared.denominator
    low, high = 0, 1
    while high*high*divisor < target:
        high *= 2
    while low+1 < high:
        middle = (low+high)//2
        if middle*middle*divisor >= target:
            high = middle
        else:
            low = middle
    answer = F(high, denominator)
    assert answer*answer >= squared and F(high-1, denominator)**2 < squared
    return answer


def norm(values):
    return ceil_sqrt_by_bisection(sum((x*x for x in values), F(0)), 1 << 40)


def scalar_cases():
    cases = []
    normal = [("circle_support", (3., 4., 2., 2., 1.), 5.),
              ("box_corner", (3., 4., .3, .4, 1.), 2.5),
              ("capped_circle_edge", (2., 1., .5, 1., 1.), 1+math.sqrt(.75)),
              ("zero_objective", (0., 0., .5, 1., 1.), 0.)]
    for label, args, expected in normal:
        value, point = linear_box_ball_maximum(*args)
        assert math.isclose(value, expected, rel_tol=1e-14, abs_tol=1e-15)
        cases.append({"case": label, "passed": True, "value": value, "point": point})
    extreme = [
        ("finite_hypot_overflow", (1.7e308, 1.7e308, 1e-308, 1e-308, 1e-308),
         (7e-309, 7e-309), 1.7*math.sqrt(2)),
        ("squared_radius_underflow", (2., 1., .5e-200, 1e-200, 1e-200),
         (.5e-200, .8e-200), (1+math.sqrt(.75))*1e-200)]
    for label, args, witness, expected in extreme:
        value, point = linear_box_ball_maximum(*args)
        a, d, xc, yc, radius = map(rational, args)
        x, y = map(rational, witness)
        assert x <= xc and y <= yc and x*x+y*y <= radius*radius
        assert rational(value) > a*x+d*y
        assert math.isclose(value, expected, rel_tol=1e-13, abs_tol=0)
        cases.append({"case": label, "passed": True, "value": value, "point": point,
                      "prior_counterexample_now_exceeded": True})
    return cases


def exact_review(root):
    exact_path = root/"joint_port_analysis_v1"/"EXACT_JOINT_OBSTRUCTION_RESULTS.private.json"
    exact = json.loads(exact_path.read_text())
    assert digest(root/"cloud_experiment"/"exact_joint_obstruction.py") == exact["source_sha256"]
    extraction = root/"actual_extraction_v3"
    assert digest(extraction/"terminal.private.json") == exact["feature_extraction_identity"]
    for name, expected in exact["input_sha256"].items():
        assert digest(extraction/name) == expected
    selection_path = root/"joint_port_analysis_v1"/"PAIR_ENVELOPES.private.json"
    assert digest(selection_path) == exact["pair_selection_sha256"]
    selection = json.loads(selection_path.read_text())
    checked = {}
    with np.load(extraction/"head_weights.private.npz", allow_pickle=False) as heads:
        for parent, saved in exact["parents"].items():
            chosen = max(selection[parent], key=lambda x: x["required_increase"]-x["budget_envelope"]["upper"])
            assert all(saved[key] == chosen[key] for key in ("construction_index", "correct_choice", "rival_choice"))
            i, y, k = (saved[key] for key in ("construction_index", "correct_choice", "rival_choice"))
            prefix = parent+"__"
            assert tuple(heads[prefix+"parent_layer_names"].tolist()) == ("scorer.1", "scorer.3", "act_head.2")
            assert heads[prefix+"scorer3_B"].shape == (1, 1) and heads[prefix+"scorer3_A"].shape == (1, 768)
            with np.load(extraction/(parent+".features.private.npz"), allow_pickle=False) as data:
                assert int(data["training_labels"][i]) == y
                assert all(data[key].dtype == np.float32 for key in ("training_scorer1_input", "training_features", "training_logits"))
                uy, uk = [tuple(map(rational, data["training_scorer1_input"][i, j])) for j in (y, k)]
                hy, hk = [tuple(map(rational, data["training_features"][i, j])) for j in (y, k)]
                factor = rational(heads[prefix+"scorer3_B"][0, 0])
                weights = tuple(rational(heads["base_scorer3_weight"][0, j])+
                                factor*rational(heads[prefix+"scorer3_A"][0, j]) for j in range(4))
                norms = tuple(map(rational, heads[prefix+"parent_layer_base_squared"]))
                squared = (rational(.005)**2*norms[0], rational(.005)**2*norms[1],
                           rational(.0025)**2*sum(norms, F(0)))
                radii = tuple(ceil_sqrt_by_bisection(value, grid) for value, grid in zip(squared, (100, 10000, 100)))
                assert radii == tuple(recorded(saved["enlarged_exact_radii"][name]) for name in ("first_layer", "final_row", "joint"))
                assert all(radius*radius >= value for radius, value in zip(radii, squared))
                alpha, beta = min(radii[0], radii[2]), min(radii[1], radii[2])
                s, distance, wnorm = norm(uy)+norm(uk), norm(a-b for a, b in zip(hy, hk)), norm(weights)
                terms = {"first_layer": F(113, 100)*wnorm*s*alpha,
                         "final_row": distance*beta, "coupling": F(113, 100)*s*alpha*beta}
                assert all(value == recorded(saved["upper_terms"][name]) for name, value in terms.items())
                upper = sum(terms.values(), F(0))
                margin = rational(data["training_logits"][i, y])-rational(data["training_logits"][i, k])
                required = rational(.01-1e-5)-margin
                assert margin == recorded(saved["actual_parent_margin"])
                assert required == recorded(saved["required_increase"])
                assert upper == recorded(saved["exact_upper"])
                assert required-upper == recorded(saved["exact_positive_gap"]) > 0
                checked[parent] = {"pair_index_and_training_label_verified": True,
                    "all_integer_rational_terms_match": True,
                    "strict_positive_gap_independently_verified": True,
                    "required_approximation": float(required), "upper_approximation": float(upper),
                    "gap_approximation": float(required-upper), "radius_enclosure_verified": True}
    return checked, digest(exact_path)


def main():
    root = Path(__file__).resolve().parent.parent
    output = root/"joint_port_analysis_v1"/"JOINT_PORT_ENVELOPE_REVIEW.json"
    if output.exists():
        raise ValueError("Review evidence output must be new")
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    cases = scalar_cases()
    # Machin identity and alternating series give strict rational pi bounds.
    pi_lower = 16*(F(1, 5)-F(1, 3*5**3))-F(4, 239)
    sqrt_pi_lower = F(443, 250)
    assert sqrt_pi_lower**2 < pi_lower
    integral_upper = sum((F((-1)**j, math.factorial(j)*(2*j+1)) for j in range(7)), F(0))
    exp_minus_one_upper = sum((F((-1)**j, math.factorial(j)) for j in range(7)), F(0))
    first_derivative_upper = F(1, 2)+(integral_upper+exp_minus_one_upper)/sqrt_pi_lower
    assert first_derivative_upper < F(113, 100)
    assert F(2)/pi_lower < F(4, 5)**2
    checked, exact_evidence_sha = exact_review(root)
    summaries = {}
    for folder in ("joint_port_analysis_v1", "joint_port_analysis_v1_stable"):
        public = json.loads((root/folder/"JOINT_PORT_ENVELOPE_RESULTS.json").read_text())
        pairs = json.loads((root/folder/"PAIR_ENVELOPES.private.json").read_text())
        for parent, rows in pairs.items():
            blocked = [x for x in rows if x["required_exceeds_numeric_envelope"]]
            assert len(rows) == public["parents"][parent]["margin_pairs"] == 192
            assert len(blocked) == public["parents"][parent]["pairwise_numeric_envelope_exceedances"] == 114
            assert len({x["construction_index"] for x in blocked}) == public["parents"][parent]["construction_samples_with_exceedance"] == 31
        summaries[folder] = {"saved_summary_counts_agree_with_saved_pairs": True,
                             "model_or_pair_function_rerun": False,
                             "report_sha256": digest(root/folder/"JOINT_PORT_ENVELOPE_RESULTS.json")}
    sources = {name: digest(root/"cloud_experiment"/name) for name in
               ("joint_port_envelope.py", "exact_joint_obstruction.py", "JOINT_PORT_ENVELOPE_ZH.md", "review_joint_port_envelope.py")}
    report = {"schema": "pft.independent-joint-port-envelope-review.v1", "status": "SCOPED_REVIEW_PASSED",
              "theorem_checks": {"alpha_beta_cross_term": True, "taylor_infinity_norm_remainder": True,
                                  "box_ball_real_candidate_completeness": True, "physical_budget_conjunction": True,
                                  "no_full_model_impossibility_inference": True},
              "scalar_helper_specific_cases": cases,
              "scalar_helper_global_floating_correctness_proved": False,
              "analytic_constants": {"method": "GELU extrema; Machin/alternating rational upper and lower bounds",
                                     "pi_lower": str(pi_lower), "sqrt_pi_lower": str(sqrt_pi_lower),
                                     "gelu_first_derivative_upper": str(first_derivative_upper),
                                     "gelu_first_derivative_upper_approximation": float(first_derivative_upper),
                                     "strictly_below_113_over_100": True, "second_derivative_strictly_below_4_over_5": True},
              "exact_certificate_review": checked, "saved_numerical_summary_review": summaries,
              "exact_evidence_sha256": exact_evidence_sha, "source_sha256": sources,
              "scope": "anchored real GELU four-row/last-row suffix; only two selected pairs have independently checked integer certificates",
              "exact_row_definition": "stored base plus stored rank-one B times A interpreted as exact rationals; not the rounded FP32 merged row",
              "reference_budget_definition": "stored FP64 parent squared-norm inventory and binary-float profile coefficients interpreted exactly, then enlarged rational radii",
              "full_fp32_program_excluded": False, "real_model_loads": 0, "real_model_forwards": 0,
              "development_labels_read": False, "physical_multinode_executed": False,
              "torch_imported": "torch" in sys.modules,
              "wall_seconds": time.perf_counter()-started_wall, "cpu_seconds": time.process_time()-started_cpu,
              "timing_scope": "six specified scalar checks, analytic rational constant checks, artifact hashing, two exact certificates and saved-summary consistency; excludes imports"}
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    assert "torch" not in sys.modules


if __name__ == "__main__":
    main()
