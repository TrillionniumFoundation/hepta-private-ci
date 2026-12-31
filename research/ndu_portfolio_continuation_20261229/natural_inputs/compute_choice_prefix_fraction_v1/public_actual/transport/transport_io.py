"""Exact public retention after the dedicated supervisor proves ECHILD."""
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile

MIB = 1024 * 1024
MAX_SCIENCE_TOTAL = 6 * MIB
MAX_SCIENCE_FILE = 2 * MIB
MAX_ARCHIVE = 32 * MIB
MAX_DELIVERY = 24 * MIB
MAX_MANIFEST = 1 * MIB
MAX_WORKER_TREE = 48 * MIB


def pin(path, relative_to=None):
    path = Path(path)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("single-link regular retained file required")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(65536):
            digest.update(block)
    if path.stat().st_size != info.st_size:
        raise ValueError("file changed during identity read")
    return {"path": str(path.relative_to(relative_to)) if relative_to else str(path),
            "bytes": info.st_size, "sha256": digest.hexdigest()}


def write_json(path, obj):
    raw = (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2,
                      allow_nan=False) + "\n").encode()
    if len(raw) > MAX_MANIFEST:
        raise ValueError("bounded transport JSON")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(path)


def source_check(root, rows):
    result = []
    for item in rows:
        relative = Path(item["relative_path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("relative source path")
        observed = pin(root / relative)
        if (observed["bytes"], observed["sha256"]) != (item["bytes"], item["sha256"]):
            raise ValueError("frozen source changed: " + relative.as_posix())
        result.append(observed)
    return result


def scientific_files(root):
    if not root.exists():
        return []
    rows = []
    for path in sorted(root.iterdir()):
        if path.name not in {"QUALIFICATION.json", "PARTIAL.json", "PARTIAL.write"}:
            raise ValueError("unexpected scientific output name")
        item = pin(path)
        if item["bytes"] > MAX_SCIENCE_FILE:
            raise ValueError("scientific logical file exceeds frozen 2MiB")
        rows.append((path, "results/" + path.name, item))
    if len(rows) > 512 or sum(row[2]["bytes"] for row in rows) > MAX_SCIENCE_TOTAL:
        raise ValueError("scientific evidence exceeds frozen 6MiB")
    return rows


def stored_zip(target, rows):
    if len(rows) > 512 or len({name for _, name, _ in rows}) != len(rows):
        raise ValueError("bounded unique archive names")
    for source, name, before in rows:
        if (not name.isascii() or len(name) > 512 or Path(name).is_absolute()
                or ".." in Path(name).parts):
            raise ValueError("bounded relative archive member")
        if pin(source) != before:
            raise ValueError("original changed before archive")
    # ZIP_STORED avoids a guessed compression ratio. No complete archive is
    # ever copied into memory; the provider's 32MiB per-file limit still applies.
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_STORED,
                         allowZip64=False) as archive:
        for source, name, _ in rows:
            archive.write(source, arcname=name)
    result = pin(target)
    if result["bytes"] > MAX_ARCHIVE:
        raise ValueError("public archive per-file capacity")
    with zipfile.ZipFile(target, "r") as archive:
        if archive.namelist() != [name for _, name, _ in rows]:
            raise ValueError("archive exact member set")
        for source, name, before in rows:
            digest = hashlib.sha256()
            count = 0
            with archive.open(name) as stream:
                while block := stream.read(65536):
                    count += len(block)
                    digest.update(block)
            if (count, digest.hexdigest()) != (before["bytes"], before["sha256"]):
                raise ValueError("archive member CRC/hash/size")
            if pin(source) != before:
                raise ValueError("original changed after archive")
    return result


def retain(work, receipt, transport_rows):
    if receipt.get("complete_tree_quiescent") is not True:
        raise RuntimeError("no artifact IO without kernel ECHILD evidence")
    folder = work / "artifacts"
    folder.mkdir(mode=0o700, exist_ok=False)
    results = scientific_files(work / "results")
    public = []
    for source, name in transport_rows:
        item = pin(source)
        if name.startswith("logs/") and item["bytes"] > 4 * MIB:
            raise ValueError("scientific stream exceeds inherited 4MiB limit")
        public.append((source, name, item))
    if sum(row[2]["bytes"] for row in public) > 16 * MIB:
        raise ValueError("transport originals bounded at 16MiB")
    archives = [stored_zip(folder / "compute_prefix_results.zip", results),
                stored_zip(folder / "compute_prefix_transport.zip", public)]
    known = {str(source.resolve()) for source, _, _ in results + public}
    known.update(str(Path(row["path"]).resolve()) for row in archives)
    worker_before_manifest = []
    for path in sorted(work.rglob("*")):
        if path.is_dir() and not path.is_symlink():
            continue
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or str(path.resolve()) not in known:
            raise ValueError("worker file is not in the exact raw-or-archive inventory")
        worker_before_manifest.append({"path": str(path.relative_to(work)), "bytes": info.st_size})
    if {str((work / row["path"]).resolve()) for row in worker_before_manifest} != known:
        raise ValueError("worker raw and archive inventory incomplete")
    worker_bytes_before_manifest = sum(row["bytes"] for row in worker_before_manifest)
    manifest = {"schema": "hepta.compute-prefix-public-delivery.v1",
        "scientific_passed": receipt["scientific_passed"],
        "complete_tree_quiescent": True,
        "source_unchanged": receipt["source_unchanged"],
        "artifact_verification_passed": True,
        "archives": archives,
        "originals": [{"member": name, **item} for _, name, item in results + public],
        "scientific_original_bytes": sum(row[2]["bytes"] for row in results),
        "transport_original_bytes": sum(row[2]["bytes"] for row in public),
        "artifact_count_including_this_manifest": 3,
        "own_sha256_excluded_to_avoid_recursion": True,
        "returned_user_artifacts_including_manifest_bytes": 0, "own_bytes": 0,
        "returned_user_artifacts_limit_bytes": MAX_DELIVERY,
        "worker_tree_bytes_including_originals_archives_and_manifest": 0,
        "worker_tree_limit_bytes": MAX_WORKER_TREE,
        "worker_tree_files_before_this_manifest": worker_before_manifest,
        "worker_tree_excludes_provider_outer_files": True,
        "provider_artifact_limit_is_per_file_bytes": MAX_ARCHIVE,
        "formal_collect_total_limit_bytes": 40 * MIB,
        "provider_stdout_stderr_limit_each_bytes": 8 * MIB,
        "provider_streams_must_be_measured_after_collect": True,
        "passed": False}
    manifest["passed"] = bool(receipt["scientific_passed"] and receipt["source_unchanged"]
                                  and receipt.get("primary_error") is None)
    for _ in range(20):
        raw = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2,
                          allow_nan=False) + "\n").encode()
        inclusive = sum(row["bytes"] for row in archives) + len(raw)
        worker_inclusive = worker_bytes_before_manifest + len(raw)
        if (manifest["own_bytes"] == len(raw)
                and manifest["returned_user_artifacts_including_manifest_bytes"] == inclusive
                and manifest["worker_tree_bytes_including_originals_archives_and_manifest"] == worker_inclusive):
            break
        manifest["own_bytes"] = len(raw)
        manifest["returned_user_artifacts_including_manifest_bytes"] = inclusive
        manifest["worker_tree_bytes_including_originals_archives_and_manifest"] = worker_inclusive
    else:
        raise ValueError("delivery size fixed point")
    if len(raw) > MAX_MANIFEST or inclusive > MAX_DELIVERY or worker_inclusive > MAX_WORKER_TREE:
        raise ValueError("inclusive public delivery capacity")
    target = folder / "delivery_manifest.json"
    with target.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    actual = sum(path.stat().st_size for path in folder.iterdir())
    if actual != inclusive or len(list(folder.iterdir())) != 3:
        raise ValueError("inclusive directory readback")
    final_tree_bytes = sum(path.stat().st_size for path in work.rglob("*") if path.is_file())
    if final_tree_bytes != worker_inclusive:
        raise ValueError("worker full-tree byte readback")
    return manifest, pin(target)
