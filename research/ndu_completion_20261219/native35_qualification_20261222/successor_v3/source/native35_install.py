"""Exact Native35 source overlay after closed old40 evidence; no compiler or new Owner."""
from pathlib import Path
from hashlib import sha256
import json
import os
import stat
import byte_inputs as bio
from byte_inputs import require, check_time

STATE = {"started": False, "before_complete": False, "complete": False,
         "active": None, "source_backups": {}, "artifact_backups": {}, "writes": [],
         "first_error": None}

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

def apply(tree, output, expected, mapping, bundle, artifacts, deadline):
    require(not STATE["started"], "one_native35_overlay_attempt")
    STATE["started"] = True
    try:
        require(len(expected) == 10461 and sum(p["bytes"] for p in expected.values()) == 110392201,
                "exact_old_complete_native_tree")
        require(mapping["schema"] == "hepta.native35.minimum-source-map.v1" and
                bundle["schema"] == "hepta.native35.fixed-source-texts.v1",
                "fixed_native_source_formats")
        rows = mapping["targets"]
        require(len(rows) == 65 and len({r["path"] for r in rows}) == 65 and
                set(bundle["files"]) == {r["path"] for r in rows}, "exact_65_source_members")
        for row in rows:
            relative = Path(row["path"])
            require(not relative.is_absolute() and ".." not in relative.parts and
                    row["path"].startswith("codex-rs/") and (relative.suffix == ".rs" or
                    row["path"] == "codex-rs/hepta-infer-worker-host/BUILD.bazel"),
                    "fixed_Rust_or_exact_Bazel_target")
            raw = bundle["files"][row["path"]].encode("utf-8", "strict")
            require(_pin(raw) == {k: row["candidate"][k] for k in ("bytes", "sha256")} and
                    expected.get(row["path"]) == row["expected_warm_before"],
                    "source_map_complete_parent_and_candidate")
        bio.tree_identities(tree, expected, deadline)
        STATE["before_complete"] = True
        backup, staged = output / "source_backup", output / "source_staged"
        backup.mkdir(mode=0o700)
        staged.mkdir(mode=0o700)
        artdir = output / "old_artifact_backup"
        artdir.mkdir(mode=0o700)
        require(set(artifacts) == {"test", "lib_test", "codex_hepta_infer_worker_host",
                                  "codex_hepta_ndu"}, "old_four_artifacts_preserved")
        for name, row in artifacts.items():
            STATE["active"] = "artifact:" + name
            STATE["artifact_backups"][name] = _copy(Path(row["path"]), row["pin"],
                                                   artdir / name, deadline)
        after = dict(expected)
        for index, row in enumerate(rows):
            check_time(deadline)
            rel, action = row["path"], row["action"]
            path, raw = tree / rel, bundle["files"][rel].encode("utf-8", "strict")
            candidate = _pin(raw)
            if action == "retain_exact":
                require(expected[rel] == {"mode": "100644", **candidate}, "unchanged_native_member")
                continue
            require(action in ("create_new_exact", "replace_expected_exact",
                               "explicit_retained_audio_merge"), "fixed_native_install_action")
            STATE["active"] = rel
            require(path.parent.resolve(strict=True) == path.parent and
                    path.parent.is_relative_to(tree), "existing_canonical_native_parent")
            if action == "create_new_exact":
                require(rel not in expected and not os.path.lexists(path), "new_native_target_absent")
                bio.write_new(path, raw)
                os.chmod(path, 0o644, follow_symlinks=False)
            else:
                old = {k: expected[rel][k] for k in ("bytes", "sha256")}
                saved = _copy(path, old, backup / ("S%02d" % index), deadline)
                STATE["source_backups"][rel] = saved
                temporary = staged / ("S%02d" % index)
                bio.write_new(temporary, raw)
                os.chmod(temporary, 0o644, follow_symlinks=False)
                require(temporary.stat().st_dev == path.parent.stat().st_dev and
                        bio.file_identity(path, deadline) == old,
                        "same_filesystem_and_exact_replacement_parent")
                os.replace(temporary, path)
            _sync_dir(path.parent)
            require(bio.file_identity(path, deadline) == candidate, "installed_native_source_readback")
            after[rel] = {"mode": "100644", **candidate}
            STATE["writes"].append({"path": rel, "pin": candidate, "action": action})
        require(len(STATE["writes"]) == 54 and sum(r["pin"]["bytes"] for r in STATE["writes"]) == 719819 and
                len(after) == 10494 and sum(p["bytes"] for p in after.values()) == 110737394,
                "exact_native_overlay_count_and_bytes")
        bio.tree_identities(tree, after, deadline)
        STATE["active"], STATE["complete"] = None, True
        return after
    except BaseException as exc:
        STATE["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
