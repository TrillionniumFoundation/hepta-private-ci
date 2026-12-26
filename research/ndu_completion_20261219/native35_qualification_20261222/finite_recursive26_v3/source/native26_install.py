"""Exact opt-in26 overlay after actual Native29 and CLI6; original reader/writer, no Owner."""
from pathlib import Path
from hashlib import sha256
import json
import os
import stat
import byte_inputs as bio
from byte_inputs import require, check_time

STATE = {"started": False, "before_complete": False, "complete": False,
         "active": None, "source_backups": {}, "attempted_targets": [], "hook_checks": {}, "writes": [],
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

NEW_NAMES = ("finite_recursive.rs", "finite_recursive_arithmetic.rs",
    "finite_recursive_binding.rs", "finite_recursive_driver.rs", "finite_recursive_control.rs",
    "finite_recursive_test_support.rs", "finite_recursive_oracles.rs", "finite_recursive_tests.rs")
NEW_PATHS = tuple("codex-rs/hepta-ndu/src/" + n for n in NEW_NAMES)
HOOK_PATHS = ("codex-rs/hepta-ndu/Cargo.toml", "codex-rs/hepta-ndu/src/lib.rs")


def _hooks(raw, hunks, path):
    expected = (1, 4) if path == HOOK_PATHS[0] else (2, 35)
    require(len(hunks) == expected[0] and
            sum(h["inserted_lines"] for h in hunks) == expected[1], "three_fixed_insertion_hunks")
    lines = raw.decode("utf-8", "strict").splitlines(keepends=True)
    output, cursor, added = [], 0, 0
    for h in hunks:
        before, after = h["before"].splitlines(keepends=True), h["after"].splitlines(keepends=True)
        start = h["old_start"] - 1
        require(type(start) is int and cursor <= start <= len(lines) and
                len(before) == h["old_count"] and len(after) == h["new_count"] and
                len(after) - len(before) == h["inserted_lines"] and
                lines[start:start + len(before)] == before and
                h["new_start"] == h["old_start"] + added, "exact_hook_coordinates_and_context")
        position = 0
        for line in after:
            if position < len(before) and before[position] == line:
                position += 1
        require(position == len(before), "insertion_only_no_removed_context")
        output.extend(lines[cursor:start])
        output.extend(after)
        cursor, added = start + len(before), added + h["inserted_lines"]
    output.extend(lines[cursor:])
    return "".join(output).encode("utf-8", "strict")


def apply(tree, output, expected, mapping, bundle, deadline):
    require(not STATE["started"], "one_native26_overlay_attempt")
    STATE["started"] = True
    try:
        require(len(expected) == 10494 and sum(p["bytes"] for p in expected.values()) == 110737433,
                "accepted_complete_Native35_parent_tree")
        require(mapping["schema"] == "hepta.native26.exact-source-overlay.v1" and
                bundle["schema"] == "hepta.native26.fixed-source-texts.v1",
                "fixed_native26_source_formats")
        rows = mapping["targets"]
        require([r["path"] for r in rows] == list(NEW_PATHS + HOOK_PATHS) and
                set(bundle["files"]) == set(NEW_PATHS + HOOK_PATHS), "exact_ten_opt_in_targets")
        candidates = {}
        for row in rows:
            rel, path = row["path"], tree / row["path"]
            raw = bundle["files"][rel].encode("utf-8", "strict")
            require(_pin(raw) == {k: row["candidate"][k] for k in ("bytes", "sha256")} and
                    expected.get(rel) == row["expected_before"], "fixed_parent_and_candidate_pin")
            require(path.parent.resolve(strict=True) == path.parent and path.parent.is_relative_to(tree),
                    "existing_canonical_opt_in_parent")
            require(row["action"] == ("create_new_exact" if rel in NEW_PATHS else
                                     "apply_exact_insertions"), "fixed_target_operation")
            candidates[rel] = raw
        require(sum(len(raw) for raw in candidates.values()) == 86117, "fixed_target_payload_bytes")
        bio.tree_identities(tree, expected, deadline)
        STATE["before_complete"] = True
        for row in rows[8:]:
            rel = row["path"]
            raw = bio.raw_file(tree / rel, deadline, row["expected_before"]["bytes"])
            require(_pin(raw) == {k: row["expected_before"][k] for k in ("bytes", "sha256")},
                    "actual_hook_parent_bytes")
            derived = _hooks(raw, row["hunks"], rel)
            require(derived == candidates[rel], "actual_three_hooks_reproduce_frozen_candidate")
            STATE["hook_checks"][rel] = {"parent": _pin(raw), "derived": _pin(derived),
                                        "hunks": len(row["hunks"]), "deleted_lines": 0}
            candidates[rel] = derived
        backup, staged = output / "source_backup", output / "source_staged"
        backup.mkdir(mode=0o700)
        staged.mkdir(mode=0o700)
        for index, row in enumerate(rows[8:]):
            rel = row["path"]
            STATE["active"] = "backup:" + rel
            old_pin = {k: row["expected_before"][k] for k in ("bytes", "sha256")}
            STATE["source_backups"][rel] = _copy(tree / rel, old_pin, backup / ("H%02d" % index), deadline)
        after = dict(expected)
        for index, row in enumerate(rows):
            check_time(deadline)
            rel, action = row["path"], row["action"]
            path, raw = tree / rel, candidates[rel]
            candidate = _pin(raw)
            STATE["active"] = rel
            attempt = {"path": rel, "action": action, "expected_candidate": candidate, "verified": False}
            STATE["attempted_targets"].append(attempt)
            if action == "create_new_exact":
                require(rel not in expected and not os.path.lexists(path), "opt_in_new_path_absent")
                bio.write_new(path, raw)
                os.chmod(path, 0o644, follow_symlinks=False)
            else:
                old_pin = {k: expected[rel][k] for k in ("bytes", "sha256")}
                temporary = staged / ("H%02d" % (index - 8))
                bio.write_new(temporary, raw)
                os.chmod(temporary, 0o644, follow_symlinks=False)
                require(temporary.stat().st_dev == path.parent.stat().st_dev and
                        bio.file_identity(path, deadline) == old_pin,
                        "same_filesystem_and_exact_hook_parent")
                os.replace(temporary, path)
            _sync_dir(path.parent)
            require(bio.file_identity(path, deadline) == candidate, "installed_opt_in_full_readback")
            after[rel] = {"mode": "100644", **candidate}
            attempt["verified"] = True
            STATE["writes"].append({"path": rel, "pin": candidate, "action": action})
        require(len(STATE["writes"]) == 10 and sum(r["pin"]["bytes"] for r in STATE["writes"]) == 86117 and
                len(after) == 10502 and sum(p["bytes"] for p in after.values()) == 110811945,
                "exact_opt_in_after_count_and_bytes")
        bio.tree_identities(tree, after, deadline)
        STATE["active"], STATE["complete"] = None, True
        return after
    except BaseException as exc:
        STATE["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
