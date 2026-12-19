"""Audit saved HAR V1 qualification arrays without importing scientific code."""

import argparse
import json
from pathlib import Path

import numpy as np

from audit_common import Audit, error_record, file_hash, finite_nonnegative
from population_reference import expected_panel, reference

PROTOCOL_SHA = "5444df4f26af66d2384780414ea056043eb9ee461740169fe0ded6a5bfa311ce"
MANIFEST_SHA = "0957f479930767c4ab49eac222ae3b3ae55f33ccbf26d0d95d6e00aace7763ae"


def population(audit, record, arrays, panel, protocol, dtype, device):
    prefix = dtype + "_" + device
    physical = arrays[prefix + "_parameters"]
    rounded = panel.astype(dtype).astype(np.float64)
    audit.check(prefix + ":physical_parameters", np.array_equal(physical, rounded))
    independent_values, independent_jacobian = reference(
        physical, protocol["horizon"], protocol["reset_margin"])
    checks = {}
    for name, suffix, independent in (("values", "reference", independent_values),
                                       ("jacobian", "reference_jacobian", independent_jacobian)):
        actual, saved_reference = arrays[prefix + "_" + name], arrays[prefix + "_" + suffix]
        audit.check(prefix + ":shape:" + name,
                    actual.shape == independent.shape and saved_reference.shape == independent.shape)
        independent_error = error_record(saved_reference, independent, protocol["tolerances"]["float64_" + name])
        audit.check(prefix + ":independent_reference:" + name, independent_error["passed"],
                    details=independent_error)
        checks[name] = error_record(actual, saved_reference, protocol["tolerances"][dtype + "_" + name])
        audit.equal(prefix + ":reported_errors:" + name, record["checks"][name], checks[name])
    values = arrays[prefix + "_values"]
    tolerance = protocol["tolerances"]["domain_absolute"]
    domain = bool(np.all(values >= -tolerance)
                  and np.all(values[:, 0] <= 2 + tolerance)
                  and np.all(values[:, 1] <= 1 + tolerance)
                  and np.all(values[:, 2] <= 5 + tolerance)
                  and np.all(protocol["horizon"] * values[:, 3] <= 5.1 + tolerance))
    checks["domain"] = {"passed": domain}
    audit.equal(prefix + ":reported_domain", record["checks"]["domain"], checks["domain"])
    passed = all(row["passed"] for row in checks.values())
    audit.equal(prefix + ":reported_case_decision", record["passed"], passed)
    return passed


def classifier(audit, record, protocol):
    flat_count = 1152 * 88 + 88 + 2 * 88 + 88 * 6 + 6
    transformer_count = (9 * 96 + 96 + 128 * 96 + 3 * 96 * 96 + 3 * 96
                         + 96 * 96 + 96 + 96 * 288 + 288 + 288 * 96 + 96
                         + 4 * 96 + 96 * 6 + 6)
    counts = {"hcsn": flat_count, "gelu": flat_count, "lif": flat_count,
              "transformer": transformer_count}
    rows = record["models"]
    audit.equal(record["case"] + ":model_order", [row["model"] for row in rows], list(counts))
    decisions = []
    for row in rows:
        name = record["case"] + ":" + row["model"]
        audit.equal(name + ":parameter_count", row["parameter_count"], counts[row["model"]], "static-arithmetic")
        audit.check(name + ":finite_claim_is_boolean", type(row["finite"]) is bool, "receipt-consistency")
        passed = bool(row["finite"] and row["shape"] == [protocol["classifier_gate"]["synthetic_batch_size"], 6])
        audit.equal(name + ":reported_decision", row["passed"], passed)
        decisions.append(passed)
    shared = record["shared_flat_initialization"]
    audit.check(record["case"] + ":initialization_claim_is_boolean", type(shared) is bool, "receipt-consistency")
    passed = bool(shared and all(decisions))
    audit.equal(record["case"] + ":reported_group_decision", record["passed"], passed)
    return passed


