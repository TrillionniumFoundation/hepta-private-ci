"""Independent native integer oracle and causal receiver arithmetic review.

Does not import the HIA preparer, verifier, or causal decoder probe. The native
observations are retained tool results, not reruns of native machine code here.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fraction(encoded):
    return F(int(encoded["numerator"]), int(encoded["denominator"]))


def integer_force(value):
    scale = 2**24
    low, high, left, right = [round(v * scale) for v in (-1., .3, -.12, .2)]
    bounded = min(max(value, low), high)
    values = []
    for delta, width in ((max(left - bounded, 0), left - low),
                         (max(bounded - right, 0), high - right)):
        t = delta * scale // width
        square = t * t // scale
        cube = square * t // scale
        values.append(min(max(3 * square - 2 * cube, 0), scale))
    return 4 * (values[0] - values[1])


def execute_core(program, argument):
    fun = program["functions"][0]
    values = {fun["params"][0]["name"]: argument}
    block = fun["blocks"][0]
    for instruction in block["ops"]:
        op = instruction["op"]
        args = [values[k] for k in instruction["args"]]
        if op == "const":
            result = instruction["attrs"]["value"]
        elif op == "select":
            result = args[1] if args[0] else args[2]
        elif op == "compare.lt":
            result = args[0] < args[1]
        elif op == "compare.gt":
            result = args[0] > args[1]
        elif op == "int.sub.checked":
            result = args[0] - args[1]
        elif op == "int.mul.checked":
            result = args[0] * args[1]
        elif op == "int.div.checked":
            assert args[0] >= 0 and args[1] > 0
            result = args[0] // args[1]
        else:
            raise ValueError(op)
        assert -(2**63) <= result < 2**63
        values[instruction["out"][0]["name"]] = result
    return values[block["term"]["values"][0]]


def native_review():
    base = ROOT / "hia"
    names = ["restoring_q24.core.json", "workload.json", "native_measurements.json"]
    core, workload, measured = [json.loads((base / name).read_text()) for name in names]
    assert digest(base / "workload.json") == measured["workload_artifact"]["sha256"]
    count, mismatches = len(workload["cases"]), []
    for i, case in enumerate(workload["cases"]):
        x = case["arguments"][0]
        expected = integer_force(x)
        assert execute_core(core, x) == expected
        assert case["expected"] == {"status": "returned", "values": [expected]}
        for side in ("baseline", "candidate"):
            report = measured["native_runs"][side]["normal"]["report"]
            assert report["complete"] and report["completed_cases"] == count
            assert report["planned_cases"] == len(report["observations"]) == count
            assert report["artifact_sha256"] == measured["native_artifact"]["sha256"]
            row = report["observations"][i]
            if row["status"] != "returned" or row["values"] != [expected] or row["mismatch"]:
                mismatches.append([side, i])
    assert not mismatches
    return {"source_sha256": {name: digest(base / name) for name in names},
            "cases": count, "actual_native_runs": 2, "mismatches": mismatches,
            "core_integer_semantics_and_independent_oracle_agree": True,
            "oracle_uses_no_candidate_native_returns": True,
            "native_execution_rerun_by_this_script": False,
            "source_to_machine_tool_identity_review": "Separate runtime receipts must bind the source and emitted native artifact; this arithmetic check alone does not prove that link.",
            "same_artifact_timing_is_not_an_optimization_comparison": True}


def native_identity_review():
    base = ROOT / "hia"
    operations = json.loads((base / "hia_operations.json").read_text())
    entries = {row["tag"]: row for row in operations["operations"]}
    request = {name: row["request"] for name, row in entries.items()}
    response = {}
    for name, row in entries.items():
        reply = row["observed_worker"]["response"]
        assert row["observed_worker"]["complete"] and reply["status"] == "completed"
        response[name] = reply["result"]
    source = (base / "restoring_q24.core.json").read_bytes()
    assert request["source"]["source"]["text"].encode() == source
    assert response["source"]["artifact"]["sha256"] == hashlib.sha256(source).hexdigest()
    assert request["candidate"]["change"]["source"] == response["source"]["artifact"]
    canonical = json.dumps(json.loads(source), sort_keys=True, separators=(",", ":")).encode()
    core_sha = hashlib.sha256(canonical).hexdigest()
    candidate = response["candidate"]["candidate"]
    assert candidate["sha256"] == core_sha
    assert request["admission"]["candidate"] == candidate == request["emit"]["candidate"]
    admission = response["admission"]["checks"][0]
    assert admission["claim"] == "core_admission" and admission["status"] == "proved"
    native = response["emit"]["native_artifact"]
    build = json.loads((base / "build_receipt.sanitized.json").read_text())
    content = build["content"]
    assert build["original_artifact"] == response["emit"]["build_receipt"]
    assert content["core_sha256"] == content["native_build"]["input_sha256"] == core_sha
    assert content["native_artifact"] == native
    assert content["native_build"]["artifact_sha256"] == native["sha256"]
    assert request["encoding"]["subject"]["native_artifact"] == native
    encoding = response["encoding"]["checks"][0]
    assert encoding["claim"] == "encoding_check" and encoding["status"] == "proved"
    assert request["evaluate"]["baseline_artifact"] == request["evaluate"]["candidate_artifact"] == native
    evaluation = json.loads((base / "evaluation_receipt.json").read_text())
    measured = json.loads((base / "native_measurements.json").read_text())
    assert evaluation["baseline_artifact"] == evaluation["candidate_artifact"] == native
    assert measured["native_artifact"] == native
    assert measured["measurement_artifact"] == evaluation["measurements"] == response["evaluate"]["measurements"]
    assert measured["workload_artifact"] == response["workload"]["artifact"] == request["context"]["workload"]
    assert evaluation["outcome"] == "unchanged" and evaluation["planned_workload_complete"]
    return {"source_bytes_sha256": hashlib.sha256(source).hexdigest(),
            "canonical_core_sha256": core_sha,
            "canonical_difference_is_only_trailing_newline": source == canonical + b"\n",
            "native_image_sha256": native["sha256"],
            "object_sha256": content["object_sha256"],
            "machine_text_sha256": content["native_build"]["machine_text_sha256"],
            "operation_input_output_identities_consistent": True,
            "measurement_artifact_sha256": evaluation["measurements"]["sha256"],
            "full_measurement_bytes_rehashed_here": False,
            "raw_machine_bytes_rehashed_here": False,
            "encoding_scope": encoding["domain"],
            "not_an_independent_core_to_ISA_refinement": True,
            "source_sha256": {name: digest(base / name) for name in
                ("hia_operations.json", "build_receipt.sanitized.json", "evaluation_receipt.json")}}


def causal_review():
    base = ROOT / "theory"
    protocol = json.loads((base / "causal_decode_protocol.json").read_text())
    result = json.loads((base / "causal_decode_v1.json").read_text())
    wire = json.loads((base / "causal_wire_bounds_v1.json").read_text())
    assert digest(base / "causal_decode_protocol.json") == result["protocol_sha256"]
    assert digest(base / "causal_decode_probe.py") == result["source_sha256"]
    eta, horizon = protocol["eta"], protocol["period"]
    modes = np.array([-1j * protocol["margin"]["sin_harmonic_1"],
                      protocol["margin"]["cos_harmonic_3"]])
    freq = 2 * np.pi * np.array([1, 3]) / horizon
    center = protocol["margin"]["constant"]
    nodes, weights = np.polynomial.legendre.leggauss(512)
    times = horizon * (nodes + 1) / 2
    waves = np.exp(1j * times[:, None] * freq)
    x = center + (waves * modes).real.sum(1)
    rows = []
    for alpha in protocol["receiver_rates"]:
        q0 = (alpha * protocol["initial_adaptation"] / eta
              + (1 - alpha / eta) * protocol["initial_receiver_state"]) / 2
        filtered = alpha * modes / (alpha + 1j * freq)
        q = (center + (waves * filtered).real.sum(1)
             + (q0 - center - filtered.real.sum()) * np.exp(-alpha * times))
        rms = float(np.sqrt(np.dot(weights, (q - x)**2) / 2))
        original = next(r for r in result["records"] if r["receiver_rate"] == alpha and r["case"] == "clean")
        expected = original["quadratures"][-1]["clean_bias_rms"]
        assert abs(rms - expected) < 1e-12
        for record in [r for r in result["records"] if r["receiver_rate"] == alpha]:
            assert record["inverse_coordinate_noise_gain_upper"] == max(1, alpha / eta) / 2
            for row in record["quadratures"]:
                assert row["margin_rms_error"] <= row["total_budget_binary64_before_slack"] + 1e-9
                assert row["output_noise_rms"] <= row["message_noise_budget"] + 1e-9
        rows.append({"alpha": alpha, "clean_rms_independent_order512": rms,
                     "reported_clean_rms": expected, "absolute_difference": abs(rms - expected)})
    intervals = wire["contract"]["receiver_state_interval"]
    low, high = map(fraction, intervals)
    corners = [r * z / 2 + (1 - r) * w / 2
               for r in (F(0), F(3)) for z in (low, high) for w in (low, high)]
    bounds = wire["bounds"]
    assert min(corners) == fraction(bounds["decoded_output_lower"])
    assert max(corners) == fraction(bounds["decoded_output_upper"])
    assert fraction(bounds["decoded_coupling_input_abs"]) < fraction(bounds["old_coupling_input_abs"])
    assert fraction(bounds["selected_step"]) <= fraction(bounds["augmented_forward_euler_step_max"])
    return {"clean_cases": rows, "reported_noise_inequalities_rechecked": 24,
            "exact_rational_wire_corners_agree": True, "network_ratio_upper": 3,
            "alpha8_is_outside_network_connection_contract": 8 / eta > 3,
            "same_receiver_initial_state_required": True,
            "probe_uses_analytic_ideal_inverse_feedback": True,
            "saturation_not_globally_C1": True,
            "source_sha256": {name: digest(base / name) for name in
                ("causal_decode_protocol.json", "causal_decode_probe.py", "causal_decode_v1.json",
                 "causal_wire_bounds.py", "causal_wire_bounds_v1.json")}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = {"schema": "hcsn-independent-native-causal-review-v2", "pass": True,
              "hia": native_review(), "hia_identity": native_identity_review(),
              "causal": causal_review(), "reviewer_sha256": digest(Path(__file__))}
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
