"""Hash and preserve completed direction returns; no numerical re-execution."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile
import time
import zipfile

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
SOURCE = BASE / "functional_K20_GN_protection_directions_v1"
ROOT = BASE / "functional_K20_GN_protection_directions_complete_v1"
SOURCE_COMMIT = "93c6363a69ec80c03a2200e81763546d4b359c22"
COST = {"logical_complete_read_bytes": 0, "logical_complete_read_calls": 0, "SHA_input_bytes": 0,
    "decoded_NPY_raw_bytes": 0, "decoded_NPY_members": 0, "create_only_bytes_written": 0}


def read(path):
    raw = path.read_bytes()
    COST["logical_complete_read_bytes"] += len(raw)
    COST["logical_complete_read_calls"] += 1
    return raw


def hash_raw(raw):
    COST["SHA_input_bytes"] += len(raw)
    return hashlib.sha256(raw).hexdigest()


def digest(path):
    return hash_raw(read(path))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        written = out.write(data)
        COST["create_only_bytes_written"] += written
        if written != len(data):
            raise IOError("short_create_only_archive_write")
        out.flush()
        os.fsync(out.fileno())


def verify_arrays(path, index):
    count, size = 0, 0
    with zipfile.ZipFile(path) as archive:
        if len(archive.namelist()) != len(index) or set(archive.namelist()) != {r["key"] + ".npy" for r in index}:
            raise ValueError("complete_NPZ_member_roster")
        for expected in index:
            raw = archive.read(expected["key"] + ".npy")
            if raw[:6] != b"\x93NUMPY" or raw[6:8] not in (b"\x01\x00", b"\x02\x00", b"\x03\x00"):
                raise ValueError("original_numeric_array_header")
            width = 2 if raw[6] == 1 else 4
            length = int.from_bytes(raw[8:8 + width], "little")
            offset = 8 + width + length
            header = ast.literal_eval(raw[8 + width:offset].decode("utf8" if raw[6] == 3 else "latin1").strip())
            payload = raw[offset:]
            COST["decoded_NPY_raw_bytes"] += len(payload)
            COST["decoded_NPY_members"] += 1
            if header["fortran_order"] or header["descr"] != "<f8" or expected["dtype"] != "float64" \
                    or list(header["shape"]) != expected["shape"] or len(payload) != expected["bytes"] \
                    or hash_raw(payload) != expected["raw_sha256"]:
                raise ValueError("complete_original_FP64_C_order_array_bytes")
            count += 1
            size += len(payload)
    return count, size


def verify_original():
    began, cpu = time.perf_counter(), time.process_time()
    source = json.loads(read(SOURCE / "SOURCE.json"))
    for name, expected in source["files"].items():
        path = SOURCE / "source" / name
        if Path(name).name != name or path.stat().st_size != expected["bytes"] or digest(path) != expected["sha256"]:
            raise ValueError("exact_executed_source_member")
    result_path = SOURCE / "results"
    result = json.loads(read(result_path / "RESULTS.json"))
    returned = json.loads(read(SOURCE / "stdout"))
    plan = json.loads(read(SOURCE / "source" / "GN_DIRECTION_PROTECTION_INPUTS.json"))
    roster = [point["point"] for point in plan["points"]]
    if result["source_commit"] != SOURCE_COMMIT or source["commit"] != SOURCE_COMMIT \
            or len(roster) != 8 or [row["point"] for row in result["rows"]] != roster \
            or not result["all_eight_complete"] or not all(result["cap_checks"].values()) \
            or not all(result["complete_count_checks"].values()):
        raise ValueError("exact_completed_unique_direction_run")
    expected_files = {"RESULTS.json", "SOURCE_AND_INPUTS.json"} | {point + "/" + name
        for point in roster for name in ("INTENT.json", "RECORD.json", "ARRAYS.npz", "MANIFEST.json")}
    observed = {str(path.relative_to(result_path)) for path in result_path.rglob("*") if path.is_file()}
    if observed != expected_files:
        raise ValueError("complete_original_result_roster")
    checkpoint_count, array_count, raw_bytes, previous = 0, 0, 0, None
    for row, point in zip(result["rows"], plan["points"], strict=True):
        directory = result_path / row["point"]
        receipt = row["checkpoint"]
        if receipt["directory"] != row["point"] or digest(directory / "MANIFEST.json") != receipt["manifest_sha256"]:
            raise ValueError("exact_complete_checkpoint_receipt")
        manifest = json.loads(read(directory / "MANIFEST.json"))
        intent = json.loads(read(directory / "INTENT.json"))
        record = json.loads(read(directory / "RECORD.json"))
        if set(manifest["members"]) != {"INTENT.json", "RECORD.json", "ARRAYS.npz"} \
                or intent["previous_checkpoint"] != previous or intent["original_point"] != point["point"] \
                or intent["source_commit"] != SOURCE_COMMIT or intent["original_checkpoints"] != point["checkpoints"]:
            raise ValueError("full_original_fixed_roster_chain")
        for name, expected in manifest["members"].items():
            path = directory / name
            if path.is_symlink() or path.stat().st_size != expected["bytes"] or digest(path) != expected["sha256"]:
                raise ValueError("complete_checkpoint_member_bytes")
        for name in ("status", "protected_components", "total_J", "operations", "original_cached_gradient_dot"):
            if record["record"][name] != row[name]:
                raise ValueError("original_raw_return_and_complete_result_differ")
        index = {array["key"]: array for array in record["array_index"]}
        for expected in point["selected_arrays"]:
            array = index[expected["alias"]]
            if any(array[name] != expected[name] for name in ("shape", "dtype", "bytes", "raw_sha256")):
                raise ValueError("exact_original_selected_input_bytes_not_retained")
        n, size = verify_arrays(directory / "ARRAYS.npz", record["array_index"])
        checkpoint_count += 1; array_count += n; raw_bytes += size; previous = receipt["manifest_sha256"]
    original_npz = {str(Path(point["checkpoints"][label]["remote_directory"]) / "ARRAYS.npz"): point["checkpoints"][label]["npz"]
        for point in plan["points"] for label in point["checkpoints"]}
    observed_npz = [row for row in result["audit"]["input_reads"] if row["kind"] == "npz"]
    if len(original_npz) != 32 or len(observed_npz) != 32:
        raise ValueError("complete_original_32_NPZ_identity_audit")
    for row in observed_npz:
        pin = original_npz[row["path"]]
        if row["status"] != "VERIFIED_COMPLETE_BYTES" or row["observed_bytes"] != pin["bytes"] \
                or row["observed_sha256"] != pin["sha256"] or row["observed_prefix_only_if_oversized"]:
            raise ValueError("original_same_buffer_verification_did_not_complete")
    if (checkpoint_count, array_count, raw_bytes) != (8, 240, 23306304) \
            or raw_bytes != returned["cost_including_summary"]["journal_raw_array_bytes"]:
        raise ValueError("all_actual_input_intermediate_return_arrays_required")
    return {"source_files": len(source["files"]), "result_members": len(observed), "checkpoints": checkpoint_count,
        "complete_primary_arrays": array_count, "complete_primary_array_bytes": raw_bytes,
        "original_32_NPZ_same_buffer_verification_retained": True, "original_NPZ_bytes_not_redecoded_by_archival": 48806968,
        "fixed_direction_points": 8, "new_numeric_steps": 0, "seconds": time.perf_counter() - began,
        "CPU_seconds": time.process_time() - cpu}


def archive(path, files):
    members = {str(p.relative_to(BASE)): {"size": p.stat().st_size, "sha256": digest(p)} for p in files}
    with path.open("xb") as raw:
        with tarfile.open(fileobj=raw, mode="w:gz") as target:
            for p in files:
                if p.is_symlink() or not p.is_file():
                    raise ValueError("regular_original_archive_members")
                target.add(p, arcname=str(p.relative_to(BASE)), recursive=False)
        raw.flush(); os.fsync(raw.fileno())
    COST["create_only_bytes_written"] += path.stat().st_size
    with tarfile.open(path, "r:gz") as check:
        if len(check.getmembers()) != len(members):
            raise ValueError("archive_member_count")
        for member in check:
            raw = check.extractfile(member).read()
            expected = members.pop(member.name)
            if len(raw) != expected["size"] or hash_raw(raw) != expected["sha256"]:
                raise ValueError("complete_archive_readback")
    if members:
        raise ValueError("archive_member_missing")
    return {"path": str(path), "size": path.stat().st_size, "sha256": digest(path), "members": len(files)}



def main():
    began, cpu = time.perf_counter(), time.process_time()
    payload = json.load(sys.stdin)
    verified = verify_original()
    ROOT.mkdir(exist_ok=False)
    for name, text in payload["provenance"].items():
        if Path(name).name != name:
            raise ValueError("flat_original_provenance")
        write(ROOT / "provenance" / name, text.encode())
    files = sorted(path for path in SOURCE.rglob("*") if path.is_file()) + sorted((ROOT / "provenance").iterdir())
    index = {"schema": "hepta.original-GN-direction-protection-complete.v1", "journal_verification": verified,
        "members": [{"name": str(path.relative_to(BASE)), "size": path.stat().st_size, "sha256": digest(path)} for path in files],
        "original_32_complete_source_NPZ_referenced_not_duplicated": True, "new_numeric_steps": 0}
    index_path = ROOT / "INDEX.json"
    write(index_path, (json.dumps(index, indent=2) + "\n").encode())
    files.append(index_path)
    full = archive(ROOT / "FULL_ARTIFACT.tar.gz", files)
    result = {"full_derived_artifact": full, "index_sha256": digest(index_path), "journal_verification": verified,
        "seconds_before_complete_and_metadata": time.perf_counter() - began,
        "CPU_seconds_before_complete_and_metadata": time.process_time() - cpu, "logical_cost_before_complete": dict(COST),
        "new_numeric_steps": 0, "byte_hash_header_validation_only": True}
    complete = ROOT / "COMPLETE.json"
    write(complete, (json.dumps(result, indent=2) + "\n").encode())
    metadata = archive(ROOT / "METADATA.tar.gz", [path for path in files if path.suffix != ".npz"] + [complete])
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({**result, "metadata": metadata, "seconds_including_metadata_and_fsync": time.perf_counter() - began,
        "CPU_seconds_including_metadata_and_fsync": time.process_time() - cpu, "logical_cost_including_metadata": COST}))


if __name__ == "__main__":
    main()
