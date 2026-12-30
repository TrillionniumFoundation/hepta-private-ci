"""Exact shared-capture output inventory and lossless private byte packaging."""
import hashlib
import json
import os
import time
from pathlib import Path
import zipfile

ARTIFACT_CAP = 4 * 1024 * 1024
TOTAL_ARTIFACT_CAP = 96 * 1024 * 1024
MAX_DELIVERY_FILES = 30
PART_BYTES = 2 * 1024 * 1024
MEMBER_BOUND = 8 * 1024 * 1024
ROOT_PUBLIC = (
    "SOURCE_BEFORE.json", "SOURCE_AFTER.json", "INPUT_BEFORE.json", "INPUT_AFTER.json",
    "ENTRY_RECEIPT.json", "QUALIFICATION.json", "NORMAL_RESULT.json", "RESUME_REQUEST.json",
    "RESULTS.partial.jsonl", "REJECTIONS.partial.jsonl", "CHILD_crash.json", "CHILD_resume.json",
    "crash.stdout.log", "crash.stderr.log", "resume.stdout.log", "resume.stderr.log")
CRASH_PUBLIC = ("SOURCE_BEFORE.json", "INPUT_BEFORE.json", "CRASH_BOUNDARY.json", "CRASH_EXCEPTION_CONTEXT.json")
RESUME_PUBLIC = ("SOURCE_BEFORE.json", "SOURCE_AFTER.json", "INPUT_BEFORE.json",
    "INPUT_AFTER.json", "ENTRY_RECEIPT.json", "RESUME_RESULT.json", "REJECTIONS.partial.jsonl")
PUBLIC_NAMES = ROOT_PUBLIC + tuple("crash/"+x for x in CRASH_PUBLIC) + tuple("resume/"+x for x in RESUME_PUBLIC)
OPTIONAL_PUBLIC_NAMES = ("FAILED.json", "crash/FAILED.json", "resume/FAILED.json",
    "crash/SOURCE_AFTER.json", "crash/INPUT_AFTER.json", "crash/ENTRY_RECEIPT.json")
PRIVATE_TENSORS = ("IMAGE_REFERENCE.pt", "VIDEO_REFERENCE.pt", "NORMAL_STATES.pt", "resume/RESUMED_STATES.pt")
OPTIONAL_TENSORS = ("FAILED_LATEST_STATES.pt", "crash/FAILED_LATEST_STATES.pt", "resume/FAILED_LATEST_STATES.pt")
OWNER_DATABASES = ("normal.sqlite", "crash-resume.sqlite")
OWNER_SIDECARS = tuple(name+suffix for name in OWNER_DATABASES for suffix in ("-wal", "-shm", "-journal"))
RAW_NAMES = ("image.derived.u8", "video.context.u8")
if len(PUBLIC_NAMES) != 27 or len(set(PUBLIC_NAMES)) != 27:
    raise ValueError("fixed shared-capture public inventory")

def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_exact(path, expected, maximum=ARTIFACT_CAP):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != expected["bytes"]:
        raise ValueError("exact regular file required: "+str(path))
    if type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= maximum:
        raise ValueError("bounded exact file required")
    raw = path.read_bytes()
    if identity(raw) != expected:
        raise ValueError("file identity mismatch: "+str(path))
    return raw


def file_identity(path, maximum=MEMBER_BOUND):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("bounded regular artifact required: "+str(path))
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            digest.update(block)
            size += len(block)
    if path.stat().st_size != size:
        raise ValueError("artifact changed while hashing")
    return dict(bytes=size, sha256=digest.hexdigest())


def write(path, raw):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def document(path, value):
    write(path, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode())


def safe_relative(name):
    path = Path(name)
    if not name or path.is_absolute() or ".." in path.parts or str(path) != name:
        raise ValueError("canonical relative path required")
    return path


