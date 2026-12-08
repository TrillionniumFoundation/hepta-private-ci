"""Archive the completed common-direction grid by byte/header checks only."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile
import time
import traceback
import zipfile

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
SOURCE = BASE / "functional_K20_common_joint_finite_steps_v1"
ROOT = BASE / "functional_K20_common_joint_finite_steps_complete_v1"
COMMIT = "cefc098330bd2ba0c09fda65053cf9eebaeffe23"
MANIFEST_SHA = "8becbd37efb73b6c14f83d878b03de1ae8c2161fbafbe52dcfd4ee99507b896c"
COST = {"logical_complete_read_bytes": 0, "logical_complete_read_calls": 0, "SHA_input_bytes": 0,
    "decoded_NPY_raw_bytes": 0, "decoded_NPY_members": 0, "create_only_bytes_written": 0}
OWNED = False


def read(path):
    raw = path.read_bytes()
    COST["logical_complete_read_bytes"] += len(raw)
    COST["logical_complete_read_calls"] += 1
    return raw


def hashed(raw):
    COST["SHA_input_bytes"] += len(raw)
    return hashlib.sha256(raw).hexdigest()


def digest(path):
    return hashed(read(path))


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        count = stream.write(raw)
        COST["create_only_bytes_written"] += count
        if count != len(raw):
            raise IOError("short create-only archival write")
        stream.flush()
        os.fsync(stream.fileno())


def verify_arrays(path, index):
    count, size = 0, 0
    dtype = {"float64": "<f8", "int64": "<i8", "int32": "<i4"}
    with zipfile.ZipFile(path) as archive:
        wanted = [row["key"] + ".npy" for row in index]
        if len(wanted) != len(set(wanted)) or sorted(archive.namelist()) != sorted(wanted):
            raise ValueError("complete original returned NPZ roster")
        for row in index:
            raw = archive.read(row["key"] + ".npy")
            if raw[:6] != b"\x93NUMPY" or raw[6:8] not in (b"\x01\x00", b"\x02\x00", b"\x03\x00"):
                raise ValueError("original numeric NPY header")
            width = 2 if raw[6] == 1 else 4
            length = int.from_bytes(raw[8:8 + width], "little")
            offset = 8 + width + length
            header = ast.literal_eval(raw[8 + width:offset].decode("utf8" if raw[6] == 3 else "latin1").strip())
            payload = raw[offset:]
            COST["decoded_NPY_raw_bytes"] += len(payload)
            COST["decoded_NPY_members"] += 1
            if header["fortran_order"] or header["descr"] != dtype.get(row["dtype"]) or \
                    list(header["shape"]) != row["shape"] or len(payload) != row["bytes"] or hashed(payload) != row["raw_sha256"]:
                raise ValueError("complete original numeric byte identity")
            count += 1
            size += len(payload)
    return count, size


def checkpoint(directory, event, point, phase, alpha=None):
    receipt = event["checkpoint"]
    if receipt["directory"] != directory.name or digest(directory / "MANIFEST.json") != receipt["manifest_sha256"]:
        raise ValueError("complete actual checkpoint receipt")
    manifest = json.loads(read(directory / "MANIFEST.json"))
    intent = json.loads(read(directory / "INTENT.json"))
    record = json.loads(read(directory / "RECORD.json"))
    if set(manifest["members"]) != {"INTENT.json", "RECORD.json", "ARRAYS.npz"} or \
            manifest["intent_sha256"] != receipt["intent_sha256"] or \
            intent["source_commit"] != COMMIT or intent["point"] != point["point"]:
        raise ValueError("original checkpoint intent and source")
    if phase == "trial" and (intent["alpha"] != alpha or not intent["previous_trial_is_not_start"] or intent["new_direction"]):
        raise ValueError("original fixed independent trial intent")
    if phase == "trial" and intent["common_direction_manifest"] != point["common_direction_evidence"]["metadata"]["MANIFEST.json"]["sha256"]:
        raise ValueError("one original sealed common direction for every finite trial")
    if phase == "initial" and (intent["original_K20_manifest_sha256"] != point["original_K20_manifest_sha256"] or
            intent["original_checkpoint_metadata"] != point["checkpoints"]):
        raise ValueError("exact original state and mapped direction identity")
    if phase == "initial" and intent["common_direction"] != point["common_direction_evidence"]:
        raise ValueError("complete original common direction pins")
    for name, pin in manifest["members"].items():
        path = directory / name
        if path.is_symlink() or path.stat().st_size != pin["bytes"] or digest(path) != pin["sha256"]:
            raise ValueError("complete original checkpoint member")
    expected = {k: v for k, v in event.items() if k not in ("checkpoint", "cost_including_checkpoint")}
    if record["record"] != expected:
        raise ValueError("persisted return differs from whole-run original JSON")
    return verify_arrays(directory / "ARRAYS.npz", record["array_index"])


def verify_original():
    began, cpu = time.perf_counter(), time.process_time()
    source = json.loads(read(SOURCE / "SOURCE.json"))
    if source["commit"] != COMMIT or source["source_manifest_sha256"] != MANIFEST_SHA:
        raise ValueError("exact original executable source")
    for name, pin in source["files"].items():
        path = SOURCE / "source" / name
        if Path(name).name != name or path.is_symlink() or path.stat().st_size != pin["bytes"] or digest(path) != pin["sha256"]:
            raise ValueError("complete executed source bytes")
    directory = SOURCE / "results"
    result = json.loads(read(directory / "RESULTS.json"))
    returned = json.loads(read(SOURCE / "stdout"))
    plan = json.loads(read(directory / "SOURCE_AND_INPUTS.json"))["frozen_input_plan"]
    alphas = plan["original"]["alphas"]
    if alphas != [0.5, 0.25, 0.125, 0.0625, 0.03125]:
        raise ValueError("exact originally frozen five finite steps")
    run_manifest = json.loads(read(directory / "MANIFEST.json"))
    if result["source_commit"] != COMMIT or result["source_manifest_sha256"] != MANIFEST_SHA or \
            [r["point"] for r in result["rows"]] != [p["point"] for p in plan["points"]] or len(result["rows"]) != 8:
        raise ValueError("fixed original eight-point result roster")
    observed = {str(p.relative_to(directory)) for p in directory.rglob("*") if p.is_file()}
    if observed != set(run_manifest) | {"MANIFEST.json"}:
        raise ValueError("whole original result manifest roster")
    for name, pin in run_manifest.items():
        path = directory / name
        if ".." in Path(name).parts or path.is_symlink() or path.stat().st_size != pin["bytes"] or digest(path) != pin["sha256"]:
            raise ValueError("whole original result byte identity")
    count, size, checkpoints, attempted = 0, 0, 0, 0
    expected_files = {"RUN_INTENT.json", "SOURCE_AND_INPUTS.json", "RESULTS.json", "MANIFEST.json"}
    for row, point in zip(result["rows"], plan["points"], strict=True):
        if [r["alpha"] for r in row["trials"]] != alphas:
            raise ValueError("all five fixed trial slots required")
        events = [("initial", row["initial"], None), ("final", row["final"], None)]
        events += [(f"trial{i + 1:02d}", event, event["alpha"]) for i, event in enumerate(row["trials"]) if "checkpoint" in event]
        for label, event, alpha in events:
            n, raw = checkpoint(directory / point["point"] / label, event, point,
                "trial" if alpha is not None else label, alpha)
            count += n
            size += raw
            checkpoints += 1
            attempted += int(alpha is not None)
            expected_files.update(point["point"] + "/" + label + "/" + name
                for name in ("INTENT.json", "RECORD.json", "ARRAYS.npz", "MANIFEST.json"))
        if row["selected_alpha"] is not None:
            completed = all(r["status"] in ("PASS_FINITE_J_AND_ALL_PROTECTIONS", "REJECTED_FINITE_JOINT_GATE") for r in row["trials"])
            passing = [r for r in row["trials"] if r.get("joint_accepted")]
            if not completed or not passing or row["selected_alpha"] != passing[0]["alpha"]:
                raise ValueError("only largest passing alpha from complete five-grid may be selected")
        summary = next(item for item in returned["rows"] if item["point"] == row["point"])
        if summary["final"] != row["final"]["final"] or summary["selected_alpha"] != row["selected_alpha"] or \
                summary["cost"] != row["cost_including_all_checkpoints"] or not row["complete_common_direction_bytes_unchanged_after_trials"]:
            raise ValueError("complete original point return and postcheck")
    if observed != expected_files or checkpoints != returned["cost_including_summary_io"]["journal_completed_checkpoints"] or \
            size != returned["cost_including_summary_io"]["journal_raw_array_bytes"] or \
            attempted != returned["cost_including_summary_io"]["joint_trial_attempts"]:
        raise ValueError("complete observed attempts and all returned arrays required")
    train = plan["original"]["train"]
    pins = {str(Path(train["remote_directory"]) / "TRAIN.npz"): train["npz"]}
    pins.update({str(Path(c["remote_directory"]) / "ARRAYS.npz"): c["npz"] for p in plan["points"] for c in p["checkpoints"].values()})
    pins.update({str(Path(p["common_direction_evidence"]["remote_directory"]) / "ARRAYS.npz"): p["common_direction_evidence"]["npz"] for p in plan["points"]})
    reads = [r for r in result["input_audit"]["input_reads"] if r["kind"] == "npz"]
    if len(pins) != 25 or len(reads) != 25 or len({r["path"] for r in reads}) != 25:
        raise ValueError("complete twenty-five original NPZ identities")
    for row in reads:
        pin = pins[row["path"]]
        if row["status"] != "VERIFIED_COMPLETE_BYTES" or row["observed_bytes"] != pin["bytes"] or row["observed_sha256"] != pin["sha256"]:
            raise ValueError("original NPZ verification audit differs")
    return {"source_files": len(source["files"]), "result_members": len(observed), "checkpoints": checkpoints,
        "complete_primary_arrays": count, "complete_primary_array_bytes": size, "actual_trial_attempts": attempted,
        "fixed_points": 8, "original_complete_NPZ_references": 25, "new_numeric_steps": 0,
        "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu}


def archive(path, files, mode="w:gz"):
    members = {str(p.relative_to(BASE)): {"size": p.stat().st_size, "sha256": digest(p)} for p in files}
    with path.open("xb") as stream:
        with tarfile.open(fileobj=stream, mode=mode) as target:
            for file in files:
                if file.is_symlink() or not file.is_file():
                    raise ValueError("regular owned archival members")
                target.add(file, arcname=str(file.relative_to(BASE)), recursive=False)
        stream.flush()
        os.fsync(stream.fileno())
    COST["create_only_bytes_written"] += path.stat().st_size
    with tarfile.open(path, "r:*") as check:
        if len(check.getmembers()) != len(members):
            raise ValueError("complete archive count")
        for member in check:
            raw = check.extractfile(member).read()
            pin = members.pop(member.name)
            if len(raw) != pin["size"] or hashed(raw) != pin["sha256"]:
                raise ValueError("complete byte readback")
    if members:
        raise ValueError("complete archive missing member")
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": digest(path), "members": len(files)}


def main():
    global OWNED
    began, cpu = time.perf_counter(), time.process_time()
    payload = json.load(sys.stdin)
    start = json.loads(payload["provenance"]["NUMERICAL-START-ORIGINAL.json"])
    status = json.loads(payload["provenance"]["NUMERICAL-STATUS.json"])
    request = json.loads(payload["provenance"]["COMMON_STEP_FROZEN_REQUEST.json"])
    if start["job"]["id"] != "1a256d936d3-e37d-1d72a" or start["job"]["request_digest"] != "48cca2fd761786b7d252f8c6c5434f78ff4ad836e1cd586bcfe9164bf9506d7e" or start["reused"]:
        raise ValueError("exact independently launched original execution")
    for key in ("args", "cwd", "host", "executable", "idempotency_key"):
        if start["job"][key] != request[key]:
            raise ValueError("full original request differs from execution")
    if status["job_id"] != start["job"]["id"] or status["state"] != "succeeded" or status["exit_code"] != 0 or not status["output_complete"] or not status["output_durable"]:
        raise ValueError("complete durable terminal original")
    execution = json.loads(read(SOURCE / "EXECUTION.json"))
    if execution != json.loads(payload["provenance"]["WRAPPER-RETURN.json"]) or not execution["original_unknown_directory_absent_after"]:
        raise ValueError("same unquarantined original wrapper return")
    if json.loads(read(SOURCE / "stdout")) != json.loads(payload["provenance"]["NUMERICAL-RETURN.json"]):
        raise ValueError("same complete original numerical stdout")
    verified = verify_original()
    ROOT.mkdir(exist_ok=False)
    OWNED = True
    for name, text in payload["provenance"].items():
        if Path(name).name != name:
            raise ValueError("flat original provenance")
        write(ROOT / "provenance" / name, text.encode())
    files = sorted(p for p in SOURCE.rglob("*") if p.is_file()) + sorted((ROOT / "provenance").iterdir())
    index = {"schema": "hepta.original-common-joint-finite-step-complete.v1", "journal_verification": verified,
        "members": [{"name": str(p.relative_to(BASE)), "size": p.stat().st_size, "sha256": digest(p)} for p in files],
        "original_25_source_NPZ_referenced_not_duplicated": True, "new_numeric_steps": 0,
        "original_job_id": start["job"]["id"], "request_digest": start["job"]["request_digest"],
        "original_unknown_cost": "UNKNOWN", "prior_predictive_fits": 832, "prior_common_KKT_solves": 504,
        "actual_new_predictive_fits_already_completed": 40, "new_archive_fits": 0}
    index_path = ROOT / "INDEX.json"
    write(index_path, (json.dumps(index, indent=2) + "\n").encode())
    files.append(index_path)
    full = archive(ROOT / "FULL_ARTIFACT.tar.gz", files)
    result = {"full_artifact": full, "index_sha256": digest(index_path), "journal_verification": verified,
        "wall_seconds_before_complete_and_metadata": time.perf_counter() - began,
        "CPU_seconds_before_complete_and_metadata": time.process_time() - cpu, "logical_cost_before_complete": dict(COST),
        "new_numeric_steps": 0, "byte_hash_header_validation_only": True}
    complete = ROOT / "COMPLETE.json"
    write(complete, (json.dumps(result, indent=2) + "\n").encode())
    metadata = archive(ROOT / "METADATA.tar.xz", [p for p in files if p.suffix != ".npz"] + [complete], "w:xz")
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({**result, "metadata": metadata, "wall_seconds_including_metadata_and_fsync": time.perf_counter() - began,
        "CPU_seconds_including_metadata_and_fsync": time.process_time() - cpu, "logical_cost_including_metadata": COST}))


if __name__ == "__main__":
    began, cpu = time.perf_counter(), time.process_time()
    try:
        main()
    except BaseException as error:
        failure = {"schema": "hepta.common-finite-step-archive-failure.v1", "error_type": type(error).__name__,
            "error": str(error), "traceback": traceback.format_exc(), "cost": COST,
            "owned_archive_directory": OWNED, "wall_seconds": time.perf_counter() - began,
            "CPU_seconds": time.process_time() - cpu, "new_fits": 0, "new_numeric_steps": 0,
            "original_numerical_execution_repeated": False}
        print(json.dumps(failure), flush=True)
        if OWNED:
            try:
                write(ROOT / "ARCHIVE-FAILURE.json", (json.dumps(failure, indent=2) + "\n").encode())
            except BaseException as preservation_error:
                print(json.dumps({"original_failure": failure, "preservation_error": repr(preservation_error)}), flush=True)
        raise
