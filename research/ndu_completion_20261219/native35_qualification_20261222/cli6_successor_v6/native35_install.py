"""One exact fixture repair after the retained Native29 v3 compile failure; no replayed overlay."""
from pathlib import Path
from hashlib import sha256
import json
import os
import stat
import byte_inputs as bio
from byte_inputs import require, check_time

STATE = {"started": False, "before_complete": False, "complete": False,
         "active": None, "source_backups": {}, "artifact_backups": {}, "writes": [],
         "first_error": None, "replacement_attempted": False, "replacement_returned": False}

def _pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

def _sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def _copy(path, expected, destination, deadline):
    require(not os.path.lexists(destination), "new_native_backup_only")
    stream, primary = destination.open("xb"), None
    try:
        pin, _, metadata = bio.read_file(path, deadline, expected["bytes"], dest=stream)
        require(pin == expected, "exact_native_backup_input")
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as exc:
        primary = exc
        raise
    finally:
        bio.close_one(stream, primary)
    _sync_dir(destination.parent)
    require(bio.file_identity(destination, deadline) == expected, "native_backup_readback")
    return {"pin": pin, "source_metadata": metadata, "backup": str(destination)}

FAILED_OUTPUT = Path("/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/unit29_v3")
FIX_PATH = "codex-rs/hepta-infer-worker-host/src/native_generation_continuation_loop_tests.rs"
BEFORE = {"bytes": 13558, "sha256": "3b5950f8ea664dccc86da8953976506447eb67f37b316073697bbc79ded17eb7"}
AFTER = {"bytes": 13597, "sha256": "cdbfe8c5cf4a05eced0775e196148b38969239c20dc6d68df2c138da3a828692"}
TREE_BEFORE = {"files": 10494, "bytes": 110737394}
TREE_AFTER = {"files": 10494, "bytes": 110737433}
REPLACEMENTS = (
    ("assert_eq!(observed.requests().len(), dispatches);",
     "assert_eq!(observed.requests().len(), usize::from(dispatches));", 2),
    ("for step in steps.iter().take(dispatches) {",
     "for step in steps.iter().take(usize::from(dispatches)) {", 1),
)


def bind_backups(failed, artifacts, deadline):
    require(not STATE["artifact_backups"] and set(artifacts) ==
            {"test", "lib_test", "codex_hepta_infer_worker_host", "codex_hepta_ndu"},
            "four_retained_artifacts_not_new_target_files")
    saved = failed["install"]["artifact_backups"]
    require(set(saved) == set(artifacts) and
            sum(r["pin"]["bytes"] for r in artifacts.values()) <= 1024 ** 3 and
            all(0 < r["pin"]["bytes"] <= 512 * 1024 ** 2 for r in artifacts.values()),
            "fixed_four_backup_reservation")
    for name, artifact in artifacts.items():
        check_time(deadline)
        path = FAILED_OUTPUT / "old_artifact_backup" / name
        require(saved[name]["backup"] == str(path) and saved[name]["pin"] == artifact["pin"],
                "original_saved_backup_path_and_pin")
        pin, _, metadata = bio.read_file(path, deadline, artifact["pin"]["bytes"])
        require(pin == artifact["pin"], "retained_old_artifact_backup_complete")
        STATE["artifact_backups"][name] = {
            "backup": str(path), "pin": pin, "before_metadata": metadata,
            "after_metadata": None, "after_complete": False,
        }
    require(len(STATE["artifact_backups"]) == 4, "all_four_backups_before_repair")


def backups_after(deadline):
    for row in STATE["artifact_backups"].values():
        pin, _, metadata = bio.read_file(Path(row["backup"]), deadline, row["pin"]["bytes"])
        row["after_metadata"] = metadata
        require(pin == row["pin"] and metadata == row["before_metadata"],
                "retained_backup_bytes_and_metadata_after")
        row["after_complete"] = True


def apply(tree, output, expected, mapping, bundle, artifacts, deadline):
    require(not STATE["started"], "one_exact_native29_fixture_repair")
    STATE["started"] = True
    try:
        require(len(expected) == TREE_BEFORE["files"] and
                sum(p["bytes"] for p in expected.values()) == TREE_BEFORE["bytes"],
                "actual_native29_v3_installed_tree")
        require(mapping["schema"] == "hepta.native35.resume-one-source-map.v1" and
                mapping["tree_before"] == TREE_BEFORE and mapping["tree_after"] == TREE_AFTER and
                bundle["schema"] == "hepta.native35.resume-one-source-text.v1" and
                set(bundle["files"]) == {FIX_PATH} and len(mapping["targets"]) == 1,
                "only_one_fixed_test_source")
        row = mapping["targets"][0]
        require(row["path"] == FIX_PATH and row["action"] == "replace_expected_exact" and
                row["expected_before"] == {"mode": "100644", **BEFORE} and
                {k: row["candidate"][k] for k in ("bytes", "sha256")} == AFTER and
                expected[FIX_PATH] == row["expected_before"], "fixed_parent_and_repair")
        raw = bundle["files"][FIX_PATH].encode("utf-8", "strict")
        require(_pin(raw) == AFTER and len(STATE["artifact_backups"]) == 4 and
                set(artifacts) == set(STATE["artifact_backups"]),
                "candidate_and_all_old_backups_already_verified")
        bio.tree_identities(tree, expected, deadline)
        STATE["before_complete"] = True
        path = tree / FIX_PATH
        old_pin, old_raw, _ = bio.read_file(path, deadline, BEFORE["bytes"], keep=True)
        require(old_pin == BEFORE, "whole_actual_fixture_parent")
        reconstructed = old_raw.decode("utf-8", "strict")
        for before, after, count in REPLACEMENTS:
            require(reconstructed.count(before) == count, "exact_literal_repair_multiplicity")
            reconstructed = reconstructed.replace(before, after)
        require(reconstructed.encode("utf-8", "strict") == raw, "only_three_lossless_usize_conversions")
        require(path.parent.resolve(strict=True) == path.parent and path.parent.is_relative_to(tree),
                "existing_canonical_fixture_parent")
        backup, staged = output / "source_backup", output / "source_staged"
        backup.mkdir(mode=0o700)
        staged.mkdir(mode=0o700)
        STATE["active"] = FIX_PATH
        STATE["source_backups"][FIX_PATH] = _copy(path, BEFORE, backup / "S00", deadline)
        temporary = staged / "S00"
        bio.write_new(temporary, raw)
        os.chmod(temporary, 0o644, follow_symlinks=False)
        require(temporary.stat().st_dev == path.parent.stat().st_dev and
                bio.file_identity(path, deadline) == BEFORE,
                "same_filesystem_and_exact_replacement_parent")
        STATE["replacement_attempted"] = True
        os.replace(temporary, path)
        STATE["replacement_returned"] = True
        _sync_dir(path.parent)
        require(bio.file_identity(path, deadline) == AFTER, "installed_fixed_fixture_readback")
        STATE["writes"].append({"path": FIX_PATH, "pin": AFTER, "action": "replace_expected_exact"})
        after = dict(expected)
        after[FIX_PATH] = {"mode": "100644", **AFTER}
        require(len(after) == TREE_AFTER["files"] and
                sum(p["bytes"] for p in after.values()) == TREE_AFTER["bytes"] and
                len(STATE["writes"]) == 1, "one_repair_complete_tree_delta")
        bio.tree_identities(tree, after, deadline)
        STATE["active"], STATE["complete"] = None, True
        return after
    except BaseException as exc:
        STATE["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