def verify(protocol_path, artifacts, output):
    audit = Audit("Independent saved-array arithmetic and receipt consistency; no Torch, model replay, training or new qualification trajectories.")
    audit.report["limitations"].append(
        "Classifier logits, parameter gradients and initial tensors were not saved by V1. Their finite/shared-initialization assertions can only be checked for receipt consistency, shape and static parameter counts; this audit does not independently recompute those tensors.")
    audit.report["scientific_gate_recomputed"] = None
    try:
        summary_path, arrays_path = artifacts / "summary.json", artifacts / "qualification_arrays.npz"
        summary = json.loads(summary_path.read_text())
        protocol = audit.identity(protocol_path.parent, protocol_path, summary)
        audit.equal("published_v1_protocol", file_hash(protocol_path), PROTOCOL_SHA, "identity")
        audit.equal("published_v1_manifest", summary["source_manifest_sha256"], MANIFEST_SHA, "identity")
        audit.equal("model_source", summary["model_sha256"], file_hash(protocol_path.parent / "model.py"), "identity")
        audit.report["artifact_sha256"] = {"summary.json": file_hash(summary_path),
                                           "qualification_arrays.npz": file_hash(arrays_path)}
        with np.load(arrays_path, allow_pickle=False) as archive:
            arrays = {key: archive[key] for key in archive.files}
        panel = expected_panel(protocol)
        audit.equal("panel_count_from_protocol", len(panel), 203, "static-arithmetic")
        audit.equal("reported_panel_count", summary["panel_size"], len(panel))
        audit.check("saved_panel", np.array_equal(arrays["panel_float64"], panel))
        expected = [("population", *item) for item in protocol["dtype_devices"]]
        expected += [("classifier", *item) for item in protocol["classifier_gate"]["dtype_devices"]]
        expected_labels = ["_".join(case) for case in expected]
        records = summary["records"]
        audit.equal("case_order_prefix", [row["case"] for row in records], expected_labels[:len(records)])
        audit.check("case_count_bounded", len(records) <= len(expected), "receipt-consistency")
        if summary["complete"]:
            audit.equal("completed_case_count", len(records), len(expected))
        decisions = []
        for (kind, dtype, device), record in zip(expected, records):
            if record["status"] == "evaluated":
                passed = (population(audit, record, arrays, panel, protocol, dtype, device)
                          if kind == "population" else classifier(audit, record, protocol))
            else:
                audit.check(record["case"] + ":negative_status",
                            record["status"] in ("unavailable", "failed"), "receipt-consistency")
                audit.equal(record["case"] + ":negative_decision", record["passed"], False)
                if record["status"] == "failed":
                    audit.check(record["case"] + ":failure_recorded",
                                bool(record.get("exception_type")) and isinstance(record.get("exception"), str),
                                "receipt-consistency")
                passed = False
            decisions.append(passed)
        gate = bool(summary["complete"] and len(records) == len(expected)
                    and summary.get("frozen_identity_after", False) and all(decisions))
        audit.equal("reported_overall_decision", summary["passed"], gate)
        audit.check("nonnegative_elapsed", finite_nonnegative(summary["elapsed_seconds"]), "receipt-consistency")
        audit.report["scientific_gate_recomputed"] = gate
        audit.report["qualification_complete"] = bool(summary["complete"])
        audit.report["unobserved_cases"] = expected_labels[len(records):]
    except Exception as error:
        audit.check("audit_completed_without_exception", False, "audit-execution",
                    {"type": type(error).__name__, "message": str(error)})
    audit.report["verifier_sha256"] = {name: file_hash(Path(__file__).parent / name)
                                      for name in ("verify_qualification.py", "audit_common.py", "population_reference.py")}
    return audit.finish(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = verify(args.protocol.resolve(), args.artifacts, args.output)
    print(json.dumps({key: report[key] for key in ("record_integrity_passed", "scientific_gate_recomputed")}, indent=2))
    raise SystemExit(0 if report["record_integrity_passed"] else 2)
