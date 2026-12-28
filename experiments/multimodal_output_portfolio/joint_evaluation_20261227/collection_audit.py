"""Independently verify every collected paired shard before frozen aggregation."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile

import numpy as np

SEEDS = (1103, 2207, 3301)
STARTS = tuple(range(0, 10000, 1000))
STRATEGIES = {
    "r2": ("direct_root_only", "direct_all_heads", "original_RN_dynamic", "matched_RN_joint_train",
           "static_STOP", "static_T", "static_TI", "static_I", "static_IT"),
    "r3": ("joint_moment", "joint_expected_net", "initial_soft", "original_RN_dynamic_F32")}
LAW_NAMES = {"r2": "EVALUATION_LAW.npz", "r3": "JOINT_LAW.npz"}
SUMMARY_NAMES = {"r2": "EVALUATION_SUMMARY.json", "r3": "JOINT_SUMMARY.json"}
DIAGNOSTIC_SHA = "fae3658c2d5ebf1bd58ecdb24f0d2eceb0cf5c1f69afec2d2557ea41323fa5e9"
DIAGNOSTIC_PROTOCOL_SHA = "ea2c8ec91446bf4db9e2be23aa5017ed8fa465a348962792047269028097fb98"

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")

def safe_name(name):
    value = PurePosixPath(name)
    if value.is_absolute() or ".." in value.parts or "\\" in name:
        raise ValueError("Unsafe archive/member path")
    return value

def extract(archive_path, destination):
    destination.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(archive_path) as archive:
        if len(archive.namelist()) != len(set(archive.namelist())) or archive.testzip() is not None:
            raise ValueError("Duplicate ZIP names or failed CRC")
        for item in archive.infolist():
            name = safe_name(item.filename)
            if not name.parts or name.parts[0] not in ("evidence", "outputs", "logs", "diagnostics"):
                raise ValueError("Unexpected paired artifact prefix")
            mode = item.external_attr >> 16
            if stat.S_ISLNK(mode) or (stat.S_IFMT(mode) and not stat.S_ISREG(mode) and not stat.S_ISDIR(mode)):
                raise ValueError("Nonregular ZIP member")
            target = destination / name
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(archive.read(item))

def verify_shard(directory, study, seed, first, gate, gate_sha, data_identity, schema):
    manifest_path = directory / "FILE_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text())
    required = {LAW_NAMES[study], SUMMARY_NAMES[study], "ACTUAL_OUTPUTS.npz", "DATA_IDENTITY.json"}
    if study == "r2":
        required.add("EVALUATION_ENVIRONMENT_QUALIFICATION.json")
    if set(manifest["files"]) != required:
        raise ValueError("Frozen scientific result file set changed")
    for name, expected in manifest["files"].items():
        path = directory / safe_name(name)
        if path.stat().st_size != expected["bytes"] or digest(path) != expected["sha256"]:
            raise ValueError("Scientific file manifest mismatch")
    summary = json.loads((directory / SUMMARY_NAMES[study]).read_text())
    if (summary["dataset"] != "mnist_test" or summary["seed"] != seed or summary["rows"] != 1000
            or summary["strategies"] != list(STRATEGIES[study])
            or summary["publication_record_sha256"] != gate_sha
            or summary["conditional_iid_family"] != gate["conditional_iid_family"]):
        raise ValueError("Scientific population/source family changed")
    if study == "r2":
        if summary["source_bindings"] != gate["source_bindings"] or (summary["row_start"], summary["row_stop"]) != (first, first + 1000):
            raise ValueError("R2 frozen source or shard limits changed")
    elif (summary["source_sha256"] != gate["joint_evaluation_source_sha256"]
            or summary["joint_source_sha256"] != gate["joint_training_publication"]["source_sha256"]
            or summary["candidate_files"] != gate["joint_training_publication"]["candidate_files"][str(seed)]):
        raise ValueError("R3 source or coefficients changed")
    if json.loads((directory / "DATA_IDENTITY.json").read_text())["arrays"] != data_identity["arrays"]:
        raise ValueError("Scientific shared five-array identity changed")
    for kind, filename in (("law", LAW_NAMES[study]), ("actual", "ACTUAL_OUTPUTS.npz")):
        with np.load(directory / filename, allow_pickle=False) as archive:
            if set(archive.files) != set(schema[kind]) | {"id", "names"}:
                raise ValueError("Frozen result array fields changed")
            if (archive["names"].tolist() != list(STRATEGIES[study]) or archive["id"].dtype != np.dtype("int64")
                    or not np.array_equal(archive["id"], np.arange(first, first + 1000))):
                raise ValueError("Strategy order or actual/law row IDs changed")
            for name, specification in schema[kind].items():
                shape = specification["shape"].copy()
                shape[1] = 1000
                array = archive[name]
                if array.shape != tuple(shape) or array.dtype != np.dtype(specification["dtype"]) or not np.isfinite(array).all():
                    raise ValueError("Malformed/nonfinite frozen tensor: " + name)
            if kind == "law":
                if (archive["moment"] <= 0).any() or not np.allclose(archive["route_mass"].sum(-1), 1, rtol=0, atol=2e-12):
                    raise ValueError("Invalid complete conditional law")
                if np.max(np.abs(archive["conditional_ce"] + np.log(archive["moment"]) / 2)) > 2e-12:
                    raise ValueError("Conditional CE does not reproduce")
            else:
                if ((archive["image"] < 0) | (archive["image"] > 1)).any() or not np.isin(archive["token"], np.arange(10)).all() or not np.isin(archive["route"], np.arange(5)).all():
                    raise ValueError("Invalid actual media or route")
                if np.max(np.abs(archive["utility"] - archive["quality"] + 5e-6 * archive["macs"])) > 2e-12:
                    raise ValueError("Actual net accounting does not reproduce")
                for index, name in enumerate(STRATEGIES[study]):
                    costs = np.array((5792, 8992, 13920, 10720, 13920) if name.startswith("static_") else (5992, 9292, 14220, 11020, 14220))
                    if not np.array_equal(archive["macs"][index], costs[archive["route"][index]]):
                        raise ValueError("Actual route/MAC accounting changed")
    return {"directory": str(directory.resolve()), "study": study, "seed": seed,
            "row_start": first, "row_stop": first + 1000, "rows": 1000,
            "manifest_sha256": digest(manifest_path), "environment": summary["environment"],
            "law_sha256": digest(directory / LAW_NAMES[study]), "actual_sha256": digest(directory / "ACTUAL_OUTPUTS.npz")}

def audit(args):
    gate = json.loads(args.publication_record.read_text())
    gate_sha = digest(args.publication_record)
    if gate.get("git_objects_confirmed") is not True or gate.get("additional_studies_ready") is not True:
        raise ValueError("The complete source/candidate publication gate is required")
    preparation = json.loads(args.data_identity.read_text())
    if preparation["publication_record_sha256"] != gate_sha:
        raise ValueError("Preparation used a different publication gate")
    data_identity = preparation["identity"]
    if set(data_identity["arrays"]) != {"id", "x", "target", "label", "noise_sigma"}:
        raise ValueError("Incomplete shared input identities")
    if gate["conditional_iid_family"]["comparison_count"] != 21 or gate["conditional_iid_family"]["alpha"] != 0.05:
        raise ValueError("Registered comparison family changed")
    workers = {}
    if len(args.worker_index) != len(args.worker_index_sha):
        raise ValueError("Each published worker index needs its expected SHA")
    for path, expected in zip(args.worker_index, args.worker_index_sha):
        if digest(path) != expected:
            raise ValueError("Published operational index identity mismatch")
        for name, record in json.loads(path.read_text()).items():
            if name in workers:
                raise ValueError("Ambiguous worker identity")
            workers[name] = record
    schema = json.loads(Path(__file__).with_name("PAIRED_ARTIFACT_ARRAY_BUDGET.json").read_text())["schemas"]
    collection = json.loads(args.collection.read_text())
    attempts, results, diagnostics = [], {}, []
    for number, attempt in enumerate(collection["attempts"]):
        worker = workers[attempt["worker"]]
        config = worker["configuration"]
        receipt_path, archive_path = Path(attempt["receipt"]), Path(attempt["archive"])
        receipt = json.loads(receipt_path.read_text())
        if (receipt["worker_sha256"] != worker["sha256"] or receipt["seed"] != worker["seed"]
                or receipt["configuration_sha256"] != hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
                or receipt["group_starts"] != worker["group_starts"] or receipt["task_pairs"] != worker["task_pairs"]
                or receipt["publication_record_sha256"] != gate_sha
                or receipt["expected_data_identity_sha256"] != digest(args.data_identity)):
            raise ValueError("Worker/source/population receipt binding changed")
        if archive_path.stat().st_size != receipt["artifact"]["bytes"] or digest(archive_path) != receipt["artifact"]["sha256"]:
            raise ValueError("Collected ZIP identity mismatch")
        if archive_path.stat().st_size + receipt_path.stat().st_size >= 32 * 1024 * 1024:
            raise ValueError("Collected artifacts exceed the registered profile")
        completed = receipt["completed_pairs"]
        if receipt["status"] not in ("running", "complete", "partial", "failed"):
            raise ValueError("Unknown worker completion state")
        if len(completed) != len(set(completed)) or not set(completed).issubset(worker["task_pairs"]):
            raise ValueError("Invalid complete-pair ledger")
        if receipt["status"] == "complete" and (set(completed) != set(worker["task_pairs"]) or receipt["exit_code"] != 0):
            raise ValueError("Incomplete worker labeled complete")
        destination = args.output / "extracted" / ("attempt_" + str(number).zfill(3))
        extract(archive_path, destination)
        if json.loads((destination / "evidence/RUN_CONFIG.json").read_text()) != config:
            raise ValueError("Collected operation configuration differs")
        record = {"worker": attempt["worker"], "receipt_sha256": digest(receipt_path),
                  "archive_sha256": digest(archive_path), "status": receipt["status"],
                  "completed_pairs": completed, "extracted": str(destination.resolve())}
        attempts.append(record)
        pair_receipts = {record["row_start"]: record for record in receipt["pair_receipts"]}
        if len(pair_receipts) != len(receipt["pair_receipts"]):
            raise ValueError("Duplicate pair receipt")
        for first in completed:
            key = (worker["seed"], first)
            if key in results:
                raise ValueError("Duplicate complete pair; no result-based attempt selection is allowed")
            name = "pair_" + str(first).zfill(5) + "_" + str(first + 1000).zfill(5)
            sides = {}
            pair_receipt = pair_receipts[first]
            if pair_receipt["row_stop"] != first + 1000 or pair_receipt["shared_baseline_parity"]["passed"] is not True:
                raise ValueError("Completed pair lacks its runtime acceptance")
            for study in ("r2", "r3"):
                directory = destination / "outputs" / name / study
                sides[study] = verify_shard(directory, study, key[0], first, gate, gate_sha, data_identity, schema[study])
                scientific = pair_receipt["scientific_runs"][study]
                if (scientific["exit_code"] != 0 or scientific["logs_truncated"] is not False
                        or scientific["manifest_check"]["manifest_sha256"] != sides[study]["manifest_sha256"]):
                    raise ValueError("Completed pair has a failed or differently manifested scientific run")
                diagnostic = destination / "diagnostics" / (name + "_" + study + ".json")
                item = json.loads(diagnostic.read_text())
                if (item["study"] != study or item["seed"] != key[0] or item["row_start"] != first
                        or item["row_stop"] != first + 1000 or item["rows"] != 1000
                        or item["strategy_names"] != list(STRATEGIES[study])
                        or item["actual_outputs_sha256"] != sides[study]["actual_sha256"]
                        or item["diagnostic_source_sha256"] != DIAGNOSTIC_SHA
                        or item["diagnostic_protocol_sha256"] != DIAGNOSTIC_PROTOCOL_SHA
                        or item["shared_data_identity_sha256"] != digest(args.data_identity)
                        or item["inferential_or_selection_use"] is not False):
                    raise ValueError("Frozen descriptive diagnostic binding changed")
                diagnostics.append({"path": str(diagnostic.resolve()), "sha256": digest(diagnostic),
                                    "study": study, "seed": key[0], "row_start": first})
            if sides["r2"]["environment"] != sides["r3"]["environment"]:
                raise ValueError("Paired numerical environments differ")
            results[key] = sides
    expected = {(seed, first) for seed in SEEDS for first in STARTS}
    if not set(results).issubset(expected):
        raise ValueError("Unexpected evaluation pair")
    missing = [{"seed": seed, "row_start": first} for seed, first in sorted(expected - set(results))]
    result = {"schema": "hepta.ndu.collection-audit.v1", "complete": not missing,
              "complete_pairs": len(results), "complete_scientific_shards": 2 * len(results),
              "missing_pairs": missing, "attempts": attempts,
              "shards": [results[key][study] for key in sorted(results) for study in ("r2", "r3")],
              "diagnostics": diagnostics, "publication_record_sha256": gate_sha,
              "shared_data_identity_sha256": digest(args.data_identity),
              "conditional_iid_family": gate["conditional_iid_family"],
              "audit_source_sha256": digest(__file__), "collection_manifest_sha256": digest(args.collection),
              "worker_indices": [{"path": str(path), "sha256": digest(path)} for path in args.worker_index],
              "selection_rule": "Every certified complete pair exactly once; partial/provisional attempts retained as evidence; duplicate complete pairs rejected."}
    write_json(args.output / "COLLECTION_AUDIT.json", result)
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("collection", "publication-record", "data-identity", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--worker-index", type=Path, action="append", required=True)
    parser.add_argument("--worker-index-sha", action="append", required=True)
    parser.add_argument("--allow-incomplete", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        result = audit(args)
    except BaseException as error:
        write_json(args.output / "FAILED_AUDIT.json", {"type": type(error).__name__, "message": str(error),
                   "partial_extraction_preserved": True, "source_sha256": digest(__file__)})
        raise
    print(json.dumps({"complete": result["complete"], "complete_pairs": result["complete_pairs"], "output": str(args.output)}), flush=True)
    if not result["complete"] and not args.allow_incomplete:
        raise SystemExit(2)

if __name__ == "__main__":
    main()
