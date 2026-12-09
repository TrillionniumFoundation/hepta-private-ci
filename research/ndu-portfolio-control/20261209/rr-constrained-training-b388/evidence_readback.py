"""Full nine-model evaluation population and immutable phase bindings."""

from pathlib import Path

from admission import read, require, sha, verify_source
from study_plan import jobs, runs
from integrity import verify_case, verify_inventory


def frozen_read(directory, root):
    frozen = read(directory / "FROZEN.json")
    require(frozen["status"] == "all_nine_original_endpoints_frozen_before_FIT"
            and frozen["source_pins"]["source_manifest_sha256"] == verify_source(root, "SOURCE_MANIFEST.json")
            and frozen["source_pins"]["protocol_sha256"] == sha(root / "PROTOCOL.json")
            and len(frozen["all_training_blocks"]) == 64 and len(frozen["endpoints"]) == 9,
            "Complete original nine-model freeze changed")
    return frozen


def evaluation_rows(mapping, phase, p, frozen, freeze_sha, selection_sha=None):
    wanted = [row for row in jobs(p) if row["role"] == phase]
    require(set(mapping) == {row["job_id"] for row in wanted}, "All18 original evaluation blocks are required")
    endpoint_rows = {name: [] for name in ["ancestor", *[run["run_id"] for run in runs(p)]]}
    receipts = []
    for job in wanted:
        directory = Path(mapping[job["job_id"]]).resolve()
        require(not (directory / "FAILED.json").exists(), "A failed original block cannot enter selection or analysis")
        inventory_sha = verify_inventory(directory)
        result, admitted = read(directory / "RESULTS.json"), read(directory / "ADMISSION.json")
        require(result["job_id"] == job["job_id"] and result["status"] == "complete_registered_NDU_" + phase + "_block"
                and result["source_pins"] == admitted["source_pins"] == frozen["source_pins"]
                and result["endpoint"] == job["endpoint"]
                and result["model_sha256"] == frozen["endpoints"][job["endpoint"]]["model_sha256"]
                and result["actual_optimizer_updates"] == result["actual_autograd_calls"] == 0
                and admitted["freeze_sha256"] == freeze_sha and admitted["selection_sha256"] == selection_sha
                and admitted["bridge_qualification_sha256"] == frozen["bridge_qualification_sha256"]
                and [row["case_id"] for row in result["cases"]] == [row["case_id"] for row in job["cases"]],
                "Incomplete, different-model or unbound original evaluation population")
        for declared, row in zip(job["cases"], result["cases"], strict=True):
            here = directory / f"case-{declared['index']:03d}"
            original = read(here / "RESULTS.json")
            require(row == original and sha(here / "NDU_OBJECTIVE.json") == row["ndu_receipt_sha256"]
                    and sha(here / "RISK_LOSS.json.gz") == row["risk_loss_sha256"]
                    and sha(here / "TARGETS.json") == row["target_receipt_sha256"],
                    "A complete original case or its native loss/target binding changed")
            verify_case(here, declared, row)
            endpoint_rows[job["endpoint"]].append(row)
        receipts.append({"job_id": job["job_id"], "directory": str(directory), "result_sha256": sha(directory / "RESULTS.json"),
                         "admission_sha256": sha(directory / "ADMISSION.json"), "inventory_sha256": inventory_sha})
    size = 30 if phase == "FIT" else 120
    require(all(len(rows) == size for rows in endpoint_rows.values()), "One endpoint lost an original case")
    return endpoint_rows, receipts
