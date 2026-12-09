"""Exact numerical, statistical, population and rejection checks; zero neural work."""

from copy import deepcopy
from fractions import Fraction as F
from itertools import product
from math import comb
from pathlib import Path
import hashlib
import json

from subtree_eb import SCALE, combine, empirical_mean_interval, enclose, f, identity, plan_alpha
from subtree_eb import preference_envelopes, qualify_forest, logarithm_upper, sqrt_up


def make_fixture():
    root = Path(__file__).resolve().parent
    plan = json.loads((root / "PLAN_N64.json").read_bytes())
    bindings = {key: identity(key) for key in ("model", "encoder", "input", "target", "preference", "kernel", "policy")}
    spec = {"schema": "hepta.harmonic-prefix-tree.v1", "role": "QUALIFICATION", "branching": [8, 4, 4],
            "income": ["1/16"] * 3, "beta": ["1"] * 3, "terminal_inverse_bounds": ["1/2", "1"],
            "last_step_includes_complete_emission": True, "total_bounded_kernel_is_an_assumption": True,
            "alpha": "1/60", "bindings": bindings}
    actual_first = []

    def tree(tree_id):
        def node(address, parent):
            depth = len(address)
            state_hash = identity("common-root") if not address else identity([tree_id, address])
            result = {"bindings": bindings, "depth": depth, "state_sha256": state_hash}
            if address:
                result.update(parent_state_sha256=parent, innovation_address=json.dumps([tree_id, *address]))
            if depth == 3:
                index = tree_id * 128 + address[0] * 16 + address[1] * 4 + address[2]
                value = F(1, 2) + F(index % 97, 256) + F(1, 1009 + 2 * (index % 31))
                result.update(status="delivered", inverse_interval=[str(value)] * 2,
                              complete_media_sha256={m: identity([tree_id, address, m]) for m in ("text", "audio", "image", "video")})
                return result, value
            children, exact = [], []
            for j in range(spec["branching"][depth]):
                child, value = node(address + (j,), state_hash)
                children.append(child)
                exact.append(value)
            value = f(sum(exact) / len(exact), F(1, 16), F(1))
            result.update(status="complete_prefix", children=children)
            if depth == 1:
                actual_first.append(value)
            return result, value
        return node((), None)[0]
    return [tree(i) for i in range(8)], spec, plan, actual_first


def exact_binomial_coverage(n, alpha):
    a, b = F(8, 17), F(8, 9)
    intervals = []
    for successes in range(n + 1):
        samples = [enclose(a)] * (n - successes) + [enclose(b)] * successes
        intervals.append(empirical_mean_interval(samples, (a, b), alpha)["mean_interval"])
    records = []
    for p in (F(1, 100), F(1, 10), F(1, 2), F(9, 10), F(99, 100)):
        mean = (1 - p) * a + p * b
        failure = sum(F(comb(n, k)) * p ** k * (1 - p) ** (n - k)
                      for k, (lo, hi) in enumerate(intervals) if not lo <= mean <= hi)
        assert failure <= alpha
        records.append({"p": str(p), "failure_probability": str(failure),
                        "failure_float_diagnostic": float(failure), "alpha": str(alpha)})
    return {"independent_units": n, "distinct_binomial_count_cases": n + 1,
            "profile_coverage_checks": records}


def planning():
    branching, income, beta = [8, 4, 4], [F(1, 16)] * 3, [F(1)] * 3
    ranges, biases, _, _ = preference_envelopes(branching, income, beta, (F(1, 2), F(1)))
    a, b = ranges[1]
    rows = []
    for n, alpha in ((64, F(1, 60)), (128, F(1, 120)), (256, F(1, 120))):
        logarithm = logarithm_upper(alpha)
        for sigma in (F(0), F(1, 200), F(1, 100), F(1, 20), F(1, 10)):
            radius = sqrt_up(2 * sigma ** 2 * logarithm / n) + 7 * (b - a) * logarithm / (3 * (n - 1))
            width = 2 * radius + biases[1]
            utility_width = 1 / a - 1 / min(b, a + width)
            rows.append({"first_level_units_each_input": n, "per_look_alpha": str(alpha),
                         "ASSUMED_observed_sample_standard_deviation_not_a_prediction": str(sigma),
                         "mean_EB_radius": str(radius), "mean_EB_radius_float": float(radius),
                         "inner_bias_bound": str(biases[1]), "inner_bias_float": float(biases[1]),
                         "worst_location_utility_width_bound": str(utility_width),
                         "worst_location_utility_width_float": float(utility_width),
                         "outputs_for_three_inputs": 3 * n * 16,
                         "core_calls_for_three_inputs": 3 * n * 21,
                         "media_files_for_three_inputs": 12 * n * 16,
                         "new_NN_for_n64_reader": 0 if n == 64 else None,
                         "future_single_reused_root_service_credits_three_inputs": 3 * (10 + n * 21 * 40 + n * 16 * 55)
                         if n != 64 else None})
    return rows


