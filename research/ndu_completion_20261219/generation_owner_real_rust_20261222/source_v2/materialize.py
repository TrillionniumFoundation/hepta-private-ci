"""Fixed complete codex-rs subtree; authenticated ordinary Git, no checkout or compilation."""
from hashlib import sha1, sha256
from pathlib import Path, PurePosixPath
import json
import os
import re
import shutil
import sys
import time

from byte_inputs import (ROOT, SOURCE, PYTHON, GIT, require, check_time, raw_file,
    write_json, write_new, file_identity, source_identities, tree_identities,
    safe_relative, exact_patch, blob_id, canonical_hash, IO, CLEANUP)
from owned_command import run, owned_bytes
from blob_sink import BlobSink
import prepare_cache
import build_profile

WORK = ROOT / "materialization_v1"
TREE = ROOT / "checkout_v1"


def main(binding, start, freeze_sha, ignored):
    deadline, final_deadline = start + 540, start + 580
    WORK.mkdir(mode=0o700)
    logs, empty, repo = WORK / "commands", WORK / "empty", WORK / "objects.git"
    result = {"schema": "ndu.owner.real-crate-materialization.v1", "passed": False,
              "first_error": None, "source_freeze_sha256": freeze_sha,
              "bootstrap_IO": binding["_bootstrap_IO"],
              "compilers_started": 0, "tests_started": 0, "dependency_downloads": 0}
    admission = {"scope": "received_object_store_before_selected_blob_fetch",
        "passed": False, "attempted": False, "network_bytes_prevented_or_measured": False,
        "fetch_stderr_pin": None, "explicit_ignore_warning": None,
        "inventory_attempted": False, "inventory_pin": None, "inventory_complete": False,
        "records_examined": 0, "objects_checked": 0, "fixed_commit_present": False,
        "object_types": {"commit": 0, "tree": 0, "blob": 0, "tag": 0}}
    result["filter_admission"] = admission
    before = parent = patched = cache = compiler = sink = None
    commands = []
    selection = json.loads(raw_file(SOURCE / "SOURCE_SELECTION.json", deadline))
    commit, url = selection["commit"], selection["repository"]
    env = dict(os.environ)
    forbidden = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                 "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS")
    def git(label, args, network=False, stdin=b"", sink=None, cap=16 * 1024 ** 2, in_repo=False):
        check_time(deadline)
        argv = [str(GIT), "-c", "gc.auto=0", "-c", "maintenance.auto=false",
                "-c", "core.hooksPath=" + str(empty), "-c", "core.fsmonitor=false"]
        if in_repo:
            argv.append("--git-dir=" + str(repo))
        command = run(argv + args, WORK, env, logs, label, deadline, cap, stdin,
                      sink, repo if repo.exists() else None, 1024 ** 3, 8 * 1024 ** 2)
        commands.append({"label": label, "network_permitted": network,
                         "receipt": command["receipt"]})
        return command.get("stdout", b"")
    try:
        require(Path(sys.executable).resolve() == PYTHON, "fixed_preparation_python")
        before = source_identities(binding, deadline)
        require(not any(n in env for n in forbidden) and
                not any(n.startswith("GIT_TRACE") for n in env), "normal_git_environment")
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GIT_NO_LAZY_FETCH"] = "1"
        require(shutil.disk_usage(ROOT).free >= 4 * 1024 ** 3, "materialization_free_bytes")
        require(not os.path.lexists(TREE) and not os.path.lexists(prepare_cache.ASSETS), "create_only_roots")
        logs.mkdir(mode=0o700)
        empty.mkdir(mode=0o700)
        TREE.mkdir(mode=0o700)
        ref = git("normal_remote", ["ls-remote", "--exit-code", url, "HEAD"], network=True, cap=4096)
        require(re.fullmatch(rb"[0-9a-f]{40}\tHEAD\n", ref) is not None, "normal_remote_receipt")
        result["observed_remote_HEAD"] = ref.decode("ascii").split()[0]
        git("init", ["init", "--bare", "--object-format=sha1", "--template=" + str(empty), str(repo)])
        git("fixed_tree_fetch", ["fetch", "--no-tags", "--no-recurse-submodules", "--depth=1",
                                "--filter=blob:none", url, commit], network=True, in_repo=True)
        admission["attempted"] = True
        fetch_receipt = commands[-1]["receipt"]
        fetch_stderr = raw_file(logs / "fixed_tree_fetch.stderr.bin", deadline, 8 * 1024 ** 2)
        admission["fetch_stderr_pin"] = {"bytes": len(fetch_stderr),
            "sha256": sha256(fetch_stderr).hexdigest()}
        require(fetch_receipt["eof"]["stderr"] is True and
                fetch_receipt["observed_bytes"]["stderr"] == len(fetch_stderr) ==
                fetch_receipt["retained_log_bytes"]["stderr"] and
                fetch_receipt["observed_sha256"]["stderr"] ==
                admission["fetch_stderr_pin"]["sha256"], "complete_fetch_stderr_identity")
        admission["explicit_ignore_warning"] = (
            b"filtering not recognized by server, ignoring" in fetch_stderr.lower())
        require(not admission["explicit_ignore_warning"], "server_ignored_blob_filter")
        admission["inventory_attempted"] = True
        inventory = git("received_tree_only_inventory", ["cat-file", "--batch-all-objects",
            "--batch-check=%(objectname) %(objecttype) %(objectsize)"], in_repo=True)
        inventory_receipt = commands[-1]["receipt"]
        admission["inventory_pin"] = {"bytes": len(inventory),
            "sha256": sha256(inventory).hexdigest()}
        require(inventory_receipt["eof"]["stdout"] is True and
                inventory_receipt["observed_bytes"]["stdout"] == len(inventory) ==
                inventory_receipt["retained_log_bytes"]["stdout"] and
                inventory_receipt["observed_sha256"]["stdout"] ==
                admission["inventory_pin"]["sha256"], "complete_received_inventory_identity")
        require(0 < len(inventory) <= 16 * 1024 ** 2 and inventory.endswith(b"\n"),
                "complete_received_inventory_lines")
        previous_oid = b""
        for line in inventory[:-1].split(b"\n"):
            check_time(deadline)
            admission["records_examined"] += 1
            matched = re.fullmatch(rb"([0-9a-f]{40}) (commit|tree|blob|tag) (0|[1-9][0-9]{0,19})", line)
            require(matched is not None, "received_object_record")
            oid, kind, size = matched.groups()
            require(oid > previous_oid, "received_object_unique_hash_order")
            previous_oid = oid
            admission["objects_checked"] += 1
            admission["object_types"][kind.decode("ascii")] += 1
            require(kind in (b"commit", b"tree"), "received_object_outside_blob_none_scope")
            if oid.decode("ascii") == commit:
                require(kind == b"commit", "received_fixed_commit_type")
                admission["fixed_commit_present"] = True
        admission["inventory_complete"] = True
        require(admission["fixed_commit_present"], "received_fixed_commit_present")
        check_time(deadline)
        admission["passed"] = True
        raw_commit = git("fixed_commit", ["cat-file", "commit", commit], in_repo=True, cap=1048576)
        require(sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest() == commit,
                "fixed_commit_bytes")
        listing = git("selected_tree", ["ls-tree", "-r", "-z", "--full-tree", commit, "--"] +
                      selection["selectors"], in_repo=True, cap=4 * 1024 ** 2)
        require(listing.endswith(b"\0"), "complete_selected_tree")
        rows, groups = [], {}
        for entry in listing[:-1].split(b"\0"):
            meta, raw_name = entry.split(b"\t", 1)
            mode, kind, oid = meta.decode("ascii").split(" ")
            name = raw_name.decode("ascii")
            safe_relative(name)
            require(kind == "blob" and mode in ("100644", "100755", "120000") and
                    re.fullmatch("[0-9a-f]{40}", oid), "selected_blob_entry")
            rows.append([name, mode, oid])
            groups.setdefault(oid, []).append({"path": name, "mode": mode})
        rows.sort()
        require(len(rows) == selection["files"] and len({r[0] for r in rows}) == len(rows)
                and canonical_hash(rows) == selection["topology_rows_sha256"], "full_selected_topology")
        names = {r[0] for r in rows}
        require(all(not any(str(p) in names for p in PurePosixPath(n).parents if str(p) != ".")
                    for n in names), "no_path_prefix_collision")
        sequence = list(groups)
        require(len(sequence) == selection["unique_blobs"], "unique_source_blob_count")
        batch = ("\n".join(sequence) + "\n").encode()
        # Explicit selected object wants; lazy fetch is disabled. No whole-repo fallback.
        git("selected_blob_fetch", ["fetch", "--no-tags", "--no-recurse-submodules",
            "--no-write-fetch-head", "--stdin", url], network=True, stdin=batch, in_repo=True)
        raw_sizes = git("blob_sizes", ["cat-file", "--batch-check"], stdin=batch, in_repo=True)
        records = raw_sizes.splitlines()
        require(len(records) == len(sequence), "all_selected_blob_sizes")
        sizes = {}
        for oid, line in zip(sequence, records):
            fields = line.decode("ascii").split(" ")
            require(len(fields) == 3 and fields[:2] == [oid, "blob"] and fields[2].isdecimal(),
                    "source_blob_size_record")
            sizes[oid] = int(fields[2])
            require(sizes[oid] <= 2 * 1024 ** 2, "source_blob_cap")
        sized = [r + [sizes[r[2]]] for r in rows]
        require(canonical_hash(sized) == selection["sized_rows_sha256"] and
                sum(r[3] for r in sized) == selection["bytes"], "complete_source_byte_inventory")
        sink = BlobSink(sequence, groups, sizes, deadline)
        git("materialize_blobs", ["cat-file", "--batch"], stdin=batch, sink=sink,
            cap=sum(sizes.values()) + 100 * len(sequence), in_repo=True)
        parent = sink.rows
        tree_identities(TREE, parent, deadline)
        write_json(WORK / "PARENT_TREE_MANIFEST.json", parent)
        mapping = json.loads(raw_file(Path(binding["candidate_root"]) / "PATCH_MAP.json", deadline))
        require(mapping["parent_commit"] == commit, "candidate_parent")
        all_patch = raw_file(mapping["patch"]["path"], deadline)
        parts = all_patch.decode("utf-8").split("--- a/")[1:]
        require(len(parts) == 3, "exact_three_patch_targets")
        patches = {}
        for part in parts:
            target = part.splitlines()[0]
            require(target not in patches, "unique_patch_target")
            patches[target] = ("--- a/" + part).encode()
        patched = dict(parent)
        for row in mapping["changed_files"]:
            target = row["target"]
            original = raw_file(TREE / target, deadline)
            require(parent[target]["git_blob"] == row["parent"]["git_blob"] and
                    {"bytes": len(original), "sha256": sha256(original).hexdigest()} ==
                    {k: row["parent"][k] for k in ("bytes", "sha256")}, "exact_parent_patch_bytes")
            data = exact_patch(original, patches[target], target)
            require({"bytes": len(data), "sha256": sha256(data).hexdigest()} ==
                    {k: row["candidate"][k] for k in ("bytes", "sha256")}, "whole_candidate_patch_bytes")
            require(data == raw_file(row["candidate"]["materialized_path"], deadline), "reviewed_materialized_bytes")
            (TREE / target).unlink()
            write_new(TREE / target, data)
            patched[target] = {"mode": "100644", "bytes": len(data), "sha256": sha256(data).hexdigest(),
                               "git_blob": blob_id(data)}
        for row in mapping["new_files"]:
            target = row["target"]
            require(target not in parent and not os.path.lexists(TREE / target), "new_module_absent")
            data = raw_file(row["source"]["path"], deadline)
            require({"bytes": len(data), "sha256": sha256(data).hexdigest()} ==
                    {k: row["source"][k] for k in ("bytes", "sha256")}, "fixed_new_module")
            write_new(TREE / target, data)
            patched[target] = {"mode": "100644", "bytes": len(data), "sha256": sha256(data).hexdigest(),
                               "git_blob": blob_id(data)}
        require(len(patched) == selection["files"] + 2, "whole_candidate_file_count")
        tree_identities(TREE, patched, deadline)
        write_json(WORK / "PATCHED_TREE_MANIFEST.json", patched)
        cache = prepare_cache.prepare(deadline, git)
        write_json(WORK / "CACHE_MANIFEST.json", cache)
        compiler = build_profile.snapshot(deadline)
        write_json(WORK / "COMPILER_PROFILE.json", compiler)
        write_new(ROOT / "empty_git_config", b"")
        from build import no_ancestor_config
        result["external_ancestor_configs_absent"] = no_ancestor_config()
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    try:
        result["source_after"] = source_identities(binding, final_deadline)
        require(before is not None and before == result["source_after"], "source_before_after")
        if patched is not None and result["passed"]:
            tree_identities(TREE, patched, final_deadline)
            prepare_cache.check_original_copies(cache, final_deadline)
            require(build_profile.snapshot(final_deadline) == compiler, "compiler_profile_unchanged")
        require(not CLEANUP, "no_python_cleanup_error")
        if repo.exists():
            require(owned_bytes(repo) <= 1024 ** 3, "final_git_object_cap")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
        result["first_error"] = result["first_error"] or error
        result["final_error"] = error
        result["passed"] = False
    result.update({"source_before": before, "commands": commands, "IO": dict(IO),
        "cleanup_errors": list(CLEANUP), "parent_commit": commit, "tree_root": str(TREE),
        "parent_files": None if parent is None else len(parent),
        "patched_files": None if patched is None else len(patched),
        "partial_sink": None if sink is None else {"objects": sink.index, "materialized_bytes": sink.total},
        "cache_partial": prepare_cache.STATE,
        "wall_ns_before_result": int((time.monotonic() - start) * 1000000000)})
    try:
        if result["passed"]:
            result["artifacts"] = {n: file_identity(WORK / n, final_deadline) for n in
                ("PARENT_TREE_MANIFEST.json", "PATCHED_TREE_MANIFEST.json", "CACHE_MANIFEST.json", "COMPILER_PROFILE.json")}
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
        result["first_error"] = result["first_error"] or error
        result["artifact_finalization_error"] = error
        result["passed"] = False
    from build import finish
    return finish(WORK, result, final_deadline)
