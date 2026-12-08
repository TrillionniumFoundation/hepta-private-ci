"""Archive complete original direction returns; byte/header reading, no NumPy."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import tarfile
import time
import traceback
import zipfile

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
SOURCE = BASE / "functional_K20_common_protection_v1"
ROOT = BASE / "functional_K20_common_protection_complete_v1"
COMMIT = "bc019867839a0b7a8bba386a7160369a8f197312"
MANIFEST_SHA = "0ada5fd836fbcebda4899eefc5f220db6b3cdd6f2e24f8261ee9ac2565a2ff4d"
COST = {"logical_complete_read_bytes": 0, "logical_complete_read_calls": 0, "SHA_input_bytes": 0,
    "decoded_NPY_raw_bytes": 0, "decoded_NPY_members": 0, "create_only_bytes_written": 0}
SMALL = frozenset(("baseline_six", "old_direction_six_raw_dots", "old_direction_reference_slopes",
    "old_direction_slope_errors", "old_direction_identity_tolerances", "selected_lambda",
    "six_original_unit_directional_dots", "six_relative_unit_directional_dots", "raw_machine_dot_guards",
    "relative_machine_dot_guards", "global_KKT_margins", "selected_w_norm", "uncapped_direction_norm", "capped_direction_norm"))


def read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("complete regular original required: " + str(path))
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


def encode(value):
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()


def verify_arrays(path, index, capture):
    count, size, small = 0, 0, {}
    dtype = {"float64": "<f8", "int64": "<i8", "int32": "<i4"}
    with zipfile.ZipFile(path) as archive:
        wanted = [row["key"] + ".npy" for row in index]
        if len(wanted) != len(set(wanted)) or sorted(archive.namelist()) != sorted(wanted):
            raise ValueError("complete original NPZ roster differs")
        for row in index:
            raw = archive.read(row["key"] + ".npy")
            if raw[:6] != b"\x93NUMPY" or raw[6:8] not in (b"\x01\x00", b"\x02\x00", b"\x03\x00"):
                raise ValueError("original numeric NPY header")
            width = 2 if raw[6] == 1 else 4
            length = int.from_bytes(raw[8:8 + width], "little")
            if length > 4096:
                raise ValueError("bounded original NPY header")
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
            if capture and row["key"] in SMALL:
                if row["dtype"] != "float64" or row["shape"] not in ([], [6]):
                    raise ValueError("bounded original scalar diagnostic descriptor")
                small[row["key"]] = {"descriptor": row, "fp64_le_hex": payload.hex(),
                    "original_values": list(struct.unpack("<" + "d" * (len(payload) // 8), payload))}
    return count, size, small


def checkpoint(directory, entry, previous, original_arrays):
    receipt, post_receipt = entry["checkpoint"], entry["post_receipt"]
    if receipt["directory"] != directory.name or digest(directory / "MANIFEST.json") != receipt["manifest_sha256"]:
        raise ValueError("original checkpoint manifest receipt")
    manifest = json.loads(read(directory / "MANIFEST.json"))
    intent = json.loads(read(directory / "INTENT.json"))
    record = json.loads(read(directory / "RECORD.json"))
    post_raw = read(directory / "POST.json")
    post = json.loads(post_raw)
    if set(manifest["members"]) != {"INTENT.json", "RECORD.json", "ARRAYS.npz"} or \
            manifest["intent_sha256"] != receipt["intent_sha256"] or \
            (intent["source_commit"], intent["source_manifest_sha256"]) != (COMMIT, MANIFEST_SHA) or \
            (intent["point"], intent["stage"]) != (entry["point"], entry["stage"]) or \
            intent["new_model_fit_or_finite_trial_authorized"] or intent["previous"] != previous or \
            record["record"]["original_previous"] != previous or post["previous"] != previous:
        raise ValueError("complete intent, original return and prior manifest/POST chain")
    if post_receipt["path"] != str(directory / "POST.json") or post_receipt["status"] != "DURABLE_READBACK" or \
            post_receipt["bytes"] != len(post_raw) or post_receipt["sha256"] != hashed(post_raw) or \
            post["checkpoint"] != receipt or (post["point"], post["stage"]) != (entry["point"], entry["stage"]) or \
            entry["status"] != post["status"] or entry["status"] != record["record"]["status"]:
        raise ValueError("complete original post-event receipt")
    for name, pin in manifest["members"].items():
        path = directory / name
        if path.stat().st_size != pin["bytes"] or digest(path) != pin["sha256"]:
            raise ValueError("complete original checkpoint member")
    if entry["stage"] == "gradients":
        descriptors = {d["key"]: d for d in record["array_index"]}
        for original in original_arrays:
            expected = {"key": original["alias"], "shape": original["shape"], "dtype": original["dtype"],
                "bytes": original["bytes"], "raw_sha256": original["raw_sha256"]}
            if descriptors.get(original["alias"]) != expected:
                raise ValueError("retained gradient inputs differ from exact original array descriptors")
    count, size, small = verify_arrays(directory / "ARRAYS.npz", record["array_index"], entry["stage"] in ("gradients", "final_direction"))
    if size != receipt["numeric_array_bytes"]:
        raise ValueError("complete original checkpoint raw bytes")
    return {"manifest_sha256": receipt["manifest_sha256"], "post_sha256": post_receipt["sha256"]}, count, size, small, record["record"]


def verify_original():
    began, cpu = time.perf_counter(), time.process_time()
    source = json.loads(read(SOURCE / "SOURCE.json"))
    if (source["commit"], source["source_manifest_sha256"]) != (COMMIT, MANIFEST_SHA):
        raise ValueError("exact original executable source")
    pins_raw = read(SOURCE / "source/SOURCE_PINS.json")
    if hashed(pins_raw) != MANIFEST_SHA:
        raise ValueError("independently fixed original source manifest SHA")
    pins = json.loads(pins_raw)
    if source["files"] != {**pins["files"], "SOURCE_PINS.json": {"bytes": len(pins_raw), "sha256": MANIFEST_SHA}}:
        raise ValueError("complete independently fixed original source roster")
    for name, pin in source["files"].items():
        if Path(name).name != name or (SOURCE / "source" / name).stat().st_size != pin["bytes"] or digest(SOURCE / "source" / name) != pin["sha256"]:
            raise ValueError("complete original source bytes")
    directory = SOURCE / "results"
    result, returned = json.loads(read(directory / "RESULTS.json")), json.loads(read(SOURCE / "stdout"))
    execution = json.loads(read(SOURCE / "EXECUTION.json"))
    plan = json.loads(read(SOURCE / "source/COMMON_PROTECTION_INPUTS.json"))
    base_plan = json.loads(read(SOURCE / "source/GN_DIRECTION_PROTECTION_INPUTS.json"))
    if (result["source_commit"], result["source_manifest_sha256"]) != (COMMIT, MANIFEST_SHA) or \
            len(result["rows"]) != 8 or [r["point"] for r in result["rows"]] != [p["point"] for p in plan["points"]] or \
            returned["rows"] != [{k: r[k] for k in ("point", "status", "direction_proposed")} for r in result["rows"]]:
        raise ValueError("complete original eight-point result roster")
    count, size, stages, small = 0, 0, [], []
    previous = None
    expected_files = {"SOURCE_AND_INPUTS.json", "RESULTS.json"}
    labels = ["gradients", "whitening", *[f"support{i:02d}" for i in range(1, 64)], "final_direction"]
    for row, point, base_point in zip(result["rows"], plan["points"], base_plan["points"], strict=True):
        if row["completed_support_masks"] != list(range(1, 64)) or [c["stage"] for c in row["checkpoints"]] != labels:
            raise ValueError("complete original 63-support sequence")
        local, records = {}, {}
        expected_arrays = base_point["selected_arrays"] + point["additional_arrays"]
        for entry in row["checkpoints"]:
            stage = entry["stage"]
            if entry["point"] != point["point"]:
                raise ValueError("exact original point identity")
            previous, n, raw, values, record = checkpoint(directory / row["point"] / stage, entry, previous, expected_arrays)
            count += n
            size += raw
            local[stage], records[stage] = values, record
            stages.append(entry)
            expected_files.update(row["point"] + "/" + stage + "/" + name for name in ("INTENT.json", "RECORD.json", "ARRAYS.npz", "MANIFEST.json", "POST.json"))
        for item in row["supports"]:
            stage = f"support{item['mask']:02d}"
            if item["checkpoint"] != next(c for c in row["checkpoints"] if c["stage"] == stage) or item["status"] != records[stage]["status"]:
                raise ValueError("all original support outcomes retained")
        path = directory / row["point"] / "POINT_POST.json"
        original_row = {k: v for k, v in row.items() if k not in ("point_post_receipt", "wall_seconds_including_point_POST", "CPU_seconds_including_point_POST")}
        raw = read(path)
        receipt = row["point_post_receipt"]
        if json.loads(raw) != original_row or receipt["path"] != str(path) or receipt["bytes"] != len(raw) or receipt["sha256"] != hashed(raw):
            raise ValueError("complete original point POST return")
        expected_files.add(row["point"] + "/POINT_POST.json")
        if row["original_array_postchecks"] != [{"alias": d["alias"], "raw_bytes": d["bytes"], "raw_sha256": d["raw_sha256"]} for d in expected_arrays]:
            raise ValueError("all eleven original arrays preserved after point")
        final = records["final_direction"]
        selected = records.get(f"support{final.get('selected_mask', 0):02d}")
        small.append({"point": row["point"], "status": row["status"], "original_small_arrays": local,
            "final_record": final, "selected_support_record": selected,
            "all_support_statuses": [{k: s[k] for k in ("mask", "status", "score")} for s in row["supports"]],
            "new_numeric_work": 0, "values_decoded_from_original_fp64_only": True})
    observed = {str(p.relative_to(directory)) for p in directory.rglob("*") if p.is_file()}
    if observed != expected_files or stages != result["completed_stage_chain"] or previous != returned["last_stage"] or \
            len(stages) != returned["cost_including_summary"]["journal_completed_checkpoints"] or size != returned["cost_including_summary"]["journal_raw_array_bytes"]:
        raise ValueError("whole original member roster, chain or raw array count")
    pins = {str(Path(c["remote_directory"]) / "ARRAYS.npz"): c["npz"] for p in base_plan["points"] for c in p["checkpoints"].values()}
    reads = [r for r in result["input_audit"]["input_reads"] if r["kind"] == "npz"]
    if len(pins) != 32 or len(reads) != 32 or sum(p["bytes"] for p in pins.values()) != 48806968:
        raise ValueError("all original 32 NPZ references")
    for item in reads:
        pin = pins[item["path"]]
        if item["status"] != "VERIFIED_COMPLETE_BYTES" or (item["observed_bytes"], item["observed_sha256"]) != (pin["bytes"], pin["sha256"]):
            raise ValueError("original complete NPZ identity audit")
    for field in ("new_predictive_fits", "new_finite_trials", "new_future", "new_teacher", "new_encoder_kernel_science_N"):
        if result[field] != 0:
            raise ValueError("unexpected additional numerical work")
    if not all(returned["cap_checks"].values()) or returned["cap_checks"] != result["cap_checks"] or execution["exit_code"] != 0:
        raise ValueError("original terminal or operation cap report")
    absent_now = not os.path.lexists(BASE / "observability_train_v1")
    verified = {"source_files": len(source["files"]), "result_members": len(observed), "checkpoints": len(stages),
        "complete_primary_arrays": count, "complete_primary_array_bytes": size, "fixed_points": 8,
        "original_complete_NPZ_references": 32, "original_npz_bytes": 48806968, "original_selected_arrays": 88,
        "original_unknown_directory_absent_at_run_end": execution["original_unknown_directory_absent_after"],
        "original_unknown_directory_absent_at_archive": absent_now,
        "quarantine_HOLD": not (execution["original_unknown_directory_absent_after"] and result["original_UNKNOWN_output_absent_after"] and absent_now),
        "new_numeric_steps": 0, "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu}
    return verified, small


def archive(path, files):
    members = {str(p.relative_to(BASE)): {"size": p.stat().st_size, "sha256": digest(p)} for p in files}
    with path.open("xb") as stream:
        with tarfile.open(fileobj=stream, mode="w:gz") as target:
            for file in files:
                if file.is_symlink() or not file.is_file():
                    raise ValueError("regular owned archival members")
                target.add(file, arcname=str(file.relative_to(BASE)), recursive=False)
        stream.flush()
        os.fsync(stream.fileno())
    COST["create_only_bytes_written"] += path.stat().st_size
    with tarfile.open(path, "r:gz") as check:
        if len(check.getmembers()) != len(members):
            raise ValueError("complete archive count")
        for member in check:
            raw = check.extractfile(member).read()
            pin = members.pop(member.name)
            if len(raw) != pin["size"] or hashed(raw) != pin["sha256"]:
                raise ValueError("complete archive byte readback")
    if members:
        raise ValueError("missing archive member")
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": digest(path), "members": len(files)}


def main():
    began, cpu = time.perf_counter(), time.process_time()
    owned = False
    try:
        payload = json.load(sys.stdin)
        ROOT.mkdir(exist_ok=False)
        owned = True
        verified, small = verify_original()
        for name, text in payload["provenance"].items():
            if Path(name).name != name:
                raise ValueError("flat original provenance")
            write(ROOT / "provenance" / name, text.encode())
        write(ROOT / "SELECTED_ORIGINAL_SCALARS.json", encode({"schema": "hepta.common-protection-original-small-array-decoding.v1", "points": small,
            "new_gradient_or_solver_calls": 0, "interval_certificate": False}))
        files = sorted(p for p in SOURCE.rglob("*") if p.is_file()) + sorted((ROOT / "provenance").iterdir()) + [ROOT / "SELECTED_ORIGINAL_SCALARS.json"]
        index = {"schema": "hepta.common-protection-complete-originals.v1", "journal_verification": verified,
            "members": [{"name": str(p.relative_to(BASE)), "size": p.stat().st_size, "sha256": digest(p)} for p in files],
            "original_32_source_NPZ_referenced_not_duplicated": True, "new_numeric_steps": 0}
        index_path = ROOT / "INDEX.json"
        write(index_path, encode(index))
        files.append(index_path)
        full = archive(ROOT / "FULL_ARTIFACT.tar.gz", files)
        result = {"full_artifact": full, "index_sha256": digest(index_path), "journal_verification": verified,
            "wall_seconds_before_complete_and_metadata": time.perf_counter() - began,
            "CPU_seconds_before_complete_and_metadata": time.process_time() - cpu, "logical_cost_before_complete": dict(COST),
            "new_numeric_steps": 0, "byte_hash_header_and_original_scalar_decode_only": True}
        complete = ROOT / "COMPLETE.json"
        write(complete, encode(result))
        metadata = archive(ROOT / "METADATA.tar.gz", [p for p in files if p.suffix != ".npz"] + [complete])
        fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        print(json.dumps({**result, "metadata": metadata, "wall_seconds_including_metadata_and_fsync": time.perf_counter() - began,
            "CPU_seconds_including_metadata_and_fsync": time.process_time() - cpu, "logical_cost_including_metadata": COST}))
    except BaseException as error:
        failure = {"schema": "hepta.common-protection-archive-failure.v1", "error_type": type(error).__name__, "error": str(error),
            "traceback": traceback.format_exc(), "original_data_not_modified": True, "owned_archive_directory_created": owned,
            "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu, "cost": COST, "new_numeric_steps": 0}
        print(json.dumps(failure), flush=True)
        if owned:
            try:
                write(ROOT / "ARCHIVE_FAILURE.json", encode(failure))
            except BaseException as other:
                print(json.dumps({"original_failure": failure, "preservation_error": str(other)}), flush=True)
        raise


if __name__ == "__main__":
    main()
