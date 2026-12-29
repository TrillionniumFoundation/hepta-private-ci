"""Package existing qualification evidence; does not rerun numerical checks."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tarfile


def metadata(root, relative):
    path = root / relative
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("expected regular file: " + relative)
    data = path.read_bytes()
    return {"path": relative, "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def read(root, relative):
    return json.loads((root / relative).read_text(encoding="utf-8"))


def write_new(root, relative, value):
    with (root / relative).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def require(condition, description, checks):
    if not condition:
        raise RuntimeError(description)
    checks.append(description)


def main():
    root = Path(__file__).resolve().parent
    checks = []
    plan = read(root, "results_mac_v1/PLAN.json")
    results = read(root, "results_mac_v1/RESULTS.json")
    run = read(root, "results_mac_v1/RUN.json")
    inventory = read(root, "results_mac_v1/ARTIFACT_INVENTORY.json")
    receipts = read(root, "PROCESS_RECEIPTS.json")
    run_id = run["run_id"]
    require(all(value["run_id"] == run_id for value in
                (plan, results, inventory, receipts)), "all evidence run IDs match", checks)
    require(plan["expected_case_count"] == results["case_count"] ==
            len(results["records"]) == 22, "all 22 planned cases retained", checks)
    require(plan["cases"] == [item["case"] for item in results["records"]],
            "case order and identity match frozen plan", checks)
    require(results["passed"] == 22 and results["failed"] == 0 and
            all(item["status"] == "passed" for item in results["records"]),
            "recorded case statuses agree with totals", checks)
    require(plan["source_identity"] == run["source_identity"],
            "plan and run bind identical sources", checks)
    for item in run["source_identity"]:
        require(metadata(root, item["path"]) == item,
                "current source identity matches " + item["path"], checks)
    require({item["path"] for item in inventory["files"]} ==
            {"PLAN.json", "RESULTS.json", "RUN.json"},
            "raw inventory covers exact three evidence files", checks)
    for item in inventory["files"]:
        actual = metadata(root, "results_mac_v1/" + item["path"])
        require(actual["bytes"] == item["bytes"] and actual["sha256"] == item["sha256"],
                "raw artifact identity matches " + item["path"], checks)
    for item in receipts["writes"]:
        actual = metadata(root, item["path"])
        require(actual["bytes"] == item["receipt"]["size"] and
                actual["sha256"] == item["receipt"]["sha256"],
                "write receipt identity matches " + item["path"], checks)
    process = receipts["qualification"]
    require(process["status"]["state"] == "succeeded" and
            process["status"]["exit_code"] == 0 and
            process["status"]["output_complete"] is True,
            "durable qualification status succeeded with complete output", checks)
    require(process["logs"]["stderr"]["size"] == 0 and
            process["logs"]["stdout"]["eof"] is True,
            "durable stdout complete and stderr empty", checks)
    stdout = json.loads(process["logs"]["stdout"]["text"])
    require(stdout["run_id"] == run_id and stdout["cases"] == 22 and
            stdout["passed"] == 22 and stdout["failed"] == 0 and
            stdout["exit_code"] == 0,
            "durable stdout agrees with original result totals", checks)
    require(process["launch"]["job"]["args"] == [
        "-c", "/Applications/Xcode.app/Contents/Developer/usr/bin/python3 "
        "-B qualify.py --output results_mac_v1"],
        "exact launch command preserved including interpreter -B", checks)
    require(run["training_performed"] is False and
            run["prior_trajectory_replayed"] is False,
            "run is finite new qualification without old trajectory replay", checks)

    write_new(root, "PACKAGE_REVIEW.json", {
        "run_id": run_id,
        "review_kind": "Artifact-integrity checks only; no numerical experiment rerun.",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "passed_checks": checks, "passed_count": len(checks), "failed_count": 0,
        "independent_author_review": False,
    })
    files = [
        "affine_admission.py", "qualify.py", "README.md",
        "PROCESS_RECEIPTS.json", "package_delivery.py", "PACKAGE_REVIEW.json",
        "results_mac_v1/PLAN.json", "results_mac_v1/RESULTS.json",
        "results_mac_v1/RUN.json", "results_mac_v1/ARTIFACT_INVENTORY.json",
    ]
    write_new(root, "DELIVERY_INVENTORY.json", {
        "schema": "f83-affine-admission-delivery-inventory-v1",
        "run_id": run_id, "files": [metadata(root, name) for name in files],
        "self_excluded": True,
        "archive_and_post_archive_receipts_excluded": True,
    })
    files.append("DELIVERY_INVENTORY.json")
    archive = root / "delivery.tar.gz"
    with tarfile.open(str(archive), "x:gz") as bundle:
        for name in files:
            bundle.add(str(root / name), arcname=name, recursive=False)
    record = metadata(root, "delivery.tar.gz")
    record.update({
        "run_id": run_id, "created_utc": datetime.now(timezone.utc).isoformat(),
        "member_count": len(files), "members": files,
        "excludes": ["delivery.tar.gz", "ARCHIVE_RECEIPT.json",
                     "PACKAGING_PROCESS_RECEIPTS.json"],
    })
    write_new(root, "ARCHIVE_RECEIPT.json", record)
    print(json.dumps(record))


if __name__ == "__main__":
    main()
