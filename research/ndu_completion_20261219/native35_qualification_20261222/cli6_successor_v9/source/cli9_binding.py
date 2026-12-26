"""Fixed CLI8 evidence and qualified Linux Owner runtime binding; no process launch."""
from hashlib import sha256
from pathlib import Path
import ctypes
import json
import os
import stat
import sys
import byte_inputs as bio

MAP_CAP = 1024 * 1024
MODULE_PATHS = {
    "ctypes": "/usr/lib/python3.14/ctypes/__init__.py",
    "ctypes._endian": "/usr/lib/python3.14/ctypes/_endian.py",
    "_ctypes": "/usr/lib/python3.14/lib-dynload/_ctypes.cpython-314-x86_64-linux-gnu.so",
}


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def qualification(proof, state, evidence, owner_pin):
    q = proof["qualification"]
    manifest = q["root_collected_manifest"]
    need(manifest["schema"] == "hepta.owner-group.root-collected-manifest.v1" and
         manifest["original_qualifier_manifest"] is False and len(manifest["files"]) == 36,
         "Root_collected_inventory_not_assumed_native_manifest")
    expected_names = {"RESULT.json"} | {
        "commands/" + row["name"] + suffix for row in q["cases"]
        for suffix in (".argv.json", ".stdin.bin", ".stdout.bin", ".stderr.bin", ".receipt.json")}
    pins = {row["name"]: {k: row[k] for k in ("bytes", "sha256")} for row in manifest["files"]}
    need(len(q["cases"]) == 7 and set(pins) == expected_names and
         pins["RESULT.json"] == q["result"], "same_36_qualified_Owner_original_files")
    documents = {}
    for name in sorted(pins):
        documents[name] = evidence(Path(q["output"]) / name, pins[name])
        state["files_read"].append({"relative": name, "pin": pins[name]})
    actual = json.loads(documents["RESULT.json"])
    need(actual["schema"] == "hepta.owner.group-reaping-qualification.v1" and actual["passed"] is True and
         actual["first_error"] is None and actual["cleanup_errors"] == actual["byte_inputs_cleanup_before_result"] == [] and
         actual["source_equal"] is True and actual["source_before"] == actual["source_after"] == q["source_pins"] and
         actual["source_before"][q["source"] + "/owned_command.py"] == owner_pin and
         actual["initial_subreaper_flag"] == actual["final_subreaper_flag"] == 0 and
         [row["name"] for row in actual["cases"]] == [row["name"] for row in q["cases"]],
         "same_actual_seven_qualified_Owner_cases_and_source")
    returns, reaped = 0, 0
    for case, planned in zip(actual["cases"], q["cases"]):
        name, expected = case["name"], planned["expected_owner_pass"]
        prefix = "commands/" + name
        receipt = json.loads(documents[prefix + ".receipt.json"])
        need(case["passed"] is True and case["first_error"] is None and
             case["owner_returned"] is expected and case["expected_owner_pass"] is expected and
             case["expected_first_error"] == planned["expected_first_error"] and
             case["receipt_pin"] == planned["receipt_pin"] == pins[prefix + ".receipt.json"] and
             receipt["passed"] is expected and receipt["cleanup_error"] is None and
             all(receipt[k] is True for k in ("started", "wait_returned", "waitpid_ECHILD", "process_group_absent")) and
             receipt["eof"] == {"stdout": True, "stderr": True} and
             receipt["owner_successor"] == "hepta.native35.linux-subreaper.v1" and
             receipt["first_error"] == (None if expected else
                 {"type": "RuntimeError", "message": planned["expected_first_error"]}),
             "seven_actual_successes_include_three_preserved_Owner_failures")
        sub = receipt["linux_subreaper"]
        need(sub["enabled_before_spawn"] is True and sub["restored"] is True and
             sub["prior_flag"] == sub["restored_flag"] == case["prior_flag"] ==
                 case["restored_flag"] == planned["prior_flag"] and
             sub["waitpid_scope"] == "negative_original_Popen_pid_after_direct_wait" and
             sub["scope_excludes_processes_that_leave_original_process_group"] is True and
             sub["phases"]["cleanup"]["complete"] is True and
             (not expected or sub["phases"]["natural"]["complete"] is True),
             "qualified_owner_scoped_reap_and_prior_flag_restoration")
        argv = json.loads(documents[prefix + ".argv.json"])
        need(argv["argv"] == receipt["argv"] and documents[prefix + ".stdin.bin"] == b"",
             "qualified_original_argv_and_stdin")
        for stream in ("stdout", "stderr"):
            pin = pins[prefix + "." + stream + ".bin"]
            need(receipt["observed_bytes"][stream] == receipt["retained_log_bytes"][stream] == pin["bytes"] and
                 receipt["observed_sha256"][stream] == pin["sha256"], "qualified_complete_streams")
        descendants = [r for phase in sub["phases"].values() for r in phase["reaped"]]
        need(descendants == case["reaped"] and len(descendants) == (0 if name == "direct_success" else 1),
             "same_six_qualified_group_descendants")
        returns += int(expected)
        reaped += len(descendants)
    unrelated = actual["cases"][-1]["unrelated"]
    review = q["root_review"]
    need(returns == 4 and reaped == 6 and unrelated["owner_did_not_reap"] is True and
         unrelated["waitable_status"] == 17 and review["accepted"] is True and
         review["H"] == q["H"]["job_id"] and review["result"] == q["result"] and
         all(row["passed"] is True for row in review["checks"]) and
         review["runtime_after"] == proof["runtime_files"],
         "Root_actual_owner_acceptance_and_unrelated_child_preserved")
    state.update(admitted=True, H=q["H"], publication_commit=q["publication_commit"],
        result=q["result"], original_files=36, qualified_cases=7, Owner_returns=4,
        designated_Owner_failures=3, descendants_reaped=6, unrelated_child_exit=17,
        qualifies_CLI6=False, old_CLI8_failure_reclassified=False)


