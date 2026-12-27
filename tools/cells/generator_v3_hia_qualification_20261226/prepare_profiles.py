#!/usr/bin/env python3
"""Freeze semantic profiles, not a scalar Monte Carlo test or a model-learning experiment."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from canonical import I64_MAX, I64_MIN, ONE, REASONS, SURFACES, U128_MAX, ZERO, policy_hash


def h(text):
    return sha256(text.encode()).hexdigest()


def signal(parameter="parameter:1", layer="layer:1", e=16, m=ONE, eta=ONE, lo=-100, hi=100):
    return dict(parameter_id=parameter, layer_id=layer, eligibility=str(e), modulator=str(m),
                learning_rate=str(eta), lower_bound=str(lo), upper_bound=str(hi), evidence_digest=h(parameter))


def make(signals=None, norms=None, scales=None):
    signals = deepcopy([signal()] if signals is None else signals)
    norms = [("layer:1", 10**12)] if norms is None else norms
    p = dict(selected_artifact_digest=h("artifact"), window=dict(window_id="window:1", window_digest=h("window")),
             signals=signals, update_scales=list(map(str, [ONE // 2, ONE] if scales is None else scales)),
             norm_layers=[dict(layer_id=layer, baseline_squared_l2_raw_q64=str(value)) for layer, value in norms])
    rules = [dict(parameter_id=s["parameter_id"], layer_id=s["layer_id"], surface="LearnableParameter",
                  minimum_delta=str(I64_MIN), maximum_delta=str(I64_MAX)) for s in signals]
    p["mutation_policy"] = dict(policy_id="policy:1", mutation_grammar_digest=h("grammar"),
                                selected_artifact_digest=p["selected_artifact_digest"], window=deepcopy(p["window"]),
                                rules=sorted(rules, key=lambda x: x["parameter_id"]))
    p["mutation_policy"]["policy_digest"] = policy_hash(p["mutation_policy"])
    return p


def default_coverage(p):
    expected = sorted({s["parameter_id"] for s in p["signals"]}) or ["parameter:missing"]
    gaps = [] if p["signals"] else [dict(parameter_id=expected[0], reason="MissingOwnerEvidence", evidence_digest=h("gap"))]
    return dict(expected_parameters=expected, gaps=gaps, owner_frontier_digest=h("owner-frontier"))


def main():
    cases = []

    def add(name, p=None, c=None, tags=()):
        p = make() if p is None else deepcopy(p)
        cases.append(dict(name=name, profile=p, coverage=deepcopy(default_coverage(p) if c is None else c), tags=list(tags)))

    def change(name, path, value, p=None, rehash=True, tags=()):
        p = make() if p is None else deepcopy(p)
        target = p
        keys = path.split(".")
        for key in keys[:-1]:
            target = target[int(key)] if isinstance(target, list) else target[key]
        target[int(keys[-1]) if isinstance(target, list) else keys[-1]] = value
        if rehash:
            p["mutation_policy"]["policy_digest"] = policy_hash(p["mutation_policy"])
        add(name, p, tags=tags)

    add("baseline")
    multi = make([signal("parameter:2", "layer:2", -19), signal()], [("layer:2", 10**12), ("layer:1", 10**12)])
    add("permutation_original", multi)
    reverse = deepcopy(multi)
    for key in ["norm_layers", "signals", "update_scales"]:
        reverse[key].reverse()
    add("permutation_reordered", reverse)
    for field, value in [("selected_artifact_digest", h("artifact:b")), ("window.window_id", "window:2"),
                         ("window.window_digest", h("window:b"))]:
        p = make()
        if field.startswith("window."):
            p["window"][field.split(".")[1]] = value
        else:
            p[field] = value
        p["mutation_policy"]["selected_artifact_digest"] = p["selected_artifact_digest"]
        p["mutation_policy"]["window"] = deepcopy(p["window"])
        p["mutation_policy"]["policy_digest"] = policy_hash(p["mutation_policy"])
        add("identity_" + field.replace(".", "_"), p)
    for field, value in [("signals.0.evidence_digest", h("changed evidence")), ("signals.0.lower_bound", "-99"),
                         ("norm_layers.0.baseline_squared_l2_raw_q64", str(2 * 10**12)),
                         ("mutation_policy.mutation_grammar_digest", h("grammar:b"))]:
        change("binding_" + field.replace(".", "_"), field, value)
    add("same_deltas_different_multipliers", make([signal(e=8, m=2 * ONE)]))
    add("deduplicate_clamped_scales", make([signal(e=1000, lo=-3, hi=3)], scales=[1, ONE // 4, ONE // 2, ONE]))
    add("maximum_31_distinct_updates", make([signal(e=32 * ONE, lo=I64_MIN, hi=I64_MAX)],
                                           [("layer:1", 10**30)], list(range(1, 32))))
    for name, args in [("negative_subquantum", dict(e=-1, m=ONE // 2, eta=2 * ONE)),
                       ("positive_sequential_rounding", dict(e=1, m=ONE // 2, eta=2 * ONE)),
                       ("negative_update", dict(e=-17)), ("negative_modulator", dict(m=-ONE)),
                       ("zero_clamped_positive", dict(e=0, lo=5, hi=9)),
                       ("zero_clamped_negative", dict(e=0, lo=-9, hi=-5)),
                       ("minimum_i64_survives_then_clamps", dict(e=I64_MIN, lo=-1000, hi=1000)),
                       ("maximum_i64_survives_then_clamps", dict(e=I64_MAX)),
                       ("overflow_first_then_zero_eta", dict(e=I64_MIN, m=-ONE, eta=0)),
                       ("overflow_first_positive", dict(e=I64_MAX, m=2 * ONE)),
                       ("overflow_second", dict(e=I64_MAX, eta=2 * ONE))]:
        add(name, make([signal(**args)], scales=[ONE]))
    add("zero_signals", make([]))
    add("zero_signals_and_scales", make([], scales=[]))
    add("policy_disabled_scales", make(scales=[]))
    add("eligible_zero_delta", make([signal(e=0)]))
    for baseline, name in [(159999, "global_below_boundary"), (160000, "global_exact_boundary"), (160001, "global_above_boundary")]:
        add(name, make([signal(e=1)], [("layer:1", baseline)], [ONE]))
    for first, name in [(39999, "layer_below_boundary"), (40000, "layer_exact_boundary")]:
        add(name, make([signal(e=1)], [("layer:1", first), ("layer:2", 160000 - first)], [ONE]))
    add("global_norm_sum_overflow", make([], [("layer:1", U128_MAX), ("layer:2", 1)]))
    cap = U128_MAX // 5000**2
    add("layer_checked_product_overflow", make([signal(e=1)], [("layer:1", cap + 1)], [ONE]))
    add("delta_checked_product_overflow", make([signal(e=10**14, lo=I64_MIN, hi=I64_MAX)], [("layer:1", cap)], [ONE]))
    add("global_checked_product_overflow", make([signal(e=1)], [(f"layer:{i}", cap) for i in range(1, 6)], [ONE]))
    for same, name in [(True, "layer_square_sum_overflow"), (False, "global_square_sum_overflow")]:
        signals = [signal(f"parameter:{i}", "layer:1" if same else f"layer:{i}", I64_MIN, lo=I64_MIN, hi=I64_MAX) for i in range(1, 5)]
        norms = [("layer:1", 10**12)] if same else [(f"layer:{i}", 10**12) for i in range(1, 5)]
        add(name, make(signals, norms, [ONE]))
    signals = [signal("parameter:1", "layer:1", 1), signal("parameter:2", "layer:2", 1)]
    add("early_layer_rejection_skips_later_overflow", make(signals, [("layer:1", 1), ("layer:2", cap + 1)], [ONE]))
    add("sorted_layer_overflow_precedes_later_rejection", make(signals, [("layer:1", cap + 1), ("layer:2", 1)], [ONE]))
    for name, path, value in [
        ("empty_artifact", "selected_artifact_digest", ZERO), ("empty_window", "window.window_digest", ZERO),
        ("empty_norms", "norm_layers", []), ("zero_norm", "norm_layers.0.baseline_squared_l2_raw_q64", "0"),
        ("duplicate_scales", "update_scales", [str(ONE), str(ONE)]),
        ("duplicate_invalid_scales_precedence", "update_scales", ["0", "0"]),
        ("zero_scale", "update_scales", ["0"]), ("negative_scale", "update_scales", ["-1"]),
        ("scale_exceeds_one", "update_scales", [str(ONE + 1)]),
        ("scale_count_32", "update_scales", list(map(str, range(1, 33)))),
        ("signal_missing_norm", "signals.0.layer_id", "layer:missing"),
        ("empty_signal_evidence", "signals.0.evidence_digest", ZERO),
        ("inverted_signal_bounds", "signals.0.lower_bound", "101"),
        ("empty_policy_grammar", "mutation_policy.mutation_grammar_digest", ZERO),
        ("empty_policy_artifact", "mutation_policy.selected_artifact_digest", ZERO),
        ("empty_policy_window", "mutation_policy.window.window_digest", ZERO),
        ("mismatch_policy_artifact", "mutation_policy.selected_artifact_digest", h("other")),
        ("mismatch_policy_window_id", "mutation_policy.window.window_id", "window:other"),
        ("mismatch_policy_window_digest", "mutation_policy.window.window_digest", h("other")),
        ("missing_rule", "mutation_policy.rules", []),
        ("rule_layer_mismatch", "mutation_policy.rules.0.layer_id", "layer:other"),
        ("rule_inverted_bounds", "mutation_policy.rules.0.minimum_delta", str(I64_MAX)),
        ("bounds_escape_lower", "mutation_policy.rules.0.minimum_delta", "-99"),
        ("bounds_escape_upper", "mutation_policy.rules.0.maximum_delta", "99")]:
        if name == "rule_inverted_bounds":
            p = make(); p["mutation_policy"]["rules"][0]["maximum_delta"] = "0"
        else:
            p = None
        change(name, path, value, p)
    for surface in SURFACES[1:]:
        change("protected_" + surface.lower(), "mutation_policy.rules.0.surface", surface)
    for value, name in [(ZERO, "zero_policy_digest"), (h("wrong digest"), "wrong_policy_digest")]:
        change(name, "mutation_policy.policy_digest", value, rehash=False)
    change("policy_noncanonical_order", "mutation_policy.rules", list(reversed(multi["mutation_policy"]["rules"])), multi)
    change("policy_duplicate_rule", "mutation_policy.rules", make()["mutation_policy"]["rules"] * 2)
    change("duplicate_norms", "norm_layers", make()["norm_layers"] * 2)
    change("duplicate_signal", "signals", make()["signals"] * 2)
    for size in [256, 257]:
        p = make([], [(f"layer:{i:03}", 1) for i in range(size)])
        add(f"norm_count_{size}", p)
    rules = [dict(parameter_id=f"parameter:{i:04}", layer_id="layer:1", surface="LearnableParameter",
                  minimum_delta=str(I64_MIN), maximum_delta=str(I64_MAX)) for i in range(4097)]
    for size in [4096, 4097]:
        p = make([]); p["mutation_policy"]["rules"] = rules[:size]
        p["mutation_policy"]["policy_digest"] = policy_hash(p["mutation_policy"])
        add(f"policy_rule_count_{size}", p)
    for size in [4096, 4097]:
        signals = [signal(f"parameter:{i:04}", e=0) for i in range(size)]
        signals[0]["evidence_digest"] = ZERO
        p = make(); p["signals"] = signals; p["update_scales"] = []
        add(f"signal_count_{size}_header_then_evidence", p)
    for size in [256, 257]:
        add(f"product_{size * 16}", make([signal(f"parameter:{i:04}", e=0) for i in range(size)], scales=list(range(1, 17))))
    p = make([]); p["mutation_policy"]["selected_artifact_digest"] = h("other")
    p["mutation_policy"]["policy_digest"] = policy_hash(p["mutation_policy"])
    add("empty_signals_policy_context_not_authorized", p, tags=["observed contract boundary, no authority granted"])
    p = make(); p["selected_artifact_digest"] = ZERO; p["mutation_policy"]["mutation_grammar_digest"] = ZERO
    add("header_before_policy_error", p)
    p = make(); p["signals"][0].update(evidence_digest=ZERO, lower_bound="101")
    add("evidence_before_signal_bounds", p)
    for name, field, value in [("coverage_empty_expected", "expected_parameters", []),
                              ("coverage_empty_frontier", "owner_frontier_digest", ZERO),
                              ("coverage_duplicate_expected", "expected_parameters", ["parameter:1", "parameter:1"]),
                              ("coverage_unexpected_signal", "expected_parameters", ["parameter:other"])]:
        c = default_coverage(make()); c[field] = value
        add(name, c=c)
    gap = dict(parameter_id="parameter:missing", reason="MissingOwnerEvidence", evidence_digest=h("gap"))
    c = default_coverage(make()); c["expected_parameters"].append("parameter:missing")
    add("coverage_missing_gap", c=c)
    for reason in REASONS:
        c["gaps"] = [{**gap, "reason": reason}]
        add("coverage_gap_" + reason, c=c)
    for name, gaps in [("coverage_gap_zero_evidence", [{**gap, "evidence_digest": ZERO}]),
                       ("coverage_duplicate_gap", [gap, {**gap, "reason": "PolicyDisabled"}]),
                       ("coverage_gap_for_actual", [{**gap, "parameter_id": "parameter:1"}]),
                       ("coverage_unexpected_gap", [{**gap, "parameter_id": "parameter:other"}])]:
        c["gaps"] = gaps; add(name, c=c)
    c = default_coverage(make()); c["expected_parameters"] += ["parameter:b", "parameter:a"]
    c["gaps"] = [{**gap, "parameter_id": key} for key in ["parameter:b", "parameter:a"]]
    add("coverage_permutation_original", c=c)
    c["expected_parameters"].reverse(); c["gaps"].reverse()
    add("coverage_permutation_reordered", c=c)
    assert len(cases) <= 256 and len({c["name"] for c in cases}) == len(cases)
    document = {"schema": "hepta.generator-v3.profiles.v1", "cases": cases,
                "metamorphic_equal_except_name": [["permutation_original", "permutation_reordered"],
                                                   ["coverage_permutation_original", "coverage_permutation_reordered"]]}
    path = Path(__file__).resolve().parent / "PROFILES.json"
    path.write_text(json.dumps(document, indent=2) + "\n")
    print(json.dumps(dict(cases=len(cases), bytes=path.stat().st_size, sha256=sha256(path.read_bytes()).hexdigest())))


if __name__ == "__main__":
    main()
