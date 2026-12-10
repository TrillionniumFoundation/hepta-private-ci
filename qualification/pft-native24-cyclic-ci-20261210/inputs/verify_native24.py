#!/usr/bin/env python3
"""Audit saved actual-neuron-crate outputs against physical and research receipts."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def q(bits):
    value = struct.unpack(">d", bytes.fromhex(bits))[0]
    assert math.isfinite(value)
    return Fraction.from_float(value)


def norm_upper(squared):
    scale = 1 << 128
    n = math.isqrt(squared.numerator * scale * scale // squared.denominator)
    if Fraction(n * n, scale * scale) < squared:
        n += 1
    return Fraction(n, scale)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", required=True)
    ap.add_argument("--result-dir", required=True)
    ap.add_argument("--owner0", required=True)
    ap.add_argument("--owner1", required=True)
    ap.add_argument("--research-result", required=True)
    ap.add_argument("--expected-source-freeze", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    export_path = Path(args.export)
    export = json.loads(export_path.read_text())
    result_dir = Path(args.result_dir)
    receipt_path = result_dir / "HOST_RECEIPT.json"
    receipt = json.loads(receipt_path.read_text())
    owners = [json.loads(Path(path).read_text()) for path in [args.owner0, args.owner1]]
    research = json.loads(Path(args.research_result).read_text())
    assert sha(args.research_result) == "aaf1d53ca93f6ddb05c516b31053080dbbfa083b920ac19f4b7828af3738b980"
    assert [sha(path) for path in [args.owner0, args.owner1]] == export["owner_result_sha256"]
    assert receipt["schema"] == "hepta.native24-cyclic.actual-crate-cold-host.v1"
    assert receipt["completed"] and receipt["negative_controls_passed"]
    assert receipt["source_and_artifacts_unchanged_after_run"]
    assert receipt["source_freeze_sha256"] == args.expected_source_freeze
    assert receipt["artifact_export_sha256"] == sha(export_path)
    assert receipt["new_native_upper_calls"] == 30 and receipt["new_cyclic_outputs"] == 15
    commands = {entry["label"]: entry for entry in receipt["commands"]}
    for label in ["changed_weight", "truncated", "swapped_owner_pins"]:
        entry = commands[label]
        assert entry["exit_code"] == 2 and entry["stdout_bytes"] == 0
        for stream in ["stdout", "stderr"]:
            assert entry[f"{stream}_sha256"] == sha(result_dir / f"{label}.{stream}")
    assert research["physical_session"] == export["session_id"]
    assert research["owner_result_sha256"] == export["owner_result_sha256"]
    assert [c["name"] for c in export["cases"]] == ["axis", "alternating", "mixed"]
    tau = Fraction(1, 10**13)
    contexts = [[0, 0], [1, 0], [0, 1], [1, 1], [2, 0]]
    cases = []
    all_pass = True
    all_parity = True
    strict_containment = True
    max_error_upper = Fraction(0)
    for index, meta in enumerate(export["cases"]):
        name = meta["name"]
        path = result_dir / f"{name}.stdout"
        actual = json.loads(path.read_text())
        assert commands[name]["exit_code"] == 0 and commands[name]["stderr_bytes"] == 0
        assert commands[name]["stdout_sha256"] == sha(path)
        assert actual["schema"] == "hepta.neuron.native24-cyclic.cold.v1"
        assert actual["profile_sha256"] == export["profile_sha256"]
        assert actual["artifact_sha256"] == meta["sha256"]
        assert actual["session_id"] == export["session_id"]
        assert actual["physical_source_sha256"] == export["physical_source_sha256"]
        assert actual["owner_result_sha256"] == export["owner_result_sha256"]
        assert actual["boundary_sha256"] == meta["boundary_sha256"]
        assert actual["new_native_upper_calls"] == 10 and actual["new_cyclic_outputs"] == 5
        assert actual["new_inverse_solves"] == actual["new_weight_updates"] == 0
        assert actual["production_adoption"] is False
        assert actual["process_id"] == receipt["cold_process_ids"][index]
        model_path = export_path.parent / meta["file"]
        model = model_path.read_bytes()
        assert len(model) == 248 and model[:8] == b"HCSNCY01"
        assert sha(model_path) == meta["sha256"]
        pins = [export["profile_sha256"], export["session_id"], export["physical_source_sha256"],
                *export["owner_result_sha256"], meta["boundary_sha256"]]
        assert model[8:200] == b"".join(bytes.fromhex(pin) for pin in pins)
        physical = [owner["cases"][index] for owner in owners]
        expected_bits = [bit for case in physical for bit in case["final_parameter_bits"]]
        assert actual["loaded_weight_bits"] == meta["weights_bits"] == expected_bits
        assert model[200:] == b"".join(bytes.fromhex(bit) for bit in expected_bits)
        boundary_path = export_path.parent / meta["boundary_file"]
        assert sha(boundary_path) == meta["boundary_sha256"]
        boundary = json.loads(boundary_path.read_text())
        assert boundary["name"] == name and boundary["contexts"] == contexts
        assert boundary["physical_session"] == export["session_id"]
        assert boundary["target_bits"] == meta["target_bits"] == physical[0]["target_bits"]
        assert boundary["exact_prerounding_target"] == meta["exact_prerounding_target"] == physical[0]["exact_prerounding_target"]
        assert research["cases"][index]["name"] == name
        assert len(actual["contexts"]) == 5
        square = Fraction(0)
        pre_square = Fraction(0)
        model_square = Fraction(0)
        rows = []
        for j, row in enumerate(actual["contexts"]):
            assert row["context_index"] == j and row["context"] == contexts[j]
            assert len(row["cells"]) == 2
            prior = research["cases"][index]["contexts"][j]
            parity = row["output_bits"] == prior["output_bits"]
            for owner, cell in enumerate(row["cells"]):
                assert cell["owner"] == owner
                for key in ["eta_bits", "tanh_bits", "drift_bits", "probability_bits"]:
                    q(cell[key])
                    parity &= cell[key] == prior["cells"][owner][key]
            all_parity &= parity
            output = q(row["output_bits"])
            assert 0 <= output <= 1
            residual = output - q(meta["target_bits"][j])
            pre_residual = output - Fraction(meta["exact_prerounding_target"][j])
            lo, hi = map(Fraction, physical[0]["states"][-1]["owner_state"]["outputs"][j])
            assert lo <= hi
            distance = max(lo - output, output - hi, Fraction(0))
            error_upper = max(abs(output - lo), abs(output - hi))
            strict_containment &= distance == 0
            max_error_upper = max(max_error_upper, error_upper)
            square += residual**2
            pre_square += pre_residual**2
            model_square += error_upper**2
            rows.append({"context_index": j, "all_scalar_bits_match_research": parity,
                "output_bits": row["output_bits"], "target_offset_exact": str(residual),
                "prerounding_target_offset_exact": str(pre_residual),
                "distance_to_strict_oracle_interval_exact": str(distance),
                "model_error_upper_exact": str(error_upper)})
        passed = square <= tau**2 and pre_square <= tau**2
        all_pass &= passed
        cases.append({"name": name, "passed_original_tau": passed, "rows": rows,
            "target_norm_upper_exact": str(norm_upper(square)),
            "target_norm_upper_approx": float(norm_upper(square)),
            "prerounding_target_norm_upper_exact": str(norm_upper(pre_square)),
            "prerounding_target_norm_upper_approx": float(norm_upper(pre_square)),
            "model_error_vector_norm_upper_exact": str(norm_upper(model_square)),
            "model_error_vector_norm_upper_approx": float(norm_upper(model_square))})
    summary = {"schema": "hepta.native24-cyclic.actual-crate-output-audit.v1",
        "passed": all_pass and all_parity, "all_cases_pass_original_tau": all_pass,
        "all_135_kernel_scalar_bits_match_executed_research": all_parity,
        "strict_terminal_oracle_interval_containment": strict_containment,
        "all_18_final_weight_bits_preserved": True, "terminal_outputs": 15,
        "new_actual_crate_native_upper_calls": 30, "negative_cold_controls": 3,
        "source_freeze_sha256": args.expected_source_freeze,
        "artifact_export_sha256": sha(export_path), "host_receipt_sha256": sha(receipt_path),
        "research_reference_sha256": sha(args.research_result),
        "maximum_model_error_upper_exact": str(max_error_upper),
        "maximum_model_error_upper_approx": float(max_error_upper),
        "cases": cases, "new_scientific_evaluations_by_verifier": 0,
        "production_adoption": False,
        "scope": "Saved actual-crate cold outputs plus source-bound host receipt; trusted host/tool evidence, no hardware attestation."}
    Path(args.out).write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "cases"}, indent=2))
    if not summary["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
