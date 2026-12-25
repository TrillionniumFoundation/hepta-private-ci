"""Finite R4 file-gate regression; no Torch, native ABI, wheel or model execution."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback

PLAN = (
    ("official_only", None), ("official_plus_exact_backup", None),
    ("backup_wrong_bytes", "official_backup_exact_entry_bytes"),
    ("backup_truncated", "official_backup_exact_extent"),
    ("backup_symlink", "ordinary_reused_file"),
    ("missing_official", "original_package_has_no_unrecorded_sources"),
    ("other_python_extra", "original_package_has_no_unrecorded_sources"),
    ("other_backup_name", "original_package_has_no_unrecorded_sources"),
    ("backup_and_extra", "original_package_has_no_unrecorded_sources"),
    ("backup_directory", "ordinary_reused_file"),
    ("expired_deadline", "reused_identity_deadline"),
    ("unchanged_backup_recheck", None),
    ("changed_backup_recheck", "provider_file_unchanged"),
    ("backup_in_overlay_namespace", "verified_backups_not_in_overlay_contract"),
)
ENTRY, OTHER, BACKUP = "torch/__init__.py", "torch/version.py", "torch/__init__.py.orig"
PAYLOAD = b"official-entry-fixture\n"
OTHER_PAYLOAD = b"official-version-fixture\n"


def require(ok, code):
    if not ok:
        raise AssertionError(code)


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def load_source(path, expected_sha):
    raw = path.read_bytes()
    require(not path.is_symlink() and ident(raw)["sha256"] == expected_sha, "fixed_source_before_import")
    spec = importlib.util.spec_from_file_location("r4_file_gate_candidate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, ident(raw)


def one_case(module, root, name):
    provider, output = root / "provider", root / "overlay"
    save(provider / ENTRY, PAYLOAD)
    save(provider / OTHER, OTHER_PAYLOAD)
    output.mkdir()
    expected = {ENTRY: ident(PAYLOAD), OTHER: ident(OTHER_PAYLOAD), module.DIST + "/RECORD": None}
    actual = {ENTRY, OTHER}
    if name != "official_only":
        actual.add(BACKUP)
        if name == "backup_symlink":
            (provider / BACKUP).symlink_to(provider / ENTRY)
        elif name == "backup_directory":
            (provider / BACKUP).mkdir()
        else:
            content = PAYLOAD
            if name == "backup_wrong_bytes":
                content = b"X" + PAYLOAD[1:]
            elif name == "backup_truncated":
                content = PAYLOAD[:-1]
            save(provider / BACKUP, content)
    if name == "missing_official":
        actual.remove(OTHER)
    if name in {"other_python_extra", "backup_and_extra"}:
        actual.add("torch/unrecorded.py")
    if name == "other_backup_name":
        actual.remove(BACKUP)
        actual.add(BACKUP + "2")
    deadline = time.monotonic() + 10
    if name == "expired_deadline":
        deadline = time.monotonic() - 1
    backups = module.checked_package_sources(actual, expected, provider, deadline)
    require(set(backups) == (set() if name == "official_only" else {BACKUP}),
            "accepted_backup_key_set")
    if backups:
        require(backups[BACKUP]["identity"] == ident(PAYLOAD), "accepted_backup_official_identity")
        require(Path(backups[BACKUP]["path"]) == provider / BACKUP, "accepted_backup_exact_path")
    if name.endswith("_recheck") or name == "backup_in_overlay_namespace":
        save(output / ENTRY, PAYLOAD)
        original_identity, original_stat = module.identity(provider / ENTRY, deadline)
        manifest = {"overlay": str(output), "ordinary": {ENTRY: ident(PAYLOAD)}, "links": {},
                    "originals": {ENTRY: {"path": str(provider / ENTRY),
                                          "identity": original_identity, "stat": original_stat}},
                    "original_backups": backups}
        if name == "changed_backup_recheck":
            with (provider / BACKUP).open("r+b") as handle:
                handle.write(b"X")
                handle.flush()
                os.fsync(handle.fileno())
        if name == "backup_in_overlay_namespace":
            save(output / BACKUP, PAYLOAD)
            manifest["ordinary"][BACKUP] = ident(PAYLOAD)
        result = module.verify_reuse(manifest, deadline)
        require(result == {"original_files": 1, "verified_nonimported_backups": 1,
                           "overlay_files": 1, "originals_unchanged": True,
                           "all_overlay_members_verified": True}, "unchanged_recheck_complete_result")
        return result
    return {"accepted_backups": len(backups), "overlay_members": list(output.iterdir())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode and
            not sys.flags.optimize, "isolated_stdlib_execution")
    require(sys.pycache_prefix is not None and Path(sys.pycache_prefix).is_dir() and
            not list(Path(sys.pycache_prefix).rglob("*")), "new_empty_pycache")
    require(not args.output.exists() and not args.output.is_symlink(), "create_only_output")
    args.output.mkdir(parents=True)
    started, records, source_before = time.monotonic(), [], None
    passed, error = False, None
    try:
        module, source_before = load_source(args.source, args.source_sha256)
        for name, wanted_error in PLAN:
            root = args.output / "fixtures" / name
            observed, result = None, None
            try:
                result = one_case(module, root, name)
            except ValueError as exc:
                observed = str(exc)
            record = {"case": name, "expected_error": wanted_error, "observed_error": observed,
                      "passed": observed == wanted_error, "result": result}
            records.append(record)
            save(args.output / "records" / (name + ".json"),
                 (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode())
            require(record["passed"], "case_error_matches_plan:" + name)
        require(len(records) == 14 and sum(r["expected_error"] is None for r in records) == 3,
                "fixed_14_cases_3_accept_11_reject")
        require(not any(n == "torch" or n.startswith("torch.") for n in sys.modules), "no_torch_import")
        require(not list(Path(sys.pycache_prefix).rglob("*")), "empty_pycache_after")
        require(ident(args.source.read_bytes()) == source_before, "source_unchanged_after")
        passed = True
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    result = {"schema": "hepta.omni.r4.backup-gate-regression.v1", "passed": passed,
              "source": source_before, "actual_cases": len(records), "planned_cases": 14,
              "actual_accepted": sum(r["passed"] and r["expected_error"] is None for r in records),
              "actual_rejected": sum(r["passed"] and r["expected_error"] is not None for r in records),
              "torch_imported": any(n == "torch" or n.startswith("torch.") for n in sys.modules),
              "wheel_downloads": 0, "native_calls": 0, "model_calls": 0,
              "elapsed_seconds": time.monotonic() - started, "python": sys.version, "error": error}
    save(args.output / "RESULT.json", (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode())
    print(json.dumps(result, sort_keys=True, separators=(",", ":")), flush=True)
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
