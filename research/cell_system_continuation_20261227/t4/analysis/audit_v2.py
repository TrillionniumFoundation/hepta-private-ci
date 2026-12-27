"""Independently audit every retained T4 native call, parameter chain and score."""
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
import tarfile

S = 1 << 32
MIN, MAX = -(1 << 63), (1 << 63) - 1


def load(path):
    return json.loads(path.read_text())


def integer_delta(args):
    def multiply(a, b):
        value = (abs(a * b) // S) * (-1 if (a < 0) != (b < 0) else 1)
        assert MIN <= value <= MAX
        return value
    e, m, eta, scale, lo, hi = args
    return max(lo, min(hi, multiply(multiply(multiply(e, m), eta), scale)))


def objective(theta, world, horizon):
    next_values = world["terminal"][:]
    for _ in range(horizon):
        values = []
        for state in range(2):
            p = (1 + theta[state]) / 2
            probabilities = [1 - p, p]
            reward = sum(probabilities[a] * world["reward"][state][a] for a in range(2))
            continuation = sum(probabilities[a] * sum(
                world["transition"][state][a][n] * next_values[n] for n in range(2))
                for a in range(2))
            values.append(reward + world["beta"] * continuation
                          + world["gamma"] * continuation ** 2)
        next_values = values
    return sum(world["initial"][s] * next_values[s] for s in range(2))


def main(root, destination):
    out = root / "hepta_t4_payload/results"
    protocol = load(root / "hepta_t4_payload/PROTOCOL.json")
    result = load(out / "RESULT.json")
    fits = load(out / "FIT_RESULTS.json")
    native = load(out / "NATIVE_RECEIPT.json")
    curves = [json.loads(line) for line in (out / "TRAINING_CURVES.jsonl").read_text().splitlines()]
    journal_bytes = (out / "NATIVE_CALLS.jsonl").read_bytes()
    journal = [json.loads(line) for line in journal_bytes.splitlines()]
    count = protocol["expected_native_calls"]
    assert count == 9216 and len(journal) == count * 2 and len(curves) * 2 == count
    assert native["calls"] == count and native["mismatches"] == 0
    assert native["journal"]["intent_sequences"] == native["journal"]["validated_return_sequences"] == count
    assert native["journal"]["all_intents_completed"] is True
    assert native["journal"]["bytes"] == len(journal_bytes)
    assert native["journal"]["sha256"] == hashlib.sha256(journal_bytes).hexdigest()
    trace = hashlib.sha256()
    chains, steps, initial = {}, {}, {}
    bound = protocol["parameter_bound_q32"]
    previous_clock = -1
    for index, row in enumerate(curves):
        key = (row["seed"], row["method"])
        expected_previous = chains.get(key, [0, 0])
        assert row["parameters_q32"] == expected_previous
        assert row["iteration"] == steps.get(key, 0)
        assert row["native_wrapper_input"] == [-g for g in row["gradient"]]
        for coordinate in range(2):
            call = index * 2 + coordinate
            intent, response = journal[2 * call:2 * call + 2]
            assert intent["sequence"] == response["sequence"] == call + 1
            assert intent["phase"] == "intent" and response["phase"] == "returned"
            assert previous_clock <= intent["monotonic_ns"] <= response["monotonic_ns"]
            previous_clock = response["monotonic_ns"]
            expected_args = [round(row["native_wrapper_input"][coordinate] * S), -S,
                             protocol["learning_rate_q32"], S,
                             -protocol["delta_bound_q32"], protocol["delta_bound_q32"]]
            assert intent["arguments"] == expected_args
            assert all(type(value) is int and MIN <= value <= MAX for value in expected_args)
            actual = integer_delta(expected_args)
            assert actual == intent["expected"] == response["value"] == row["native_delta_q32"][coordinate]
            trace.update((json.dumps([expected_args, actual], separators=(",", ":")) + "\n").encode())
        expected_next = [max(-bound, min(bound, expected_previous[i] + row["native_delta_q32"][i]))
                         for i in range(2)]
        assert row["next_parameters_q32"] == expected_next
        assert row["gradient_dot_reference"] == sum(row["gradient"][i] * row["reference_gradient"][i] for i in range(2))
        assert row["reference_dot_actual_update"] == sum(row["reference_gradient"][i]
                    * (expected_next[i] - expected_previous[i]) / S for i in range(2))
        chains[key] = expected_next
        steps[key] = row["iteration"] + 1
        if row["iteration"] == 0:
            initial[key] = row
    assert trace.hexdigest() == native["trace_sha256"]
    keys = {(seed, method) for seed in protocol["replicate_seeds"] for method in protocol["methods"]}
    assert set(chains) == set(steps) == keys and len(fits) == len(keys) == 96
    assert all(value == protocol["iterations"] for value in steps.values())
    assert {(fit["seed"], fit["method"]) for fit in fits} == keys
    fitted = {(fit["seed"], fit["method"]): fit for fit in fits}
    for key in keys:
        assert fitted[key]["parameters_q32"] == chains[key]
        assert fitted[key]["parameters"] == [x / S for x in chains[key]]
    assessment = load(out / "ASSESSMENT_INPUTS.json")
    score_errors = []
    for row in result["families"]:
        worlds = assessment[str(row["seed"])]
        assert len(worlds) == protocol["assessment_worlds"]
        initial_value = statistics.mean(objective((0, 0), w, protocol["horizon"]) for w in worlds)
        score_errors.append(abs(initial_value - row["initial_ndu"]))
        for method, report in row["methods"].items():
            theta = fitted[(row["seed"], method)]["parameters"]
            value = statistics.mean(objective(theta, w, protocol["horizon"]) for w in worlds)
            score_errors.extend([abs(value - report["ndu"]),
                                 abs(value - initial_value - report["gain_over_initial"])])
    assert max(score_errors) < 1e-12
    ratios, cosines = [], []
    for seed in protocol["replicate_seeds"]:
        exact = initial[(seed, "recursive")]["gradient"]
        unit = initial[(seed, "unit")]["gradient"]
        for method in protocol["methods"]:
            assert initial[(seed, method)]["reference_gradient"] == initial[(seed, "recursive")]["reference_gradient"]
        en, un = math.hypot(*exact), math.hypot(*unit)
        assert en > 0 and un > 0
        ratios.append(un / en)
        cosines.append(sum(exact[i] * unit[i] for i in range(2)) / (en * un))
    archive = root / "hepta_t4_artifacts.tar.gz"
    with tarfile.open(archive, "r:gz") as packed:
        raw = {member.name: packed.extractfile(member).read() for member in packed.getmembers() if member.isfile()}
    manifest = json.loads(raw["OUTPUT_MANIFEST.json"])
    assert set(manifest) == set(raw) - {"OUTPUT_MANIFEST.json"}
    for name, expected in manifest.items():
        assert len(raw[name]) == expected["bytes"] and hashlib.sha256(raw[name]).hexdigest() == expected["sha256"]
    record = {"schema": "hepta.cell.T4.independent-record-audit.v1", "passed": True,
        "native_calls_reconstructed": count, "curve_rows": len(curves), "parameter_chains": len(chains),
        "all_intents_and_validated_returns_paired": True, "native_trace_sha256": trace.hexdigest(),
        "maximum_independent_assessment_residual": max(score_errors),
        "archive_manifest_rows_verified": len(manifest),
        "archive": {"bytes": archive.stat().st_size, "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()},
        "posthoc_initial_point_diagnostics": {"not_preregistered_endpoint": True,
            "same_parameters_and_reference_across_arms": True,
            "unit_to_recursive_gradient_norm_ratio": {"minimum": min(ratios), "mean": statistics.mean(ratios), "maximum": max(ratios)},
            "unit_vs_recursive_cosine": {"minimum": min(cosines), "mean": statistics.mean(cosines), "maximum": max(cosines)},
            "causal_direction_vs_step_size_confound_resolved": False},
        "native_reexecution_performed": False, "training_rerun_performed": False,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    destination.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
    print(json.dumps(record, sort_keys=True, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
