"""Bounded training evidence inventory and fixed same-job ZIP volumes."""
import hashlib
import json
import os
from pathlib import Path
import time
import zipfile

ARTIFACT_CAP = 4 * 1024 * 1024
TOTAL_CAP = 96 * 1024 * 1024
RESERVED_OUTPUT_COUNT = 2
RESERVED_MAXIMUM_BYTES = RESERVED_OUTPUT_COUNT * ARTIFACT_CAP
USER_TOTAL_CAP = TOTAL_CAP - RESERVED_MAXIMUM_BYTES
MEMBER_CAP = 8 * 1024 * 1024
ARCHIVE_CAP = 128 * 1024 * 1024
FRAGMENT_BYTES = ARTIFACT_CAP - 4096
PUBLIC_VOLUME_COUNT, PRIVATE_VOLUME_COUNT = 4, 24
USER_FILE_COUNT = PUBLIC_VOLUME_COUNT + PRIVATE_VOLUME_COUNT + 1
ARMS = ("context_ndu",)
KINDS, SPLITS = ("image", "speech"), ("validation", "test")
BASE_PUBLIC = ("SOURCE_BEFORE.json", "SOURCE_AFTER.json", "INPUT_BEFORE.json",
    "INPUT_AFTER.json", "NORMALIZED_INPUT_IDENTITIES.json", "ENVIRONMENT.json",
    "BASELINES.json", "IMPLICIT_TRACE.json", "RESULT.json")
ARM_PUBLIC = tuple("ARM."+arm+".json" for arm in ARMS)
EVALUATIONS = tuple("EVALUATION."+arm+"."+phase+"."+split+".json"
    for arm in ARMS for phase in ("initial", "final") for split in SPLITS)
PUBLIC_NAMES = BASE_PUBLIC + ARM_PUBLIC + EVALUATIONS
EVENT_NAMES = tuple("EVENTS.%03d.jsonl" % i for i in range(16))
DYADIC_NAMES = tuple("DYADIC.context_ndu.update.0.trial."+str(j)+".json" for j in range(6))
OPTIONAL_PUBLIC = ("FAILURE.json",) + DYADIC_NAMES
PRIVATE_NAMES = tuple(prefix+"."+arm+".pt"
    for arm in ARMS for prefix in ("CURRENT", "GRADIENT_POINT", "GRADIENT")) + tuple(
    phase+"."+arm+"."+kind+"."+split+".pt" for phase in ("INITIAL", "FINAL")
    for arm in ARMS for kind in KINDS for split in SPLITS) + tuple(
    "HELDOUT_INPUT."+arm+"."+kind+"."+split+".pt"
    for arm in ARMS for kind in KINDS for split in SPLITS)
if len(PUBLIC_NAMES) != 14 or len(PRIVATE_NAMES) != 15 or USER_FILE_COUNT != 29:
    raise ValueError("predeclared exact training inventory")


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def safe_relative(name):
    value = Path(name)
    if not name or value.is_absolute() or ".." in value.parts or str(value) != name:
        raise ValueError("canonical relative artifact name")
    return value


def file_identity(path, maximum=MEMBER_CAP):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("unique regular bounded file: "+str(path))
    before = path.stat()
    if not 0 <= before.st_size <= maximum:
        raise ValueError("file byte cap: "+str(path))
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            digest.update(block)
            size += len(block)
    after = path.stat()
    if size != before.st_size or (after.st_size, after.st_mtime_ns, after.st_ino) != (
            before.st_size, before.st_mtime_ns, before.st_ino):
        raise ValueError("file changed during bounded read")
    return dict(bytes=size, sha256=digest.hexdigest())


def read_exact(path, expected, maximum=ARTIFACT_CAP):
    if (type(expected) is not dict or set(expected) != {"bytes", "sha256"}
            or type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= maximum):
        raise ValueError("exact bounded identity")
    if file_identity(path, maximum) != expected:
        raise ValueError("exact source/input identity: "+str(path))
    raw = Path(path).read_bytes()
    if identity(raw) != expected:
        raise ValueError("identity changed while copying")
    return raw


def write(path, raw):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        os.chmod(path, 0o600)
        if stream.write(raw) != len(raw):
            raise OSError("short artifact write")
        stream.flush()
        os.fsync(stream.fileno())


def document(path, value):
    write(path, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode())