def collect_results(results, input_names):
    public = {}
    private = {name: {} for name in ("tensors", "owners", "fresh_inputs", "unlisted")}
    errors = []
    if not results.exists():
        return public, private, [dict(path="results", reason="scientific output directory absent")]
    if results.is_symlink() or not results.is_dir():
        raise ValueError("owned result directory required")
    fresh_names = set(input_names) - set(RAW_NAMES)
    if len(fresh_names) != 9:
        raise ValueError("exact nine nonraw fresh-input names")
    count = 0
    for current, folders, names in os.walk(results, followlinks=False):
        directory = Path(current)
        depth = len(directory.relative_to(results).parts)
        for name in list(folders):
            path = directory/name
            if path.is_symlink() or depth >= 4:
                folders.remove(name)
                errors.append(dict(path=path.relative_to(results).as_posix(),
                    reason="symlink or excessive depth retained locally, never followed"))
        for name in sorted(names):
            count += 1
            relative = (directory/name).relative_to(results).as_posix()
            path = directory/name
            if count > 128:
                raise ValueError("bounded shared-capture artifact file count")
            if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
                errors.append(dict(path=relative, reason="nonunique regular file retained locally"))
                continue
            if relative in PUBLIC_NAMES+OPTIONAL_PUBLIC_NAMES:
                public["results/"+relative] = path
            elif relative in PRIVATE_TENSORS+OPTIONAL_TENSORS:
                private["tensors"][relative] = path
            elif relative in OWNER_DATABASES+OWNER_SIDECARS:
                private["owners"][relative] = path
            elif relative.startswith("fresh_inputs/") and relative.removeprefix("fresh_inputs/") in fresh_names:
                private["fresh_inputs"][relative] = path
            else:
                # Unexpected files are private evidence, never guessed to be public.
                private["unlisted"][relative] = path
                errors.append(dict(path=relative, reason="unlisted artifact retained and packaged privately"))
    return public, private, errors


def archive(path, members):
    metadata = {name: file_identity(source) for name,source in sorted(members.items())}
    for name in metadata:
        safe_relative(name)
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as output:
        for name,source in sorted(members.items()):
            output.write(source,name)
    with zipfile.ZipFile(path) as check:
        if check.testzip() is not None or len(check.infolist()) != len(metadata):
            raise ValueError("archive CRC or member count")
        if set(check.namelist()) != set(metadata):
            raise ValueError("archive member whitelist")
        for name,expected in metadata.items():
            if identity(check.read(name)) != expected:
                raise ValueError("archive member bytes changed")
    return dict(file=path.name, **file_identity(path,maximum=256*1024*1024),
        members=metadata, crc_verified=True)


def delivery(path, artifacts):
    source = file_identity(path,maximum=256*1024*1024)
    names, digest, size = [], hashlib.sha256(), 0
    if source["bytes"] <= ARTIFACT_CAP:
        target = artifacts/path.name
        write(target,path.read_bytes())
        row = file_identity(target)
        if row != source:
            raise ValueError("delivery archive copy")
        names.append(dict(file=target.name,**row))
    else:
        with path.open("rb") as stream:
            index = 0
            while True:
                block = stream.read(PART_BYTES)
                if not block:
                    break
                target = artifacts/(path.name+".part%04d"%index)
                write(target,block)
                row = file_identity(target)
                if row != identity(block):
                    raise ValueError("delivery byte part")
                names.append(dict(file=target.name,**row))
                index += 1
    for row in names:
        raw = read_exact(artifacts/row["file"],dict(bytes=row["bytes"],sha256=row["sha256"]))
        digest.update(raw)
        size += len(raw)
    if dict(bytes=size,sha256=digest.hexdigest()) != source:
        raise ValueError("ordered delivery bytes do not reconstruct original ZIP")
    return dict(parts=names, split=len(names)>1,
        all_parts_within_cap=all(row["bytes"]<=ARTIFACT_CAP for row in names),
        reassembled_identity=source, reassembly_verified=True)


