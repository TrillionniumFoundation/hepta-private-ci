"""Exact public retention after the dedicated supervisor proves ECHILD."""
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile

MIB = 1024 * 1024
MAX_SCIENCE_TOTAL = 4 * MIB
MAX_SCIENCE_FILE = 2 * MIB
MAX_ARCHIVE = 2 * MIB
MAX_DELIVERY = 6 * MIB + 128 * 1024
MAX_MANIFEST = 128 * 1024
MAX_RETAINED = 8 * MIB
MAX_TRANSPORT_RAW = 1536 * 1024
UPLOADED_SOURCE_RESERVED = 256 * 1024
OUTER_STREAMS_RESERVED = 128 * 1024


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
    limit = 8192 if Path(path).name in {"ENVIRONMENT.json", "SUPERVISION_COMMAND.json"} else 65536
    if len(raw) > limit:
        raise ValueError("bounded per-name transport JSON")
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
        if path.name not in {"QUALIFICATION.json", "PARTIAL.json"}:
            raise ValueError("unexpected scientific output name")
        item = pin(path)
        if item["bytes"] > MAX_SCIENCE_FILE:
            raise ValueError("scientific logical file exceeds frozen 2MiB")
        rows.append((path, "results/" + path.name, item))
    if len(rows) > 256 or sum(row[2]["bytes"] for row in rows) > MAX_SCIENCE_TOTAL:
        raise ValueError("scientific evidence exceeds frozen 4MiB")
    return rows


def stored_zip(target, rows):
    if len(rows) > 256 or len({name for _, name, _ in rows}) != len(rows):
        raise ValueError("bounded unique archive names")
    for source, name, before in rows:
        if (not name.isascii() or len(name) > 512 or Path(name).is_absolute()
                or ".." in Path(name).parts):
            raise ValueError("bounded relative archive member")
        if pin(source) != before:
            raise ValueError("original changed before archive")
    # ZIP_STORED avoids a guessed compression ratio. No complete archive is
    # ever copied into memory; the stricter 2MiB transport archive cap still applies.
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
        if name.startswith("logs/") and item["bytes"] > 65536:
            raise ValueError("scientific stream exceeds fixed 64KiB retention allowance")
        public.append((source, name, item))
    transport_bytes = sum(row[2]["bytes"] for row in public)
    if transport_bytes > MAX_TRANSPORT_RAW:
        raise ValueError("all raw transport originals exceed 1.5MiB")
    archive = stored_zip(folder / "interval_transport.zip", public)
    known = {str(source.resolve()) for source, _, _ in results + public}
    known.add(str(Path(archive["path"]).resolve()))
    worker_files = []
    for path in sorted(work.rglob("*")):
        if path.is_dir() and not path.is_symlink():
            continue
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or str(path.resolve()) not in known):
            raise ValueError("worker file is outside the raw-original and archive inventory")
        worker_files.append({"path":str(path.relative_to(work)),"bytes":info.st_size})
    if {str((work / row["path"]).resolve()) for row in worker_files} != known:
        raise ValueError("worker inventory incomplete")
    worker_before_manifest = sum(row["bytes"] for row in worker_files)
    direct = [{"artifact":name, **item} for _, name, item in results]
    complete_results = {row["artifact"] for row in direct} == {
        "results/QUALIFICATION.json","results/PARTIAL.json"}
    passed = bool(receipt.get("scientific_passed") is True
                  and receipt.get("source_unchanged") is True
                  and receipt.get("primary_error") is None and complete_results)
    manifest = {
        "schema":"hepta.finite-census-interval-public-delivery.v1",
        "passed":passed,"scientific_passed":receipt["scientific_passed"],
        "complete_tree_quiescent":True,"source_unchanged":receipt["source_unchanged"],
        "artifact_verification_passed":True,"direct_original_results":direct,
        "transport_archive":archive,
        "originals":[{"member":name, **item} for _,name,item in results + public],
        "direct_results_are_not_copied_or_archived":True,
        "scientific_original_bytes":sum(row[2]["bytes"] for row in results),
        "transport_original_bytes":transport_bytes,
        "artifact_count_including_this_manifest":len(direct)+2,
        "declared_success_artifact_count":4,
        "missing_original_results_are_not_synthesized":True,
        "own_sha256_excluded_to_avoid_recursion":True,
        "own_bytes":0,"returned_user_artifacts_including_manifest_bytes":0,
        "returned_user_artifacts_limit_bytes":MAX_DELIVERY,
        "worker_tree_bytes_including_originals_archive_manifest":0,
        "uploaded_source_reserved_bytes":UPLOADED_SOURCE_RESERVED,
        "provider_stdout_stderr_reserved_combined_bytes":OUTER_STREAMS_RESERVED,
        "retained_upper_bytes_including_uploaded_source_and_outer_reserves":0,
        "retained_limit_bytes":MAX_RETAINED,
        "provider_outer_streams_require_actual_collection_measurement":True,
        "provider_per_artifact_limit_bytes":33554432,
        "provider_stdout_stderr_limit_each_bytes":8388608,
        "provider_caps_unchanged":True,
        "worker_tree_files_before_this_manifest":worker_files}
    for _ in range(20):
        raw=(json.dumps(manifest,ensure_ascii=False,sort_keys=True,indent=2,
                        allow_nan=False)+"\n").encode()
        returned=sum(row["bytes"] for row in direct)+archive["bytes"]+len(raw)
        worker=worker_before_manifest+len(raw)
        retained_bound=worker+UPLOADED_SOURCE_RESERVED+OUTER_STREAMS_RESERVED
        if (manifest["own_bytes"]==len(raw)
                and manifest["returned_user_artifacts_including_manifest_bytes"]==returned
                and manifest["worker_tree_bytes_including_originals_archive_manifest"]==worker
                and manifest["retained_upper_bytes_including_uploaded_source_and_outer_reserves"]==retained_bound):
            break
        manifest["own_bytes"]=len(raw)
        manifest["returned_user_artifacts_including_manifest_bytes"]=returned
        manifest["worker_tree_bytes_including_originals_archive_manifest"]=worker
        manifest["retained_upper_bytes_including_uploaded_source_and_outer_reserves"]=retained_bound
    else:
        raise ValueError("bounded manifest byte-count fixed point")
    if len(raw)>MAX_MANIFEST or returned>MAX_DELIVERY or retained_bound>MAX_RETAINED:
        raise ValueError("inclusive 8MiB retained capacity")
    target=folder/"delivery_manifest.json"
    with target.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    actual_worker=sum(path.stat().st_size for path in work.rglob("*") if path.is_file())
    if actual_worker!=worker or len(list(folder.iterdir()))!=2:
        raise ValueError("complete worker and artifact directory readback")
    actual_returned=sum(row["bytes"] for row in direct)+sum(
        path.stat().st_size for path in folder.iterdir())
    if actual_returned!=returned:
        raise ValueError("returned direct-original plus archive capacity readback")
    return manifest,pin(target)