def collect_results(results):
    public, private = {}, dict(tensors={}, pending={}, unlisted={})
    errors = []
    if not results.exists():
        return public, private, [dict(path="results", reason="scientific output absent")]
    if results.is_symlink() or not results.is_dir():
        raise ValueError("owned scientific results directory")
    count = 0
    for current, folders, names in os.walk(results, followlinks=False):
        directory = Path(current)
        depth = len(directory.relative_to(results).parts)
        for name in list(folders):
            path = directory/name
            if path.is_symlink() or depth >= 2:
                folders.remove(name)
                errors.append(dict(path=path.relative_to(results).as_posix(),
                    reason="symlink or excessive depth never followed; original retained"))
        for name in sorted(names):
            count += 1
            if count > 160:
                raise ValueError("bounded scientific file inventory")
            path = directory/name
            relative = path.relative_to(results).as_posix()
            if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
                errors.append(dict(path=relative, reason="nonunique regular original retained"))
                continue
            if relative in PUBLIC_NAMES + EVENT_NAMES + OPTIONAL_PUBLIC:
                public["results/"+relative] = path
            elif relative.startswith("private/") and relative[8:] in PRIVATE_NAMES:
                private["tensors"][relative] = path
            elif relative.startswith("private/") and relative[8:].endswith(".pending") and (
                    relative[8:-8] in PRIVATE_NAMES):
                private["pending"][relative] = path
            else:
                private["unlisted"][relative] = path
                errors.append(dict(path=relative, reason="unlisted original packaged privately"))
    return public, private, errors


def archive(path, members):
    metadata = {}
    for name, source in sorted(members.items()):
        safe_relative(name)
        metadata[name] = file_identity(source)
    if sum(row["bytes"] for row in metadata.values()) > ARCHIVE_CAP:
        raise ValueError("bounded aggregate archive input")
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output:
        for name, source in sorted(members.items()):
            output.write(source, name)
    with zipfile.ZipFile(path) as check:
        if check.testzip() is not None or len(check.infolist()) != len(metadata):
            raise ValueError("archive CRC or member count")
        if set(check.namelist()) != set(metadata):
            raise ValueError("exact archive member inventory")
        for name, expected in metadata.items():
            if identity(check.read(name)) != expected:
                raise ValueError("archive member SHA differs from original")
    return dict(file=path.name, **file_identity(path, ARCHIVE_CAP), members=metadata,
        crc_verified=True, every_member_verified=True)


def volumes(archive_path, artifacts, prefix, count):
    available = archive_path.is_file() and not archive_path.is_symlink()
    original = file_identity(archive_path, ARCHIVE_CAP) if available else None
    fits = available and original["bytes"] <= count * FRAGMENT_BYTES
    records, rebuilt, consumed = [], hashlib.sha256(), 0
    stream = archive_path.open("rb") if fits else None
    try:
        for index in range(count):
            fragment = stream.read(FRAGMENT_BYTES) if stream is not None else b""
            path = artifacts/("%s.volume%02d.zip" % (prefix, index))
            with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_STORED) as target:
                if fragment:
                    member = zipfile.ZipInfo("fragment.bin", date_time=(1980, 1, 1, 0, 0, 0))
                    member.compress_type = zipfile.ZIP_STORED
                    member.external_attr = 0o600 << 16
                    target.writestr(member, fragment)
            with zipfile.ZipFile(path) as actual:
                if actual.testzip() is not None or actual.namelist() != (["fragment.bin"] if fragment else []):
                    raise ValueError("volume CRC/member inventory")
                returned = actual.read("fragment.bin") if fragment else b""
            if returned != fragment:
                raise ValueError("volume changed original byte fragment")
            row = dict(file=path.name, **file_identity(path, ARTIFACT_CAP),
                used=bool(fragment), original_offset=consumed if fragment else None,
                original_fragment=identity(fragment) if fragment else None,
                empty_volume_is_transport_metadata_not_scientific_evidence=not bool(fragment))
            records.append(row)
            rebuilt.update(fragment)
            consumed += len(fragment)
        if stream is not None and stream.read(1):
            raise ValueError("unexpected original archive suffix")
    finally:
        if stream is not None:
            stream.close()
    reassembled = dict(bytes=consumed, sha256=rebuilt.hexdigest()) if fits else None
    exact = fits and reassembled == original
    if fits and not exact:
        raise ValueError("volume reconstruction identity")
    return dict(original=original, original_retained=True, available=available, fits_fixed_volume_count=fits,
        reassembly_verified=exact, reassembled_identity=reassembled, volumes=records,
        errors=[] if exact else ["original archive absent or exceeds fixed same-job volume capacity"])


