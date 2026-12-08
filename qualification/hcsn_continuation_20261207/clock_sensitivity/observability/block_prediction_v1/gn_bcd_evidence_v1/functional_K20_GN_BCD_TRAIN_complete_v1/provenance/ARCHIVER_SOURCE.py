"""Archive the already observed GN/BCD run; hash bytes, never rerun its math."""
import ast
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tarfile
import time
import zipfile

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
SOURCE = BASE / "functional_K20_GN_BCD_TRAIN_v1"
ROOT = BASE / "functional_K20_GN_BCD_TRAIN_complete_v1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        if out.write(data) != len(data):
            raise IOError("short_create_only_archive_write")
        out.flush()
        os.fsync(out.fileno())


def verify_arrays(path, index):
    count, size = 0, 0
    dtype = {"float64": "<f8", "int64": "<i8", "int32": "<i4", "bool": "|b1"}
    with zipfile.ZipFile(path) as archive:
        if len(archive.namelist()) != len(index) or set(archive.namelist()) != {r["key"] + ".npy" for r in index}:
            raise ValueError("complete_NPZ_member_roster")
        for expected in index:
            raw = archive.read(expected["key"] + ".npy")
            if raw[:6] != b"\x93NUMPY" or raw[6:8] not in (b"\x01\x00", b"\x02\x00", b"\x03\x00"):
                raise ValueError("registered_numeric_array_header")
            width = 2 if raw[6] == 1 else 4
            length = int.from_bytes(raw[8:8 + width], "little")
            offset = 8 + width + length
            header = ast.literal_eval(raw[8 + width:offset].decode("utf8" if raw[6] == 3 else "latin1").strip())
            payload = raw[offset:]
            if header["fortran_order"] or header["descr"] != dtype.get(expected["dtype"]) \
                    or list(header["shape"]) != expected["shape"] or len(payload) != expected["bytes"] \
                    or hashlib.sha256(payload).hexdigest() != expected["raw_sha256"]:
                raise ValueError("complete_original_C_order_array_bytes")
            count += 1
            size += len(payload)
    return count, size


def verify_step(directory, receipt, previous):
    if digest(directory / "MANIFEST.json") != receipt["manifest_sha256"]:
        raise ValueError("checkpoint_receipt")
    manifest = json.loads((directory / "MANIFEST.json").read_text())
    intent = json.loads((directory / "INTENT.json").read_text())
    record = json.loads((directory / "RECORD.json").read_text())
    if set(manifest["members"]) != {"INTENT.json", "RECORD.json", "ARRAYS.npz"}:
        raise ValueError("complete_checkpoint_members")
    for name, expected in manifest["members"].items():
        path = directory / name
        if path.stat().st_size != expected["bytes"] or digest(path) != expected["sha256"]:
            raise ValueError("checkpoint_member_bytes")
    if previous is not None and intent["previous_checkpoint_sha256"] != previous:
        raise ValueError("same_branch_checkpoint_chain")
    count, size = verify_arrays(directory / "ARRAYS.npz", record["array_index"])
    return receipt["manifest_sha256"], count, size


