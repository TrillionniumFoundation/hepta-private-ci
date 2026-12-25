#!/usr/bin/env python3
"""Replay the published S32/pure audit from three local archives, stdlib only.

The archives and every extracted file are checked against repository manifests.
Only the independent data audit is executed; frozen model sources are read as
bytes by that audit. An existing output path is never reused or overwritten.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tarfile
import time


BASE = Path(__file__).resolve().parent
MAX_FILE_BYTES = 4 << 20
MAX_EXPANDED_BYTES = 96 << 20


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def parse(raw):
    def reject_constant(value):
        raise ValueError("non-finite JSON value: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def checked_bytes(path, expected):
    """Check a regular file through one descriptor, including stable identity."""
    require(type(expected["bytes"]) is int and expected["bytes"] >= 0,
            "invalid expected size for " + str(path))
    require(not path.is_symlink(), "symlink input: " + str(path))
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode), "non-regular input: " + str(path))
        require(before.st_size == expected["bytes"], "size mismatch: " + str(path))
        raw = stream.read(expected["bytes"] + 1)
        after = os.fstat(stream.fileno())
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(fields(before) == fields(after), "input changed while reading: " + str(path))
    require(identity(raw) == {k: expected[k] for k in ("bytes", "sha256")},
            "SHA256 mismatch: " + str(path))
    return raw


def safe_name(name):
    require(isinstance(name, str) and name, "empty archive name")
    path = PurePosixPath(name)
    require(path.parts and not path.is_absolute() and str(path) == name
            and all(part not in ("", ".", "..") for part in path.parts)
            and not any(ord(ch) < 32 for ch in name)
            and "\\" not in name and ":" not in name,
            "non-canonical archive name: " + repr(name))
    return path.parts


def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def extract_checked(raw_archive, destination, expected):
    """Extract only the exact allowlisted regular files, with byte checks."""
    require(0 < len(expected) <= 512, "unexpected archive member count")
    total = 0
    for name, record in expected.items():
        safe_name(name)
        require(type(record["bytes"]) is int and 0 <= record["bytes"] <= MAX_FILE_BYTES,
                "unexpected member size: " + name)
        total += record["bytes"]
    require(total <= MAX_EXPANDED_BYTES, "expanded archive budget exceeded")
    seen = set()
    with tarfile.open(fileobj=io.BytesIO(raw_archive), mode="r|gz") as archive:
        for member in archive:
            parts = safe_name(member.name)
            require(member.name not in seen and member.name in expected,
                    "duplicate or unexpected archive member: " + member.name)
            require(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE)
                    and not member.linkname and member.sparse is None,
                    "only plain regular archive files are accepted: " + member.name)
            record = expected[member.name]
            require(member.size == record["bytes"], "archive size mismatch: " + member.name)
            stream = archive.extractfile(member)
            require(stream is not None, "missing archive payload: " + member.name)
            with stream:
                raw = stream.read(record["bytes"] + 1)
            require(identity(raw) == record, "archive payload mismatch: " + member.name)
            write_new(destination.joinpath(*parts), raw)
            seen.add(member.name)
    require(seen == set(expected), "archive is missing declared files")
    return {"files": len(seen), "bytes": total}


def collection_members(raw, run):
    collection = parse(raw)
    included = collection["included_files"]
    excluded = collection["excluded_large_checkpoint_files"]
    originals = collection["all_originals"]
    require(len(included) == len(set(included)) == run["noncheckpoint_files_complete"],
            "noncheckpoint manifest count mismatch")
    require(len(excluded) == len(set(excluded)) == run["checkpoint_files_remote_only"],
            "checkpoint manifest count mismatch")
    require(not set(included) & set(excluded)
            and set(included) | set(excluded) == set(originals), "manifest split mismatch")
    require(len(originals) == run["original_namespace_files"]
            == collection["complete_original_namespace_count"], "full manifest count mismatch")
    require(collection["scientific_job_id"] == run["job_id"]
            and collection["source_commit"] == run["source_commit"], "science identity mismatch")
    require(collection["archive"]["bytes"] == run["archive_bytes"]
            and collection["archive"]["sha256"] == run["archive_sha256"], "archive binding mismatch")
    return {name: originals[name] for name in included}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--s32-archive", required=True, type=Path)
    parser.add_argument("--pure-archive", required=True, type=Path)
    parser.add_argument("--targets-archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path,
                        help="New directory; any existing path, including a symlink, is rejected")
    args = parser.parse_args()
    started = time.monotonic()
    output = args.output.absolute()
    require(not os.path.lexists(output), "output already exists: " + str(output))
    index_raw = (BASE / "BUNDLE_INDEX.json").read_bytes()
    index = parse(index_raw)
    # Verify the committed small evidence files before copying any of them.
    bundle_files = {}
    for name, expected in index["files"].items():
        bundle_files[name] = checked_bytes(BASE.joinpath(*safe_name(name)), expected)
    staged = []
    for label, path, subdir in (("persistent_s32", args.s32_archive, ""),
                                ("pure_supervised", args.pure_archive, "pure")):
        run = index["scientific_runs"][label]
        expected = {"bytes": run["archive_bytes"], "sha256": run["archive_sha256"]}
        raw = checked_bytes(path, expected)
        collection = bundle_files[label + "/collection_receipt.json"]
        staged.append((label, subdir, raw, collection, collection_members(collection, run)))
    target_info = index["audit_target_archive"]
    target_archive = checked_bytes(args.targets_archive, target_info)
    target_manifest_raw = (BASE / "AUDIT_TARGETS_MANIFEST.json").read_bytes()
    target_manifest = parse(target_manifest_raw)
    target_text_raw = (BASE / "text_targets.json").read_bytes()
    targets = {"bank_targets/" + name: value
               for name, value in target_manifest["files"].items()}
    require(len(targets) == 40, "expected the fixed 40-file audit target subset")
    targets["AUDIT_TARGETS_MANIFEST.json"] = identity(target_manifest_raw)
    targets["text_targets.json"] = identity(target_text_raw)

    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    output = output.resolve()
    receipt = {"schema": "hepta.ndu.offline-data-replay.v2", "passed": False,
               "model_execution": False, "frozen_source_imports": False,
               "network_access_by_replay": False, "training_or_inference_repeated": False,
               "bundle_index": identity(index_raw), "output": str(output), "archives": {}}
    try:
        for label, subdir, raw, collection, expected in staged:
            root = output / subdir
            unpacked = extract_checked(raw, root / "originals", expected)
            write_new(root / "noncheckpoint_originals.tar.gz", raw)
            write_new(root / "collection_receipt.json", collection)
            execution = bundle_files[label + "/EXECUTION_READBACK.json"]
            name = "S32_READBACK_EVIDENCE.json" if label == "persistent_s32" else "EXECUTION_READBACK.json"
            write_new(root / name, execution)
            receipt["archives"][label] = {"archive": identity(raw), "extracted": unpacked,
                "library_file_id": index["scientific_runs"][label]["library_file_id"]}
        unpacked = extract_checked(target_archive, output, targets)
        write_new(output / "audit_targets.tar.gz", target_archive)
        receipt["archives"]["targets"] = {"archive": identity(target_archive), "extracted": unpacked,
            "library_file_id": target_info["library_file_id"]}
        source = BASE.parent
        audit_script = BASE / "independent_review/audit_s32.py"
        reference_raw = (BASE / "independent_review/AUDIT_REFERENCE.json").read_bytes()
        reference = parse(reference_raw)
        require(reference["schema"] == "hepta.ndu.retained-independent-audit.v1",
                "unsupported retained audit reference")
        checked_bytes(audit_script, reference["script_identity"])
        original_manifest = parse((BASE / "independent_review/ARTIFACT_SHA256.json").read_bytes())
        require(reference["result_identity"] == original_manifest["audit_results.json"]
                and reference["script_identity"] == original_manifest["audit_s32.py"],
                "retained reference differs from original audit identities")
        receipt["retained_audit_reference"] = identity(reference_raw)
        command = [sys.executable, "-I", "-B", str(audit_script),
                   "--recovered", str(output),
                   "--s32-source", str(source / "persistent_s32/task"),
                   "--pure-source", str(source / "pure_supervised_control/task"),
                   "--output", str(output / "review")]
        receipt["audit_command"] = command
        with (output / "audit.stdout").open("xb") as stdout, (output / "audit.stderr").open("xb") as stderr:
            completed = subprocess.run(command, cwd=output, stdout=stdout, stderr=stderr, check=False)
        receipt["audit_exit_code"] = completed.returncode
        require(completed.returncode == 0, "independent audit failed; see audit.stdout and audit.stderr")
        actual_raw = (output / "review/audit_results.json").read_bytes()
        actual = parse(actual_raw)
        receipt["audit_results"] = identity(actual_raw)
        receipt["retained_audit_results"] = reference["result_identity"]
        receipt["audit_byte_identity_matches_retained"] = identity(actual_raw) == reference["result_identity"]
        receipt["checks"] = sum(actual["checks_by_category"].values())
        require(actual["passed"] and actual["failures"] == [], "independent audit found inconsistencies")
        require(receipt["audit_byte_identity_matches_retained"],
                "recalculated audit differs from the retained original byte identity")
        require(receipt["checks"] == reference["checks"], "audit check count changed")
        checked_bytes(output / "review/AUDIT_ZH.md", original_manifest["AUDIT_ZH.md"])
        require((output / "review/ARTIFACT_SHA256.json").read_bytes()
                == (BASE / "independent_review/ARTIFACT_SHA256.json").read_bytes(),
                "recalculated artifact manifest differs from the original")
        receipt["passed"] = True
    except Exception as error:
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        receipt["elapsed_seconds"] = time.monotonic() - started
        write_new(output / "REPLAY_RECEIPT.json",
                  (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode())
    print(json.dumps({"passed": True, "checks": receipt["checks"],
                      "audit_byte_identity_matches_retained": receipt["audit_byte_identity_matches_retained"],
                      "output": str(output), "elapsed_seconds": receipt["elapsed_seconds"]}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError) as error:
        print("replay: " + str(error), file=sys.stderr)
        sys.exit(1)