def make_archives(work, public, private, inputs, scientific_passed, transport_passed,
                  host_phases, transport_started):
    began = time.monotonic()
    originals, artifacts = work/"archive_originals", work/"artifacts"
    originals.mkdir(mode=0o700, exist_ok=False)
    artifacts.mkdir(mode=0o700, exist_ok=False)
    private_members = {"results/"+name: path for values in private.values() for name, path in values.items()}
    private_members.update({"inputs/"+name: path for name, path in inputs.items()})
    specs = (
        ("public", "training_public_results.zip", public, False, PUBLIC_VOLUME_COUNT),
        ("private", "training_private_results.zip", private_members, True, PRIVATE_VOLUME_COUNT))
    records, errors = {}, []
    for group, filename, members, is_private, volume_count in specs:
        path = originals/filename
        row = dict(file=filename, is_private=is_private, archive_complete=False)
        try:
            row.update(archive(path, members), archive_complete=True)
        except BaseException as error:
            errors.append(dict(group=group, scope="archive", type=type(error).__name__,
                               message=str(error)[:1024]))
        try:
            row["delivery"] = volumes(path, artifacts, "training_"+group, volume_count)
            if not row["delivery"]["reassembly_verified"]:
                errors.append(dict(group=group, scope="delivery", message="fixed volume reconstruction unavailable"))
        except BaseException as error:
            errors.append(dict(group=group, scope="delivery", type=type(error).__name__,
                               message=str(error)[:1024]))
        records[group] = row
    delivered = [dict(file=p.name, **file_identity(p, ARTIFACT_CAP)) for p in sorted(artifacts.iterdir())]
    archive_index = [dict(file=p.name, **file_identity(p, ARCHIVE_CAP)) for p in sorted(originals.iterdir())]
    complete = len(delivered) == PUBLIC_VOLUME_COUNT + PRIVATE_VOLUME_COUNT and not errors
    payload_bytes = sum(row["bytes"] for row in delivered)
    manifest = dict(schema="hepta.context-one-update-training-artifact-manifest.v1", passed=False,
        scientific_stage_passed=scientific_passed, transport_invariants_passed=transport_passed,
        archive_collection_complete=complete, archive_errors=errors, archives=records,
        original_archive_identities=archive_index, originals_retained=True,
        private_tensor_names=sorted(private["tensors"]), private_pending_names=sorted(private["pending"]),
        private_unlisted_names=sorted(private["unlisted"]), private_input_names=sorted(inputs),
        expected_normal_private_tensor_files=15, actual_private_tensor_files=len(private["tensors"]),
        public_has_private_tensor_or_raw_payload=False, all_available_failure_files_retained=True,
        fixed_public_volumes=PUBLIC_VOLUME_COUNT, fixed_private_volumes=PRIVATE_VOLUME_COUNT,
        declared_user_regular_files=USER_FILE_COUNT, reserved_provider_outputs=RESERVED_OUTPUT_COUNT,
        fragment_bytes=FRAGMENT_BYTES, single_file_cap_bytes=ARTIFACT_CAP,
        inclusive_total_cap_bytes=TOTAL_CAP, user_total_cap_bytes=USER_TOTAL_CAP,
        reserved_provider_maximum_bytes=RESERVED_MAXIMUM_BYTES,
        reserved_provider_actual_bytes=None, reserved_provider_sizes_are_not_observed_by_this_wrapper=True,
        artifact_files=delivered, artifact_payload_bytes=payload_bytes, manifest_bytes=0,
        actual_user_delivery_bytes=0, total_with_reserved_upper_bound_bytes=RESERVED_MAXIMUM_BYTES,
        delivery_caps_satisfied=False, no_second_job_or_profile_limit_bypass=True,
        whole_scientific_tree_quiescent_before_io=True, scientific_retry_performed=False,
        host_phases=dict(host_phases, archive_before_manifest_seconds=time.monotonic()-began),
        driver_seconds_before_manifest=time.monotonic()-transport_started,
        includes_empty_volume_bytes=True, thin_entry_and_final_manifest_time_require_external_receipt=True)
    for _ in range(16):
        raw = (json.dumps(manifest, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
        size = len(raw)
        cap = (complete and len(delivered)+1 == USER_FILE_COUNT and USER_FILE_COUNT <= 30
            and size <= ARTIFACT_CAP and payload_bytes+size <= USER_TOTAL_CAP
            and payload_bytes+size+RESERVED_MAXIMUM_BYTES <= TOTAL_CAP)
        revised = dict(manifest, manifest_bytes=size, actual_user_delivery_bytes=payload_bytes+size,
            total_with_reserved_upper_bound_bytes=payload_bytes+size+RESERVED_MAXIMUM_BYTES,
            delivery_caps_satisfied=cap, passed=scientific_passed and transport_passed and cap)
        if revised == manifest:
            break
        manifest = revised
    else:
        raise ValueError("inclusive manifest accounting failed to converge")
    write(artifacts/"training_artifact_manifest.json", raw)
    actual = list(artifacts.iterdir())
    if (len(actual) != len(delivered)+1 or sum(p.stat().st_size for p in actual) != manifest["actual_user_delivery_bytes"]
            or (artifacts/"training_artifact_manifest.json").stat().st_size != manifest["manifest_bytes"]):
        raise ValueError("inclusive final directory accounting")
    return manifest
