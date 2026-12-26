import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time

import regret_result_review as core


CORE_SHA256 = "b8ff22cb6afc30e41c29ea8a5fb1149ec4c201f7439d1a6121a045a4b296008d"
BIAS_POSITIONS = (48, 101, 154)


def verify(options):
    preflight, preflight_identity = core.read_json(options.preflight)
    core.check_pin(core.identity(Path(__file__).read_bytes()), preflight["verifier_source"])
    core.require(hashlib.sha256(Path(core.__file__).read_bytes()).hexdigest() == CORE_SHA256, "Independent CDF core identity changed")
    run_root, source_root = options.run.resolve(strict=True), options.source.resolve(strict=True)
    intent, intent_identity = core.read_json(run_root / "INTENT.json", preflight["validation_intent"])
    source_intent, source_intent_identity = core.read_json(source_root / "INTENT.json", preflight["source_intent"])
    family, family_identity = core.read_json(run_root / "FAMILY_BEFORE_EVALUATION.json", preflight["validation_family"])
    protocol, search_protocol = intent["protocol"], source_intent["protocol"]
    source_family, source_family_identity = core.read_json(source_root / "FAMILY_BEFORE_EVALUATION.json", protocol["source_family"])
    core.require(family["parameters"] == source_family["parameters"] and family["selection_changed"] is False, "Validation altered the parameter family")
    base_names = sorted(search_protocol["base_parameters"])
    edited = sorted(name + suffix for name in base_names for suffix in ("__base", "__budget_bias"))
    labels = [*core.BASELINES, *edited]
    core.require(len(base_names) == 6 and labels == preflight["labels"] and set(family["parameters"]) == set(edited), "Wrong frozen bias family")
    completed, result_identity = core.read_json(run_root / "RESULT.private.json")
    core.require(completed["completed"] is True, "Validation incomplete; outcome reads are forbidden")
    core.check_pin(family_identity, completed["family"])
    failed, failure_identity = core.read_json(source_root / "RESULT.private.json", protocol["parent_result"])
    core.require(failed["completed"] is False and failed["error"] == "NameError(\"name 'np' is not defined\")", "Original failure receipt differs")
    core.require(completed["new_searches"] == completed["new_fits"] == completed["new_gradient_steps"] == completed["new_worlds"] == 0, "Validation-only scope changed")
    reference = core.load_reference(options.reference, protocol)
    eta, radius = Fraction(reference["protocol"]["risk"]["eta"]), Fraction(protocol["radius"])
    core.require(radius == Fraction(search_protocol["radius"]) == Fraction(reference["protocol"]["fit"]["radius"]), "Norm radius changed")
    arrays, parameter_pins = {}, {}
    for label in edited:
        pin = family["parameters"][label]
        payload, observed = core.read_bytes(core.member_path(run_root, pin["file"]), pin)
        original, unused_identity = core.read_bytes(core.member_path(source_root, pin["file"]), pin)
        core.require(payload == original and len(payload) == 1272, "Frozen parameter bytes changed")
        values = struct.unpack("<159d", payload)
        core.require(all(math.isfinite(value) for value in values), "Nonfinite bias parameter")
        norm = core.exact_sum(Fraction(value) ** 2 for value in values)
        core.require(norm <= radius ** 2, "Written F64 parameter violates radius")
        arrays[label] = values
        parameter_pins[label] = dict(observed, norm_squared=core.scalar(norm), exact_radius_pass=True)
    searches, edit_checks = {}, {}
    for name in base_names:
        filename = name + "__search.json"
        record, unused_identity = core.read_json(source_root / filename, protocol["source_artifacts"][filename])
        searches[name] = record
        base, candidate = arrays[name + "__base"], arrays[name + "__budget_bias"]
        core.check_pin(parameter_pins[name + "__base"], search_protocol["base_parameters"][name])
        base_squared = core.exact_sum(Fraction(value) ** 2 for value in base)
        bias_sum = core.exact_sum(Fraction(base[position]) for position in BIAS_POSITIONS)
        discriminant = bias_sum ** 2 + 3 * (radius ** 2 - base_squared)
        grid = 1 << 80
        integer_root = math.isqrt((discriminant.numerator * grid * grid) // discriminant.denominator)
        lower_root = Fraction(integer_root, grid)
        core.require(lower_root ** 2 <= discriminant < (lower_root + Fraction(1, grid)) ** 2, "Conservative square-root enclosure failed")
        expected_cap = max(Fraction(), (bias_sum + lower_root) / 3) * (1 - Fraction(1, 1 << 40))
        cap, tau = Fraction(record["tau_max"]), Fraction(record["selected_tau"])
        core.require(cap == expected_cap and 0 <= tau <= cap, "Tau cap or selected tau mismatch")
        core.require(base_squared - 2 * bias_sum * cap + 3 * cap ** 2 <= radius ** 2, "Real-affine cap violates norm ball")
        core.require(record["feasible_both_budget_representative"] is True and record["fallback_to_unchanged_base"] is False, "No declared both-budget representative")
        chosen = record["chosen"]
        position = Fraction(chosen["position"])
        core.require(tau == cap * position and 0 <= position <= 1, "Normalized bias position mismatch")
        if chosen["kind"] == "open_cell":
            lower, upper = map(Fraction, chosen["cell"])
            core.require(0 <= lower < upper <= 1 and position == (lower + upper) / 2, "Selected point is not a frozen open-cell midpoint")
        else:
            core.require(chosen["kind"] == "endpoint" and position in (0, 1), "Selected internal event point is not installable")
        expected = tuple(float(Fraction(value) - tau) if coordinate in BIAS_POSITIONS else value for coordinate, value in enumerate(base))
        core.require(struct.pack("<159d", *expected) == struct.pack("<159d", *candidate), "Edit changed coordinates other than the declared rounded biases")
        changed = sum(base[coordinate] != candidate[coordinate] for coordinate in BIAS_POSITIONS)
        core.require(changed == record["changed_bias_words"], "Changed-bias count mismatch")
        edit_checks[name] = {"tau": core.scalar(tau), "conservative_tau_cap": core.scalar(cap), "normalized_position": str(position),
                             "unchanged_other_coordinates": 156, "changed_bias_words": changed, "real_and_written_F64_radius_pass": True}
    core.require(set(protocol["expected_actions"]) == set(base_names), "Missing expected bias actions")
    action_manifest, action_manifest_identity = core.read_json(run_root / "ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", completed["saved_manifests"]["ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json"])
    pmf_manifest, pmf_manifest_identity = core.read_json(run_root / "ALL_PMFS.json", completed["saved_manifests"]["ALL_PMFS.json"])
    core.require(action_manifest["complete"] and pmf_manifest["complete"] and len(action_manifest["actions"]) == len(pmf_manifest["records"]) == core.WORLD_COUNT, "Incomplete bias manifests")
    pools = {law: {label: defaultdict(Fraction) for label in labels} for law in core.LAWS}
    call_values = {law: {label: [] for label in labels} for law in core.LAWS}
    action_streams = {label: bytearray() for label in labels}
    world_names = []
    for source_case, prepared_case, action_pin, pmf_pin in zip(reference["dataset"]["cases"], reference["preparation"]["cases"], action_manifest["actions"], pmf_manifest["records"], strict=True):
        prepared, unused_pin = core.read_json(core.member_path(reference["prepared_root"], prepared_case["case"]["file"]), prepared_case["case"])
        actions, unused_pin = core.read_json(core.member_path(run_root, action_pin["file"]), action_pin)
        record, unused_pin = core.read_json(core.member_path(run_root, pmf_pin["file"]), pmf_pin)
        name = source_case["name"]
        core.require(name == prepared_case["name"] == prepared["name"] == actions["name"] == record["name"], "Bias world order mismatch")
        core.require(source_case["world"] == prepared["world"] and source_case["features"] == prepared["features"], "Bias reference world/feature pin mismatch")
        core.require(set(actions["actions"]) == set(labels) and set(record["laws"]) == set(core.LAWS), "Bias action or law labels differ")
        world_names.append(name)
        for label in labels:
            selected = bytes.fromhex(actions["actions"][label])
            core.require(len(selected) == len(prepared["keys"]) and all(action < 6 for action in selected), "Bias action vector dimensions differ")
            action_streams[label].extend(selected)
        for law in core.LAWS:
            core.require(set(record["laws"][law]) == set(labels), "Bias PMF policy labels differ")
            for label in labels:
                saved = record["laws"][law][label]
                payoff = {Fraction(reward): Fraction(mass) for reward, mass in saved["payoff"]}
                core.require(len(payoff) == len(saved["payoff"]) and core.exact_sum(payoff.values()) == 1, "Bias per-world PMF normalization failure")
                core.require(all(-3 <= reward <= 1 and mass > 0 for reward, mass in payoff.items()), "Invalid bias payoff support")
                core.require(core.exact_sum(reward * mass for reward, mass in payoff.items()) == Fraction(saved["mean"]), "Bias per-world mean mismatch")
                calls = Fraction(saved["calls"])
                core.require(1 <= calls <= 7, "Bias calls outside support")
                call_values[law][label].append(calls / core.WORLD_COUNT)
                for reward, mass in payoff.items():
                    pools[law][label][reward] += mass / core.WORLD_COUNT
    core.require(len(set(world_names)) == core.WORLD_COUNT and all(len(values) == core.STATE_COUNT for values in action_streams.values()), "Bias world/state count mismatch")
    metrics, cdf_details, decisions = {}, {}, {}
    for law in core.LAWS:
        metrics[law], cdf_details[law] = {}, {}
        for label in labels:
            metrics[law][label], cdf_details[law][label] = core.cdf_metrics(pools[law][label], core.exact_sum(call_values[law][label]), eta)
            for metric in core.METRICS:
                core.verify_scalar(metrics[law][label][metric], completed["evaluation"]["metrics"][law][label][metric])
        decisions[law] = {baseline: {label: core.budgets(metrics[law][label], metrics[law][baseline]) for label in labels} for baseline in core.BASELINES}
        core.require(decisions[law] == completed["evaluation"]["budgets"][law], "Bias budget decisions differ")
    action_checks = {}
    for name in base_names:
        pin = protocol["expected_actions"][name]
        expected, unused_pin = core.read_bytes(core.member_path(source_root, pin["file"]), pin)
        actual = bytes(action_streams[name + "__budget_bias"])
        core.require(len(expected) == len(actual) == core.STATE_COUNT, "Bias expected action length differs")
        mismatch = sum(left != right for left, right in zip(expected, actual, strict=True))
        core.require(mismatch == completed["real_affine_action_mismatches"][name], "Bias mismatch count differs")
        if mismatch == 0:
            for metric in core.METRICS:
                core.verify_scalar(metrics["learned"][name + "__budget_bias"][metric], searches[name]["chosen"]["metrics"][metric])
        action_checks[name] = {"expected": pin, "actual": core.identity(actual), "mismatch_count": mismatch}
        edit_checks[name]["observed_F64_call_changes"] = {law: core.scalar(metrics[law][name + "__budget_bias"]["calls"] - metrics[law][name + "__base"]["calls"]) for law in core.LAWS}
    core.read_bytes(run_root / "RESULT.private.json", result_identity)
    core.read_bytes(run_root / "FAMILY_BEFORE_EVALUATION.json", family_identity)
    return {"schema": "independent-budget-bias-result-review-v1", "completed": True,
            "worlds": core.WORLD_COUNT, "augmented_states": core.STATE_COUNT, "labels": labels, "laws": list(core.LAWS),
            "metrics": {law: {label: {metric: core.scalar(value) for metric, value in values.items()} for label, values in candidates.items()} for law, candidates in metrics.items()},
            "CDF_details": cdf_details, "budgets": decisions, "bias_edits": edit_checks, "action_checks": action_checks,
            "parameter_identities": parameter_pins, "unique_parameter_vectors": len({entry["sha256"] for entry in parameter_pins.values()}),
            "identities": {"preflight": preflight_identity, "validation_INTENT": intent_identity, "source_INTENT": source_intent_identity,
                           "family": family_identity, "source_family": source_family_identity, "parent_failure": failure_identity, "completed_RESULT": result_identity,
                           "action_manifest": action_manifest_identity, "PMF_manifest": pmf_manifest_identity, "reference": reference["identities"]},
            "parent_failure_preserved": True, "source_parameters_unchanged": True, "new_searches": 0, "new_fits": 0, "Actor_calls": 0, "new_entropy": 0,
            "pathwise_theorem_scope": "Exact real-affine scores on the declared inward tau interval; no universal F64 monotonicity claim",
            "call_verification_scope": "Exact aggregation of pinned saved per-world expected calls under both laws; no new path replay",
            "population_or_fresh2_claim": False}


def main():
    parser = argparse.ArgumentParser(description="Reuse the pinned independent CDF core for frozen bias validation outcomes; stdout only.")
    for name in ("run", "source", "reference", "preflight"):
        parser.add_argument("--" + name, type=Path, required=True)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (20, 22))
    signal.signal(signal.SIGXCPU, core.interrupted)
    signal.signal(signal.SIGALRM, core.interrupted)
    signal.alarm(60)
    sys.set_int_max_str_digits(200000)
    try:
        summary = verify(options)
    except Exception as error:
        summary = {"completed": False, "error_type": type(error).__name__, "error": str(error), "original_files_modified": False}
    finally:
        signal.alarm(0)
    summary["CPU_seconds_total"] = time.process_time()
    summary["verifier_source"] = core.identity(Path(__file__).read_bytes())
    summary["independent_CDF_core_sha256"] = CORE_SHA256
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if summary["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
