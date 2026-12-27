"""No-Torch audit of one saved HAR seed job; no training or fitting replay."""

import argparse
import json
from pathlib import Path

from audit_common import Audit, file_hash, finite_nonnegative
from dataset_receipts import verify_dataset
from neural_records import verify_neural
from record_checks import near
from ridge_records import verify_ridge

PROTOCOL_SHA = "e58329ed579533bbcb095edadc5721096c7069380e154aa5b37b1daaaeaea32e"
MANIFEST_SHA = "76c57728a56a65b1d015a866c1ecb2387bdc1d7ef2fca79c8777efdc0d3e68b0"
QUALIFICATION_SHA = "e87a4fa17f66fc1183bb1ddab5d5c2782de8377eceafab2b50d63fdc8aa99526"


def verify(protocol_path, artifacts, package, qualification_path, output):
    audit = Audit("Saved data/score/normal-equation arithmetic and ledger consistency only; no Torch, model forward/backward calls, optimizer steps or new ridge solves.")
    audit.report["limitations"] = [
        "Only the selected validation logits are retained. Other epochs' F1/accuracy are recomputed from their saved confusion matrices; their cross entropy and online training loss are finite receipts, not independently regenerated.",
        "Checkpoints are hashed without tensor deserialization or model replay. Initial encoder hashes and CUDA time/memory counters are checked for receipt consistency, not independently measured hardware events.",
        "Ridge Gram/RHS, standardization statistics, coefficients and scores are retained; the full raw feature matrix is not. Equation residuals and selected metrics are recomputed without claiming a second encoder evaluation."]
    audit.report["complete_scientific_job"] = False
    try:
        summary_path = artifacts / "summary.json"
        summary = json.loads(summary_path.read_text())
        protocol = audit.identity(protocol_path.parent, protocol_path, summary)
        audit.equal("published_v1_protocol", file_hash(protocol_path), PROTOCOL_SHA, "identity")
        audit.equal("published_v1_manifest", summary["source_manifest_sha256"], MANIFEST_SHA, "identity")
        audit.equal("frozen_identity_after", summary["frozen_identity_after"], True, "identity")
        audit.report["summary_sha256"] = file_hash(summary_path)
        qualification = json.loads(qualification_path.read_text())
        audit.equal("qualified_receipt_sha256", file_hash(qualification_path), QUALIFICATION_SHA, "identity")
        audit.equal("training_qualification_identity", summary["qualification_sha256"], QUALIFICATION_SHA, "identity")
        audit.check("successful_qualification", qualification["passed"] and qualification["complete"]
                    and qualification["frozen_identity_after"], "receipt-consistency")
        environment = summary["environment"]
        for field, expected in (("torch", qualification["torch_version"]),
                                 ("cuda", qualification["cuda_version"]),
                                 ("capability", qualification["cuda_capability"]),
                                 ("torch_threads", 1), ("cublas_workspace_config", ":4096:8"),
                                 ("sdpa_backend", "MATH"), ("tf32", False), ("amp", False),
                                 ("deterministic_algorithms", True)):
            audit.equal("runtime:" + field, environment[field], expected, "receipt-consistency")
        near(audit, "shared_qualification_cost", summary["qualification_prior_shared_seconds"], qualification["elapsed_seconds"])
        audit.equal("science_budget", summary["science_budget_seconds"], protocol["execution"]["science_budget_seconds"])
        audit.equal("automatic_retries", summary["automatic_retries"], 0)
        seed = summary["seed"]
        order = protocol["execution"]["model_order"][str(seed)]
        audit.check("declared_seed", seed in protocol["training"]["seeds"], "identity")
        audit.equal("declared_model_order", summary["declared_model_order"], order, "identity")
        records = summary["model_results"]
        audit.equal("observed_model_order_prefix", [row["model"] for row in records], order[:len(records)])
        audit.check("bounded_model_panel", len(records) <= len(order), "receipt-consistency")
        if summary["status"] in ("complete", "retained-incomplete-or-failed"):
            audit.equal("finalized_panel_size", len(records), len(order))
        elapsed = summary["elapsed_seconds"]
        audit.check("nonnegative_job_elapsed", finite_nonnegative(elapsed), "receipt-consistency")
        overrun = summary["budget_overrun_seconds"]
        audit.check("overrun_clock_order", finite_nonnegative(overrun)
                    and overrun + 1e-8 >= max(0.0, elapsed - summary["science_budget_seconds"]), "receipt-consistency")
        preparation = summary["preparation_receipt"]
        charge = summary["ledger"]["seconds"]["prior_job_preparation"]
        audit.check("preparation_receipt_required_by_protocol", preparation is not None, "protocol-compliance")
        if preparation is None:
            audit.equal("no_preparation_charge", charge, 0.0)
        else:
            audit.equal("preparation_package_identity", preparation["package_sha256"], protocol["data"]["sha256"], "identity")
            audit.equal("preparation_charge", charge, preparation["elapsed_seconds"])
            receipt_path = artifacts.parent / "preparation" / "preparation_receipt.json"
            if audit.check("raw_preparation_receipt_present", receipt_path.is_file(), "artifact-coverage"):
                audit.equal("preparation_receipt_sha256", file_hash(receipt_path), summary["preparation_receipt_sha256"], "identity")
                audit.check("embedded_preparation_receipt", json.loads(receipt_path.read_text()) == preparation, "identity")
        data = verify_dataset(audit, package, protocol, artifacts / "preprocessing.json")
        initialized, method_costs = {}, []
        for record in records:
            name = record["model"]
            folder = artifacts / name
            if record["status"] == "not-started-budget":
                audit.check(name + ":not_started_after_budget", elapsed >= summary["science_budget_seconds"], "receipt-consistency")
                audit.check(name + ":no_unstarted_outputs", not folder.exists(), "artifact-coverage")
                continue
            try:
                path = folder / "record.json"
                local = json.loads(path.read_text())
                audit.check(name + ":summary_matches_local_record", local == record, "identity")
                audit.equal(name + ":seed", record["seed"], seed, "identity")
                if name == "ridge":
                    verify_ridge(audit, record, folder, protocol, data)
                else:
                    verify_neural(audit, record, folder, protocol, data, elapsed)
                if name in ("hcsn", "gelu", "lif", "ridge") and "initial_encoder_sha256" in record:
                    initialized[name] = record["initial_encoder_sha256"]
                method_costs.append(record["elapsed_seconds"])
            except Exception as error:
                audit.check(name + ":audit_completed_without_exception", False, "audit-execution",
                            {"type": type(error).__name__, "message": str(error)})
        audit.check("shared_initial_encoder_hashes", len(set(initialized.values())) <= 1,
                    "receipt-consistency", initialized)
        shared = summary["ledger"]["seconds"]
        audit.check("all_shared_costs_nonnegative", all(finite_nonnegative(v) for v in shared.values()), "receipt-consistency")
        counted = sum(shared.values()) + sum(method_costs)
        audit.check("job_elapsed_covers_shared_and_model_costs", elapsed + 1e-6 >= counted, "receipt-consistency",
                    {"job_elapsed": elapsed, "counted_disjoint_seconds": counted,
                     "unallocated_bookkeeping_seconds": elapsed - counted})
        complete = len(records) == len(order) and all(row["status"] == "complete" for row in records)
        audit.equal("reported_complete_job", summary["status"] == "complete", complete)
        if complete:
            audit.equal("all_initial_encoder_hashes_present", len(initialized), 4)
        audit.report["complete_scientific_job"] = complete
        audit.report["model_statuses"] = {row["model"]: row["status"] for row in records}
        audit.report["unlisted_model_output_directories"] = [name for name in order
                                                             if (artifacts / name).exists()
                                                             and name not in audit.report["model_statuses"]]
        audit.check("no_unlisted_model_output_directories", not audit.report["unlisted_model_output_directories"], "artifact-coverage")
    except Exception as error:
        audit.check("audit_completed_without_exception", False, "audit-execution",
                    {"type": type(error).__name__, "message": str(error)})
    names = ("verify_saved.py", "audit_common.py", "record_checks.py", "dataset_receipts.py",
             "neural_records.py", "ridge_records.py")
    audit.report["verifier_sha256"] = {name: file_hash(Path(__file__).parent / name) for name in names}
    return audit.finish(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = verify(args.protocol.resolve(), args.artifacts, args.dataset, args.qualification, args.output)
    print(json.dumps({key: report[key] for key in ("record_integrity_passed", "complete_scientific_job")}, indent=2))
    raise SystemExit(0 if report["record_integrity_passed"] else 2)