def verify_original():
    began = time.perf_counter()
    source = json.loads((SOURCE / "SOURCE.json").read_text())
    for name, expected in source["files"].items():
        path = SOURCE / "source" / name
        if Path(name).name != name or path.stat().st_size != expected["bytes"] or digest(path) != expected["sha256"]:
            raise ValueError("exact_executed_source_member")
    result_path = SOURCE / "results"
    manifest = json.loads((result_path / "MANIFEST.json").read_text())
    observed = {str(p.relative_to(result_path)) for p in result_path.rglob("*") if p.is_file()}
    if observed != set(manifest) | {"MANIFEST.json"}:
        raise ValueError("complete_result_file_roster")
    for name, expected in manifest.items():
        path = result_path / name
        if not path.resolve().is_relative_to(result_path.resolve()) or path.is_symlink() \
                or path.stat().st_size != expected["bytes"] or digest(path) != expected["sha256"]:
            raise ValueError("complete_result_file_bytes")
    result = json.loads((result_path / "RESULTS.json").read_text())
    returned = json.loads((SOURCE / "stdout").read_text())
    if result["source_commit"] != "cac92e1c7db727f80934fe5a2bda2404bbc24b49" \
            or result["source_commit"] != source["commit"] or len(result["rows"]) != 8:
        raise ValueError("fixed_unique_source_and_roster")
    checkpoints, arrays, raw_bytes, methods = 0, 0, 0, 0
    for row in result["rows"]:
        directory = result_path / f"{row['seed']}__{row['model']}"
        initial, n, size = verify_step(directory / "initial", row["initial_checkpoint"]["checkpoint"], None)
        checkpoints += 1; arrays += n; raw_bytes += size
        if set(row["methods"]) != {"GN", "BCD"}:
            raise ValueError("both_original_methods_retained")
        for method, outcome in row["methods"].items():
            previous = initial
            steps = ([outcome["direction"]] if method == "GN" else []) + outcome["events"]
            for step in steps:
                receipt = step["checkpoint"]
                previous, n, size = verify_step(directory / method / receipt["directory"], receipt, previous)
                checkpoints += 1; arrays += n; raw_bytes += size
            if previous != outcome["last_checkpoint"]:
                raise ValueError("last_actual_branch_checkpoint")
            _, n, size = verify_step(directory / method / "final", outcome["final_checkpoint"], previous)
            checkpoints += 1; arrays += n; raw_bytes += size; methods += 1
    if checkpoints != returned["cost_including_summary_io"]["journal_completed_checkpoints"] \
            or raw_bytes != returned["cost_including_summary_io"]["journal_raw_array_bytes"] or methods != 16:
        raise ValueError("all_actual_steps_arrays_and_cost")
    return {"source_files": len(source["files"]), "result_members": len(observed), "checkpoints": checkpoints,
        "complete_primary_arrays": arrays, "complete_primary_array_bytes": raw_bytes, "method_endpoints": methods,
        "new_numeric_steps": 0, "seconds": time.perf_counter() - began}


def archive(path, files):
    members = {str(p.relative_to(BASE)): {"size": p.stat().st_size, "sha256": digest(p)} for p in files}
    with path.open("xb") as raw:
        with tarfile.open(fileobj=raw, mode="w:gz") as target:
            for p in files:
                if p.is_symlink() or not p.is_file():
                    raise ValueError("regular_original_archive_members")
                target.add(p, arcname=str(p.relative_to(BASE)), recursive=False)
        raw.flush(); os.fsync(raw.fileno())
    with tarfile.open(path, "r:gz") as check:
        if len(check.getmembers()) != len(members):
            raise ValueError("archive_member_count")
        for member in check:
            raw = check.extractfile(member).read()
            expected = members.pop(member.name)
            if len(raw) != expected["size"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
                raise ValueError("complete_archive_readback")
    if members:
        raise ValueError("archive_member_missing")
    return {"path": str(path), "size": path.stat().st_size, "sha256": digest(path), "members": len(files)}


def main():
    began = time.perf_counter()
    payload = json.load(sys.stdin)
    verified = verify_original()
    ROOT.mkdir(exist_ok=False)
    for name, text in payload["provenance"].items():
        if Path(name).name != name:
            raise ValueError("flat_original_provenance")
        write(ROOT / "provenance" / name, text.encode())
    files = sorted(p for p in SOURCE.rglob("*") if p.is_file()) + sorted((ROOT / "provenance").iterdir())
    index = {"schema": "hepta.K20-GN-BCD-complete-originals.v1", "journal_verification": verified,
        "members": [{"name": str(p.relative_to(BASE)), "size": p.stat().st_size, "sha256": digest(p)} for p in files],
        "all_original_parent_archives_referenced_not_duplicated": True, "new_numeric_steps": 0}
    index_path = ROOT / "INDEX.json"
    write(index_path, (json.dumps(index, indent=2) + "\n").encode())
    files.append(index_path)
    full = archive(ROOT / "FULL_ARTIFACT.tar.gz", files)
    result = {"full_derived_artifact": full, "index_sha256": digest(index_path), "journal_verification": verified,
        "seconds_before_complete_and_metadata": time.perf_counter() - began, "new_numeric_steps": 0}
    complete = ROOT / "COMPLETE.json"
    write(complete, (json.dumps(result, indent=2) + "\n").encode())
    metadata = archive(ROOT / "METADATA.tar.gz", [p for p in files if p.suffix != ".npz"] + [complete])
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({**result, "metadata": metadata, "seconds_including_metadata_and_fsync": time.perf_counter() - began}))


if __name__ == "__main__":
    main()
