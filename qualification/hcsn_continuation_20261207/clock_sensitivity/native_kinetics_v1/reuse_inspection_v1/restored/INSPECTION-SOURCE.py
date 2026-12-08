"""Read original TRAIN/head bytes and headers only; never import NumPy."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import time
import zipfile

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
TRAIN = BASE / "observability_train_controlled_v2/results"
HEADS = BASE / "supervised_coefficient_basis_fit_v1/results"
OUTPUT = BASE / "native_kinetics_readout_reuse_inspection_v1"
PINS = {
    "structural_migration_complete_v1.tar.gz": "b2d9955a949fd85dabc94d602bd7b80459dc0151c94cefffee2be0b69eabed26",
    "observability_train_controlled_v2/results/MANIFEST.json": "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e",
    "observability_train_controlled_v2/results/TRAIN.npz": "bca551c7120d597075e275279c1df00952f4f5d926d3ed46bce189fd53d9318a",
    "observability_train_controlled_v2/results/INPUT_SEAL.json": "7992515870964446c911c2b2207cd4ef0845bcb228bb3309b5c67ba1ddbcf17d",
    "observability_train_controlled_v2/results/TRAIN-930823.events": "c5018a1c144ebbd9cd03954fc6564c88c3dceefa3515a56b440d55156281e2b5",
    "observability_train_controlled_v2/results/TRAIN-930827.events": "e07e98302c1d1e36c40f1a68cf51b228aa9cfda50932abb6703c3923a5134f25",
    "supervised_coefficient_basis_fit_v1/results/BASIS_HEADS.npz": "5517b3f315d46df2b07ef7cba4901ec21ef122a797a71ef34ca12af6e7eba283",
    "supervised_coefficient_basis_fit_v1/results/HEAD_SEAL.json": "30c009e72e2c7a121066393c4b4ab5f93d159e97e5a04b828bb0401d34bc06b9",
    "supervised_coefficient_basis_fit_v1/results/MANIFEST.json": "514b2cafbbba0769d1623c50495d914e8ef1f1da77ce73be60d495331e830f5d",
}
MODELS = ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(name, raw):
    path = OUTPUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        if handle.write(raw) != len(raw):
            raise OSError("partial original metadata write")
        handle.flush()
        os.fsync(handle.fileno())


def document(name, value):
    write(name, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())


def checked(relative, costs, reads):
    begin = time.perf_counter()
    path = BASE / relative
    with path.open("rb") as handle:
        first = os.fstat(handle.fileno())
        raw = handle.read(64 * 1024 * 1024 + 1)
        last = os.fstat(handle.fileno())
    costs["original_file_bytes"] += len(raw)
    actual = sha(raw)
    read = {"path": str(path), "bytes": len(raw), "sha256": actual,
        "expected_sha256": PINS[relative], "seconds": time.perf_counter() - begin}
    reads.append(read)
    if len(raw) > 64 * 1024 * 1024 or actual != PINS[relative] or any(getattr(first, k) != getattr(last, k)
            for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")):
        raise ValueError("original immutable file identity: " + relative)
    return raw


def header(archive, key, shape, costs):
    name = key + ".npy"
    item = archive.getinfo(name)
    if item.file_size > 16 * 1024 * 1024:
        raise ValueError("bounded original NPY member")
    raw = archive.read(name)
    costs["original_npy_member_bytes"] += len(raw)
    if raw[:6] != b"\x93NUMPY" or raw[6:8] not in (b"\x01\x00", b"\x02\x00", b"\x03\x00"):
        raise ValueError("original NPY magic/version")
    length_size = 2 if raw[6] == 1 else 4
    length = int.from_bytes(raw[8:8 + length_size], "little")
    start = 8 + length_size
    if length > 65536 or start + length > len(raw):
        raise ValueError("bounded original NPY header")
    record = ast.literal_eval(raw[start:start + length].decode("utf-8" if raw[6] == 3 else "latin1").strip())
    if record != {"descr": "<f8", "fortran_order": False, "shape": tuple(shape)}:
        raise ValueError("exact C-order FP64 original NPY shape/header")
    payload = raw[start + length:]
    count = 1
    for width in shape:
        count *= width
    if len(payload) != count * 8:
        raise ValueError("complete original NPY raw byte extent")
    costs["original_npy_raw_hash_bytes"] += len(payload)
    costs["npy_headers"] += 1
    return {"key": key, "shape": list(shape), "dtype": "<f8", "bytes": len(payload),
        "raw_sha256": sha(payload), "npy_bytes": len(raw), "npy_sha256": sha(raw),
        "header_bytes": start + length, "float_values_decoded": 0}


def inspect(costs, reads):
    arrays, members = [], []
    raw = checked("structural_migration_complete_v1.tar.gz", costs, reads)
    if len(raw) != 4_748_815:
        raise ValueError("original structural complete archive size")
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        roster = archive.getmembers()
        if len(roster) > 1000 or len({m.name for m in roster}) != len(roster):
            raise ValueError("bounded unambiguous structural tar roster")
        document("STRUCTURAL-MEMBER-INDEX.json", {"members": [{"name": m.name, "bytes": m.size, "regular": m.isfile()} for m in roster]})
        for suffix in ("base/ANCHOR.json", "base/capsule/CONTRACT.json", "base/capsule/MANIFEST.json"):
            found = [m for m in roster if m.name.endswith("/" + suffix) or m.name == suffix]
            if len(found) != 1 or not found[0].isfile() or found[0].size > 1024 * 1024:
                raise ValueError("unique complete original base metadata: " + suffix)
            body = archive.extractfile(found[0]).read()
            costs["original_tar_member_bytes"] += len(body)
            members.append({"name": found[0].name, "bytes": len(body), "sha256": sha(body)})
            write("structural/" + suffix, body)
    data = {}
    for relative in PINS:
        if relative.endswith(".tar.gz"):
            continue
        value = checked(relative, costs, reads)
        data[relative] = value
        if not relative.endswith(".npz"):
            write("originals/" + relative, value)
    train_name = "observability_train_controlled_v2/results/TRAIN.npz"
    heads_name = "supervised_coefficient_basis_fit_v1/results/BASIS_HEADS.npz"
    with zipfile.ZipFile(io.BytesIO(data[train_name])) as train, zipfile.ZipFile(io.BytesIO(data[heads_name])) as heads:
        for archive in (train, heads):
            if len(archive.namelist()) != len(set(archive.namelist())) or len(archive.namelist()) > 4096:
                raise ValueError("unambiguous bounded original NPZ roster")
        for seed in (930823, 930827):
            arrays.append({"archive": train_name, **header(train, f"{seed}__target_10", (64, 4, 4), costs)})
            for model in MODELS:
                prefix = f"{seed}__{model}"
                for dt in (0.025, 0.0125):
                    arrays.append({"archive": train_name, **header(train, prefix + f"__{dt}__aligned", (64, 4, 226), costs)})
                for field, shape in (("provisional_weights", (226, 4)), ("provisional_scale", (226,)),
                        ("provisional_target_scale", (4,)), ("provisional_train_prediction", (2, 64, 4, 4))):
                    arrays.append({"archive": heads_name, **header(heads, prefix + "__" + field, shape, costs)})
    if len(arrays) != 50 or costs["npy_headers"] != 50:
        raise ValueError("complete fixed reuse descriptor roster")
    document("REUSE-DESCRIPTORS.json", {"schema": "hepta.kinetic-original-reuse-descriptors.v1", "arrays": arrays,
        "structural_members": members, "source_files": reads, "cost": costs,
        "new_forward": 0, "new_fit": 0, "numpy_imported": "numpy" in sys.modules,
        "new_teacher": 0, "future_read": 0, "target_numeric_values_decoded": 0,
        "historical_target_raw_bytes_hashed": 16384, "reuse_admitted": False})


def main():
    costs = {key: 0 for key in ("original_file_bytes", "original_tar_member_bytes", "original_npy_member_bytes", "original_npy_raw_hash_bytes", "npy_headers")}
    reads, created = [], False
    began, cpu = time.perf_counter(), time.process_time()
    try:
        OUTPUT.mkdir(parents=True, exist_ok=False)
        created = True
        write("INSPECTION-SOURCE.py", ORIGINAL_SOURCE)
        original_unknown_absent = not os.path.lexists(BASE / "observability_train_v1")
        document("PRECONDITION.json", {"original_unknown_directory_absent": original_unknown_absent,
            "new_allocation": False, "old_unknown_execution_cost": "UNKNOWN", "pid": os.getpid()})
        if not original_unknown_absent:
            raise RuntimeError("original UNKNOWN output appeared; do not merge or rerun")
        inspect(costs, reads)
        if os.path.lexists(BASE / "observability_train_v1"):
            raise RuntimeError("original UNKNOWN output appeared during read-only inspection")
        result = {"status": "BYTE_HEADERS_CAPTURED_ONLY", "cost": costs, "reads": reads,
            "seconds_before_archive": time.perf_counter() - began, "cpu_seconds_before_archive": time.process_time() - cpu,
            "new_fit": 0, "new_forward": 0, "new_teacher": 0, "numpy_imported": "numpy" in sys.modules}
        document("RETURN.json", result)
        index = [{"name": str(p.relative_to(OUTPUT)), "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
            for p in sorted(OUTPUT.rglob("*")) if p.is_file()]
        document("INDEX.json", {"members": index})
        archive_path = OUTPUT / "METADATA.tar.xz"
        with tarfile.open(archive_path, "x:xz") as archive:
            for item in index:
                archive.add(OUTPUT / item["name"], arcname=item["name"], recursive=False)
            archive.add(OUTPUT / "INDEX.json", arcname="INDEX.json", recursive=False)
        result["metadata_archive"] = {"path": str(archive_path), "bytes": archive_path.stat().st_size, "sha256": sha(archive_path.read_bytes())}
        result["actual_total_seconds"] = time.perf_counter() - began
        result["actual_total_cpu_seconds"] = time.process_time() - cpu
        result["original_unknown_directory_absent_after"] = not os.path.lexists(BASE / "observability_train_v1")
        print(json.dumps(result, sort_keys=True), flush=True)
    except BaseException as error:
        failure = {"error": repr(error), "cost": costs, "reads": reads, "seconds": time.perf_counter() - began,
            "cpu_seconds": time.process_time() - cpu, "new_fit": 0, "new_forward": 0, "new_teacher": 0}
        if created:
            document("FAILURE.json", failure)
        print(json.dumps(failure, sort_keys=True), flush=True)
        raise


if __name__ == "__main__":
    main()