def make_archives(work, public, private, inputs, scientific_passed, transport_passed, host_phases, transport_started):
    archive_started = time.monotonic()
    originals, artifacts = work/"archive_originals", work/"artifacts"
    originals.mkdir(mode=0o700, exist_ok=False)
    artifacts.mkdir(mode=0o700, exist_ok=False)
    specs = [("public", "shared_capture_public_results.zip", public, False),
        ("tensors", "shared_capture_private_tensors.zip",
         {"results/"+name: path for name, path in private["tensors"].items()}, True),
        ("owners", "shared_capture_private_owners.zip",
         {"results/"+name: path for name, path in private["owners"].items()}, True),
        ("inputs", "shared_capture_private_inputs.zip",
         {**{"inputs/"+name: path for name, path in inputs.items()},
          **{"results/"+name: path for name, path in private["fresh_inputs"].items()}}, True)]
    if private["unlisted"]:
        specs.append(("unlisted", "shared_capture_private_unlisted.zip",
            {"results/"+name: path for name, path in private["unlisted"].items()}, True))
    records, errors = {}, []
    for group, filename, members, is_private in specs:
        try:
            path = originals/filename
            row = archive(path, members)
            row.update(original_relative_path="archive_originals/"+filename, is_private=is_private,
                       delivery=delivery(path, artifacts))
            records[group] = row
        except BaseException as exc:
            errors.append(dict(group=group, type=type(exc).__name__, message=str(exc)[:1024]))
    successful_parts = {p["file"] for r in records.values() for p in r["delivery"]["parts"]}
    parts = [dict(file=p.name, **file_identity(p)) for p in sorted(artifacts.iterdir())]
    orphan_parts = [dict(row, is_private=True, reassembly_verified=False)
        for row in parts if row["file"] not in successful_parts]
    if orphan_parts:
        errors.append(dict(group="delivery", message="partial unassociated byte parts remain private"))
    originals_index = [dict(file=p.name, **file_identity(p, maximum=256*1024*1024))
        for p in sorted(originals.iterdir())]
    complete = len(records) == len(specs) and not errors
    part_bytes = sum(p["bytes"] for p in parts)
    result = dict(schema="hepta.shared-capture-artifact-manifest.v1", passed=False,
        measured_host_phases=dict(host_phases,
            archive_and_delivery_before_manifest_seconds=time.monotonic()-archive_started),
        driver_seconds_before_final_manifest=time.monotonic()-transport_started,
        timing_excludes_final_manifest_serialization_and_driver_import_thin_entry=True,
        complete_external_job_wall_time_requires_runtime_receipt=True,
        scientific_stage_passed=scientific_passed, transport_invariants_passed=transport_passed,
        archive_collection_complete=complete, delivery_caps_satisfied=False,
        archives=records, archive_errors=errors, expected_archive_groups=len(specs),
        expected_successful_private_tensor_count=4, actual_private_tensor_count=len(private["tensors"]),
        private_tensor_names_present=sorted(private["tensors"]),
        private_owner_names_present=sorted(private["owners"]),
        private_fresh_input_names_present=sorted(private["fresh_inputs"]),
        unlisted_private_names_present=sorted(private["unlisted"]),
        public_contains_tensor_database_raw_or_weight_payload=False,
        original_archive_file_identities=originals_index, partial_delivery_parts=orphan_parts,
        total_original_archive_bytes=sum(r["bytes"] for r in originals_index),
        archive_delivery_bytes=part_bytes, manifest_bytes=0, total_delivery_bytes_including_manifest=0,
        delivery_file_count_including_manifest=len(parts)+1, max_delivery_files=MAX_DELIVERY_FILES,
        single_delivery_cap_bytes=ARTIFACT_CAP, total_delivery_cap_bytes=TOTAL_ARTIFACT_CAP,
        route_contract="bounded same-job delivery; actual cloud capabilities require separate current evidence",
        automatically_reserved_provider_outputs=2, max_total_files_with_reserved=32,
        cloud_requires_declared_regular_files_and_complete_same_job_cap_validation=True,
        no_multiple_jobs_or_profile_limit_bypass=True,
        whole_tree_quiescence_checked_before_collection=True, scientific_retry_performed=False,
        all_original_files_and_ZIPs_retained=True, split_only_reconstructs_identical_bytes=True,
        partial_or_failed_scientific_results_retained=True)
    for unused in range(16):
        raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
        size = len(raw)
        cap = (complete and size <= ARTIFACT_CAP and part_bytes+size <= TOTAL_ARTIFACT_CAP
            and len(parts)+1 <= MAX_DELIVERY_FILES and all(p["bytes"] <= ARTIFACT_CAP for p in parts))
        revised = dict(result, manifest_bytes=size, total_delivery_bytes_including_manifest=part_bytes+size,
            delivery_caps_satisfied=cap, passed=scientific_passed and transport_passed and cap)
        if revised == result:
            break
        result = revised
    else:
        raise ValueError("manifest size accounting did not reach fixed point")
    write(artifacts/"shared_capture_artifact_manifest.json", raw)
    if (artifacts/"shared_capture_artifact_manifest.json").stat().st_size != result["manifest_bytes"]:
        raise ValueError("inclusive manifest byte accounting")
    actual = list(artifacts.iterdir())
    if (len(actual) != result["delivery_file_count_including_manifest"]
            or sum(p.stat().st_size for p in actual) != result["total_delivery_bytes_including_manifest"]):
        raise ValueError("inclusive delivery directory accounting")
    return result