def retained_cli8(proof, state, evidence, unit, authority, profile, closed_command, short_identity):
    q = proof["retained_cli8"]
    manifest = json.loads(evidence(Path(q["output"]) / "OUTPUT_MANIFEST.json", q["manifest"]))
    need(manifest["files"] == q["files"] and len(q["files"]) == 23,
         "all_twenty_three_original_CLI8_payloads")
    documents = {}
    for name in sorted(q["files"]):
        documents[name] = evidence(Path(q["output"]) / name, q["files"][name])
        state["files_read"].append({"relative": name, "pin": q["files"][name]})
    failed = json.loads(documents["RESULT.json"])
    need(q["files"]["RESULT.json"] == q["result"] and
         failed["schema"] == "hepta.native35.stage.v1" and failed["stage"] == "cli6" and
         failed["passed"] is False and failed["passed_cases"] == 2 and
         failed["first_error"] == {"type": "RuntimeError", "message": "closed_original_owner"} and
         failed["Cargo_calls"] == 0 and failed["actual_owner_attempts"] == failed["actual_started_count"] == 4 and
         failed["phases"] == {"admission": "completed", "install": "not_run",
                             "compile": "not_run", "tests": "incomplete"} and
         failed["source_freeze_sha256"] == q["source_freeze_sha256"] and
         failed["Owner_successor_pin"] == q["old_owner"] and
         failed["source_before"] == failed["source_after"] and failed["inputs_before"] == failed["inputs_after"] and
         failed["tree_after_complete"] is True and failed["cleanup_errors"] == failed["python_cleanup"] == [] and
         failed["unit29_parent"] == authority["unit29"] and failed["artifacts"] == unit["artifacts"] and
         failed["cache_recovery"]["binding"] == authority["cache_recovery"] and
         failed["artifact_recovery"]["binding"] == authority["artifact_recovery"] and
         failed["artifact_recovery"]["admitted"] is True and failed["install"]["writes"] == [] and
         failed["original_overlay_replayed"] is False, "actual_failed_CLI8_scope_and_complete_guards")
    names = ["worker_original_cli3_list", "worker_concrete_cli3_list",
             "worker_original_cli3_exact_1", "worker_original_cli3_exact_2"]
    need([row["name"] for row in failed["commands"]] == names, "original_CLI8_four_attempted_commands")
    for i, command in enumerate(failed["commands"]):
        prefix = "commands/" + command["name"]
        receipt = json.loads(documents[prefix + ".receipt.json"])
        need(receipt == command["receipt"] and
             command["argv"] == receipt["argv"] == json.loads(documents[prefix + ".argv.json"])["argv"] and
             all(command[k + "_pin"] == q["files"][prefix + suffix]
                 for k, suffix in (("receipt", ".receipt.json"), ("stdout", ".stdout.bin"), ("stderr", ".stderr.bin"))),
             "original_CLI8_command_bytes_match_result")
        if i < 3:
            closed_command(command)
        else:
            need(command["complete"] is False and receipt["passed"] is False and receipt["returncode"] == 0 and
                 receipt["wait_returned"] is receipt["waitpid_ECHILD"] is True and
                 receipt["process_group_absent"] is False and receipt["eof"] == {"stdout": True, "stderr": True} and
                 receipt["cleanup_error"] is None and
                 receipt["first_error"] == {"type": "RuntimeError", "message": "child_group_not_empty"},
                 "CLI8_second_assertion_is_not_closed_owner_success")
    seen = failed["tests"]
    need(seen["passed"] is False and seen["passed_cases"] == 2 and
         seen["artifact_before"] == seen["artifact_after"] ==
             {name: row["pin"] for name, row in unit["artifacts"].items()} and
         seen["CLI_before"] == seen["CLI_after"] and seen["after_errors"] == [] and
         failed["cache_snapshots"][0] == failed["cache_snapshots"][1] and
         all(json.loads(documents["COMPILER_" + side + ".json"]) == profile for side in ("BEFORE", "AFTER")),
         "retained_CLI8_binary_cache_and_compiler_endpoints")
    short = failed["short_tmp"]
    need(short["created"] is True and short["path"] == q["short_root"] and
         short["identity"] == q["short_identity"] == list(short_identity) and
         short["observations"][-1]["label"] == "final_empty" and
         all(row["complete"] is True and row["remaining_entries"] == [] and row["first_error"] is None
             for row in short["observations"]), "same_retained_CLI8_empty_short_root")
    state.update(admitted=True, H=q["H"], result=q["result"], manifest=q["manifest"],
        assertion_passed_names=sorted(name for group in seen["groups"].values() for name in group["passed_names"]),
        assertion_passed_cases=2, fully_closed_exact_cases=1, fully_closed_commands=3,
        attempted_commands=4, unattempted_exact_cases=4, passed=False,
        second_exact_process_group_absent=False, live_or_zombie_at_old_failure=None,
        historical_failure_changed=False, short_identity=short["identity"])