def main():
    root = Path(__file__).resolve().parent
    trees, spec, plan, exact = make_fixture()
    certificate = qualify_forest(trees, spec, plan, "mask-01")
    assert certificate["independent_first_level_units"] == 64
    assert certificate["complete_outputs"] == 1024 and certificate["core_transitions"] == 1344
    assert certificate["per_look_alpha"] == "1/60" and certificate["each_tail_alpha"] == "1/120"
    intervals = [(F(a), F(b)) for a, b in certificate["first_subtree_Q64_intervals"]]
    assert all(a <= value <= b for (a, b), value in zip(intervals, exact, strict=True))
    true_mean = sum(exact) / len(exact)
    true_variance = sum((v - true_mean) ** 2 for v in exact) / (len(exact) - 1)
    assert true_variance <= F(certificate["statistics"]["sample_variance_upper"])
    true_plugin = f(true_mean, F(1, 16), F(1))
    lo, hi = map(F, certificate["pooled_plugin_Q64_interval"])
    assert lo <= true_plugin <= hi
    negative = 0
    for kind in ("partial", "duplicate", "binding", "different_root", "wrong_shape", "preference"):
        tt, ss = deepcopy(trees), deepcopy(spec)
        if kind == "partial":
            tt[0]["children"][0]["children"].pop()
        elif kind == "duplicate":
            tt[1] = tt[0]
        elif kind == "binding":
            tt[0]["children"][0]["bindings"] = {**ss["bindings"], "target": identity("wrong-target")}
        elif kind == "different_root":
            tt[1]["state_sha256"] = identity("another-root")
        elif kind == "wrong_shape":
            tt.pop()
        else:
            ss["income"][-1] = "0"
        try:
            qualify_forest(tt, ss, plan, "mask-01")
        except ValueError:
            negative += 1
    assert negative == 6
    # Interval SD enclosure is checked at all extrema of a nontrivial box.
    sample_intervals = [enclose(F(1, 2), F(9, 16)), enclose(F(5, 8), F(3, 4)), enclose(F(7, 8), F(1))]
    enclosure = empirical_mean_interval(sample_intervals, (F(1, 2), F(1)), F(1, 20))
    for point in product(*[(F(lo, SCALE), F(hi, SCALE)) for lo, hi in sample_intervals]):
        mean = sum(point) / len(point)
        variance = sum((v - mean) ** 2 for v in point) / (len(point) - 1)
        assert variance <= enclosure["sample_variance_upper"]
    coverage = [exact_binomial_coverage(n, alpha) for n, alpha in ((64, F(1, 60)), (128, F(1, 120)), (256, F(1, 120)))]
    future = json.loads((root / "PLAN_N128_N256.json").read_bytes())
    assert plan_alpha(future, "mask-08", 128) == plan_alpha(future, "mask-08", 256) == F(1, 120)
    result = {"schema": "hepta.subtree-eb.components.v1", "all_components_passed": True,
              "fictional_fixture_not_neural": True, "fixture_certificate": certificate,
              "exact_reference_plugin_denominator_bit_length": true_plugin.denominator.bit_length(),
              "dyadic_plugin_denominator_max_bit_length": max(lo.denominator.bit_length(), hi.denominator.bit_length()),
              "rejected_invalid_forests": negative, "interval_variance_box_extrema_checked": 8,
              "exact_binomial_coverage": coverage, "planning_only": planning(),
              "neural_paths": 0, "optimizer_updates": 0,
              "source_sha256": {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                                 for name in ("subtree_eb.py", "certified_intervals.py", "components.py", "PLAN_N64.json", "PLAN_N128_N256.json")}}
    (root / "COMPONENT_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"all_components_passed": True, "fixture_units": 64, "rejections": negative,
                      "exact_binomial_profiles": 15,
                      "exact_reference_denominator_bits": result["exact_reference_plugin_denominator_bit_length"],
                      "dyadic_denominator_bits": result["dyadic_plugin_denominator_max_bit_length"],
                      "neural_paths": 0, "optimizer_updates": 0}))


if __name__ == "__main__":
    main()
