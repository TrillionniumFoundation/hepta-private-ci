"""Explicit public/private artifact routing; no Torch imports or tensor decoding."""
import hashlib
import json
import os
from pathlib import Path
import zipfile

ARTIFACT_CAP = 4 * 1024 * 1024
TOTAL_ARTIFACT_CAP = 96 * 1024 * 1024
PUBLIC_NAMES = (
    "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
    "ACTUAL_DEPENDENCIES_BEFORE.json", "ACTUAL_DEPENDENCIES_AFTER.json",
    "ENVIRONMENT.json", "INPUT_BEFORE.json", "INPUT_AFTER.json",
    "FORWARD_METER.json", "IMPLICIT_TRACE.json", "QUALIFICATION.json",
    "ENTRY_RECEIPT.json", "PARTIAL.jsonl", "image.BASE_GRADIENTS.json",
    "image.QUALIFICATION.json", "speech.BASE_GRADIENTS.json", "speech.QUALIFICATION.json")
OPTIONAL_PUBLIC_NAMES = ("FAILURE.json",)
LABELS = ["base"] + ["fd_%d_%d_%s" % (g, h, side)
    for g in range(3) for h in range(2) for side in ("plus", "minus")] + ["restored"]
PRIVATE_GROUPS = {
    "initial": [k + ".INITIAL.pt" for k in ("image", "speech")],
    "directions": [k + ".DIRECTIONS.pt" for k in ("image", "speech")],
    "ad_gradients": [k + ".AD_GRADIENTS.pt" for k in ("image", "speech")],
    "chain_gradients": [k + ".CHAIN_GRADIENTS.pt" for k in ("image", "speech")],
    "restored_state": [k + ".RESTORED_STATE.pt" for k in ("image", "speech")],
    "forward_first7": [k + "." + x + ".pt" for k in ("image", "speech") for x in LABELS[:7]],
    "forward_last7": [k + "." + x + ".pt" for k in ("image", "speech") for x in LABELS[7:]],
}
PRIVATE_NAMES = tuple(name for names in PRIVATE_GROUPS.values() for name in names)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_exact(path, expected, maximum=4*1024*1024):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != expected["bytes"]:
        raise ValueError("exact regular file required: " + str(path))
    if expected["bytes"] > maximum:
        raise ValueError("bounded file required: " + str(path))
    raw = path.read_bytes()
    if identity(raw) != expected:
        raise ValueError("file identity mismatch: " + str(path))
    return raw


def file_identity(path, maximum=ARTIFACT_CAP):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("bounded regular artifact required: " + str(path))
    return identity(path.read_bytes())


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
        raise ValueError("canonical relative packet path required")
    return path


def collect_results(results):
    public, private, errors = {}, {}, []
    if not results.exists():
        return public, private, [dict(path="results", reason="no scientific output directory")]
    if results.is_symlink() or not results.is_dir():
        raise ValueError("owned result directory required")
    for path in sorted(results.iterdir()):
        if path.name == "private" and path.is_dir() and not path.is_symlink():
            for item in sorted(path.iterdir()):
                if item.name not in PRIVATE_NAMES or item.is_symlink() or not item.is_file():
                    errors.append(dict(path="private/"+item.name, reason="unexpected private path"))
                    continue
                if item.stat().st_size > ARTIFACT_CAP:
                    errors.append(dict(path="private/"+item.name, reason="private tensor exceeds single-file cap"))
                    continue
                private[item.name] = item
        elif path.name in PUBLIC_NAMES + OPTIONAL_PUBLIC_NAMES and path.is_file() and not path.is_symlink():
            if path.stat().st_size > ARTIFACT_CAP:
                errors.append(dict(path=path.name, reason="public result exceeds cap"))
            else:
                public["results/"+path.name] = path
        else:
            errors.append(dict(path=path.name, reason="unlisted result path refused"))
    return public, private, errors


def archive(path, members):
    metadata = {name: file_identity(source) for name, source in sorted(members.items())}
    for name in metadata:
        safe_relative(name)
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output:
        for name, source in sorted(members.items()):
            output.write(source, name)
    with zipfile.ZipFile(path) as check:
        if check.testzip() is not None or len(check.infolist()) != len(metadata):
            raise ValueError("archive CRC or member count")
        if set(check.namelist()) != set(metadata):
            raise ValueError("archive exact member set")
        for name, expected in metadata.items():
            if identity(check.read(name)) != expected:
                raise ValueError("archive member changed")
    size = path.stat().st_size
    return dict(file=path.name, bytes=size, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                within_single_artifact_cap=size <= ARTIFACT_CAP,
                members=metadata, crc_verified=True)


def make_archives(work, public, private, inputs, scientific_passed):
    artifacts = work/"artifacts"
    artifacts.mkdir(mode=0o700, exist_ok=False)
    records, error = {}, None
    try:
        records["public"] = archive(artifacts/"content_gradient_public_results.zip", public)
        for group, names in PRIVATE_GROUPS.items():
            members = {"private/"+name: private[name] for name in names if name in private}
            records[group] = archive(artifacts/("content_gradient_private_"+group+".zip"), members)
        records["inputs"] = archive(artifacts/"content_gradient_private_inputs.zip",
            {"inputs/"+name: path for name, path in inputs.items()})
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc)[:1024])
    complete = len(records) == 9
    total = sum(row["bytes"] for row in records.values())
    caps = complete and all(row["within_single_artifact_cap"] for row in records.values())
    result = dict(schema="hepta.content-gradient-artifact-manifest.v1",
        passed=scientific_passed and complete and caps and total <= TOTAL_ARTIFACT_CAP and error is None,
        scientific_stage_passed=scientific_passed, archives=records, archive_error=error,
        private_tensor_names_present=sorted(private),
        private_expected_tensor_count=38, private_actual_tensor_count=len(private),
        public_archive_contains_private_tensor_data=False,
        total_archive_bytes=total, total_artifact_cap_bytes=TOTAL_ARTIFACT_CAP,
        single_artifact_cap_bytes=ARTIFACT_CAP,
        whole_tree_quiescence_checked_before_this_function=True,
        scientific_retry_performed=False, original_files_retained=True,
        empty_private_group_means_no_members_produced_not_fabricated_tensors=True)
    document(artifacts/"content_gradient_artifact_manifest.json", result)
    if (artifacts/"content_gradient_artifact_manifest.json").stat().st_size > ARTIFACT_CAP:
        raise RuntimeError("artifact manifest cap")
    return result