def runtime_before(proof, state, evidence):
    state.update(before_complete=False, before_files={}, mapping_before=None, mapping_after=None, after_complete=False)
    need(len(proof["runtime_files"]) == 15 and
         len({r["path"] for r in proof["runtime_files"]}) == 15, "fifteen_actual_qualification_runtime_names")
    for row in proof["runtime_files"]:
        path = Path(row["path"])
        raw = evidence(path, {"bytes": row["size"], "sha256": row["sha256"]})
        st = path.lstat()
        version = ":".join(str(x) for x in
            (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns))
        need(stat.S_ISREG(st.st_mode) and path.resolve(strict=True) == path and
             version == row["version"] and stat.S_IMODE(st.st_mode) == row["mode"] and
             st.st_uid == row["metadata"]["uid"] and st.st_gid == row["metadata"]["gid"] and
             st.st_nlink == row["metadata"]["link_count"] == 1 and
             row["metadata"]["xattr_names"] == [] and os.listxattr(path, follow_symlinks=False) == [],
             "same_actual_qualified_runtime_version_metadata")
        state["before_files"][str(path)] = {"bytes": len(raw), "sha256": sha256(raw).hexdigest(),
                                            "metadata": list(bio.stamp(st))}
    state["before_complete"] = True


def runtime_mapping(proof, deadline):
    bio.check_time(deadline)
    origins = {}
    for name, path in MODULE_PATHS.items():
        module = sys.modules.get(name)
        need(module is not None and Path(module.__file__).resolve(strict=True) == Path(path),
             "exact_qualified_ctypes_module_origin")
        origins[name] = path
    need(sys.executable == "/usr/bin/python3.14" and sys.platform == "linux" and
         ctypes.sizeof(ctypes.c_ulong) == ctypes.sizeof(ctypes.c_void_p) == 8,
         "qualified_python_linux_ulong_abi")
    stream, primary, data = None, None, bytearray()
    try:
        stream = os.fdopen(os.open("/proc/self/maps", os.O_RDONLY | os.O_NOFOLLOW), "rb")
        need(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "ordinary_proc_self_maps")
        while True:
            part = bio.read_block(stream, min(65536, MAP_CAP + 1 - len(data)), deadline)
            data.extend(part)
            need(len(data) <= MAP_CAP, "bounded_current_Owner_mapping_bytes")
            if not part:
                break
    except BaseException as exc:
        primary = exc
        raise
    finally:
        if stream is not None:
            bio.close_one(stream, primary)
    text = bytes(data).decode("utf-8", "strict")
    rows = [line.split(None, 5) for line in text.splitlines()]
    need(len(rows) <= 8192 and all(len(row) in (5, 6) for row in rows), "bounded_proc_maps_rows")
    selected = {}
    for path in proof["required_mapped_paths"]:
        observed = [row for row in rows if len(row) == 6 and row[5] == path]
        st = Path(path).lstat()
        need(observed and any("x" in row[1] for row in observed) and
             all(int(row[4]) == st.st_ino and
                 tuple(int(v, 16) for v in row[3].split(":")) == (os.major(st.st_dev), os.minor(st.st_dev))
                 for row in observed), "current_ctypes_libffi_libc_actual_mapped_inodes")
        selected[path] = {"device": st.st_dev, "inode": st.st_ino}
    return {"origins": origins, "required_mapped_identities": selected,
        "all_mappings_attested": False, "maps_pin": {"bytes": len(data), "sha256": sha256(data).hexdigest()},
        "maps_utf8": text}


def runtime_after(proof, state, observed_after, deadline):
    state["mapping_after"] = runtime_mapping(proof, deadline)
    need(state["before_complete"] is True and state["mapping_before"] is not None and
         state["mapping_after"]["origins"] == state["mapping_before"]["origins"] and
         state["mapping_after"]["required_mapped_identities"] ==
             state["mapping_before"]["required_mapped_identities"], "same_Owner_mapping_identities_after")
    for path, before in state["before_files"].items():
        need(path in observed_after and observed_after[path] ==
             {"pin": {k: before[k] for k in ("bytes", "sha256")}, "metadata": before["metadata"]} and
             os.listxattr(path, follow_symlinks=False) == [], "full_qualified_runtime_files_after")
    state["after_complete"] = True
