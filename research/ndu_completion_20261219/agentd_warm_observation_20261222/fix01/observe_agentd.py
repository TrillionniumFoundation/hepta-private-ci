"""Read-only observation of one ended Agentd build; no compile or cleanup permission."""
from hashlib import sha256
from pathlib import Path
import importlib
import json
import os
import stat
import sys
import time

ENTERED = time.monotonic()
LAST_RESULT = None

ROOT = "/home/qian-qi/.cache/ndu-agentd-warm-observation-282018167c22-v1"
SOURCE, OUTPUT, AUTH = ROOT + "/source_v1", ROOT + "/run_v1", ROOT + "/transport_v1/AUTH.json"
UNIT_INPUT = ROOT + "/transport_v1/UNIT_OBSERVATION.json"
TASK = "/home/qian-qi/.cache/ndu-agentd-neuron-install-qualification-282018167c22-v1"
OLD, OLD_SOURCE, OLD_AUTH = TASK + "/run_v1", TASK + "/source_v1", TASK + "/transport_v1/AUTH.json"
JOB = "1a2b0e9a25c-d253-2cbe5"
UNIT = "hepta-runtime-job-" + JOB + ".service"
COMMIT = "eed3f9e1e63c775135294da4c539c4361befa3c0"
RESULT_PIN = {"bytes": 1301346, "sha256": "fb4e0ee1657fe99d65e4d44c6ad7ad21179c667b3786e67538b8017ca5773962"}
OLD_FREEZE_PIN = {"bytes": 5378, "sha256": "31fc7ee2b5952fd2de72d6ecec189f25d777eceeafb55735629765f49ba1b490"}
SUPPORT = {
    "observe_io.py": {"bytes": 11903, "sha256": "9cd52c543183da1f318a1aa70b124cd444c090af0eba813b230dfab9b98f689d"},
    "observe_process.py": {"bytes": 8028, "sha256": "65c2138c26407b6c414f6aa61ba7b96c1218d06796867a9afb2db458a934566b"},
}
PATHS = {"root": ROOT, "source": SOURCE, "output": OUTPUT, "authority": AUTH,
         "unit_observation": UNIT_INPUT, "old_task": TASK, "old_run": OLD,
         "old_source": OLD_SOURCE, "old_authority": OLD_AUTH,
         "workspace": OLD + "/workspace", "cargo_home": OLD + "/cargo_home",
         "target": OLD + "/target", "tmp": OLD + "/tmp"}
SOURCE_LINK = {"codex-rs/vendor/bubblewrap/LICENSE": "COPYING"}
CACHE_LINK = {"git/checkouts/nucleo-425d994cd74b3654/4253de9/matcher/LICENSE": "../LICENSE"}
CACHE_LICENSE = "git/checkouts/nucleo-425d994cd74b3654/4253de9/LICENSE"
CACHE_LICENSE_PIN = {"bytes": 16725, "sha256": "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5"}
BOOT, BOOT_BYTES, BOOT_CALLS = {}, 0, 0
io = proc = None


def boot(path, expected=None):
    global BOOT_BYTES, BOOT_CALLS
    if Path(path).resolve(strict=True).as_posix() != path:
        raise RuntimeError("canonical_bootstrap_path")
    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > 262144:
        raise RuntimeError("bounded_plain_bootstrap")
    def mark(st):
        return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
                st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    chunks, total = [], 0
    try:
        if mark(os.fstat(fd)) != mark(before):
            raise RuntimeError("bootstrap_open_identity")
        while True:
            if BOOT_CALLS >= 64 or BOOT_BYTES + 262145 > 1048576:
                raise RuntimeError("bootstrap_read_budget")
            BOOT_CALLS += 1
            raw = os.read(fd, 262145)
            BOOT_BYTES += len(raw)
            if not raw:
                break
            chunks.append(raw)
            total += len(raw)
            if total > 262144:
                raise RuntimeError("bootstrap_file_bound")
        if mark(os.fstat(fd)) != mark(before) or mark(os.lstat(path)) != mark(before):
            raise RuntimeError("bootstrap_end_identity")
    finally:
        os.close(fd)
    raw = b"".join(chunks)
    pin = {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
    if expected is not None and pin != expected:
        raise RuntimeError("bootstrap_full_pin:" + path)
    BOOT[path] = {"pin": pin, "metadata": mark(before)}
    return raw


def observed(path, expected, keep=False):
    actual, raw, metadata = io.read(path, expected, keep, max(33554432, expected["bytes"]))
    return raw, {"pin": actual, "metadata": metadata}


def top_snapshot(expected_names):
    state = {"entries": {}}
    with io.directory(OLD) as (fd, initial):
        io.charge("metadata_calls")
        io.charge("opens")  # reserve scandir(fd) directory-handle duplication
        stream = os.scandir(fd)
        try:
            names = []
            for item in stream:
                io.tick()
                names.append(item.name)
                io.need(len(names) <= 69, "bounded_old_run_top")
        finally:
            try:
                stream.close()
            except BaseException as exc:
                io.CLEANUP.append(io.error(exc))
        io.need(set(names) == set(expected_names), "complete_old_run_top_set")
        for name in sorted(names):
            st = io.stated(name, fd)
            if name in ("workspace", "cargo_home", "target", "tmp"):
                io.need(stat.S_ISDIR(st.st_mode), "four_plain_generated_roots")
            else:
                io.need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "ordinary_original_top_evidence")
            state["entries"][name] = {"metadata": io.stamp(st), "blocks": st.st_blocks}
        io.need(io.stamp(io.stated(fd=fd)) == io.stamp(initial), "old_run_top_stable_during_scan")
        state["root_metadata"] = io.stamp(initial)
    return state


def free_sample():
    with io.directory(OLD) as (fd, before):
        io.charge("metadata_calls")
        value = os.fstatvfs(fd)
        io.need(value.f_frsize > 0 and 0 <= value.f_bavail <= value.f_blocks,
                "usable_free_fields")
        return {"at_ns": time.monotonic_ns(), "root_metadata": io.stamp(before),
                "bavail": value.f_bavail, "frsize": value.f_frsize,
                "available_bytes": value.f_bavail * value.f_frsize,
                "reservation": False, "continuous_observation": False}


def source_snapshot(files, state):
    io.inventory(PATHS["workspace"], state, SOURCE_LINK)
    io.need(set(state["files"]) == set(files), "complete_exact_workspace_set")
    state["content_complete"], state["content"] = False, {}
    for name in sorted(files):
        io.tick()
        wanted, row = files[name], state["files"][name]
        if wanted["mode"] == "120000":
            io.need(row["kind"] == "symlink" and name in SOURCE_LINK, "sole_source_license")
            actual = io.pin(row["target"].encode("utf-8"))
            metadata = row["metadata"]
        else:
            io.need(row["kind"] == "regular" and row["metadata"][5] == 1 and
                    stat.S_IMODE(row["metadata"][2]) ==
                    (0o755 if wanted["mode"] == "100755" else 0o644), "source_regular_mode")
            actual, _, metadata = io.read(PATHS["workspace"] + "/" + name,
                                          {k: wanted[k] for k in ("bytes", "sha256")},
                                          limit=2097152)
            io.need(metadata == row["metadata"], "source_inventory_to_full_read_identity")
        io.need(actual == {k: wanted[k] for k in ("bytes", "sha256")}, "source_full_pin")
        state["content"][name] = {"pin": actual, "metadata": metadata}
    io.need(sum(p["pin"]["bytes"] for p in state["content"].values()) == 110705193,
            "source_complete_bytes")
    state["content_complete"] = True


def cache_snapshot(files, pairs, historical, state):
    root = PATHS["cargo_home"]
    io.inventory(root, state, CACHE_LINK)
    for forbidden in ("config", "config.toml", "credentials", "credentials.toml"):
        io.need(forbidden not in state["files"], "no_ambient_private_cache_file")
    state.update(content_complete=False, content={}, pair_aliases={})
    for name in sorted(files):
        io.tick()
        io.need(name in state["files"], "declared_cache_primary_present:" + name)
        row = state["files"][name]
        io.need(row["kind"] == "regular", "declared_cache_regular")
        nlink = row["metadata"][5]
        if name in pairs and nlink == 2:
            alias = pairs[name]
            io.need(alias in state["files"] and
                    state["files"][alias]["metadata"] == row["metadata"],
                    "exact_two_cache_link_names")
            a, _, am = io.read(root + "/" + alias, files[name], single=False, limit=67108864)
            io.need(am == row["metadata"], "cache_alias_read_identity")
            state["pair_aliases"][alias] = {"pin": a, "metadata": am}
        else:
            io.need(nlink == 1, "declared_single_cache_file")
        a, _, metadata = io.read(root + "/" + name, files[name], single=(nlink == 1), limit=67108864)
        io.need(metadata == row["metadata"], "cache_inventory_to_full_read_identity")
        if name not in pairs:
            io.need(metadata == historical["files"][name]["metadata"],
                    "original_nonpair_cache_metadata")
        state["content"][name] = {"pin": a, "metadata": metadata}
    if next(iter(CACHE_LINK)) in state["files"]:
        actual, _, metadata = io.read(root + "/" + CACHE_LICENSE, CACHE_LICENSE_PIN, limit=32768)
        state["contained_license_target"] = {"pin": actual, "metadata": metadata}
    state["unhashed_generated_names"] = sorted(
        set(state["files"]) - set(files) - set(state["pair_aliases"]))
    io.need(len(state["content"]) == 2268 and
            sum(row["pin"]["bytes"] for row in state["content"].values()) == 343508292,
            "complete_fixed_cache_content")
    state["content_complete"] = True


def differences(before, after):
    out = {}
    for category in ("files", "directories"):
        a, b = before[category], after[category]
        out[category] = {"removed": sorted(set(a) - set(b)), "added": sorted(set(b) - set(a)),
                         "changed": [name for name in sorted(set(a) & set(b)) if a[name] != b[name]]}
    out["equal"] = all(not values for row in out.values() for values in row.values())
    return out


def admit_old(authority, result, expected, before, raw):
    def take(path, wanted, keep=False):
        io.need(io.valid_pin(wanted), "complete_input_pin:" + path)
        if path in expected:
            io.need(expected[path] == wanted, "one_pin_per_input")
        expected[path] = wanted
        if path not in before or (keep and path not in raw):
            contents, row = observed(path, wanted, keep)
            if path in before:
                io.need(row == before[path], "repeat_input_identity")
            before[path] = row
            if keep:
                raw[path] = contents
        return raw.get(path)
    old = io.decode(take(OLD + "/RESULT.json", RESULT_PIN, True))
    io.need(old["schema"] == "hepta.agentd-neuron.qualification-result.v1" and
            old["passed"] is False and old["passed_cases"] == 0 and
            old["phases"] == {"admission": "completed", "prepare": "completed", "rust": "incomplete"} and
            old["cleanup_errors"] == [] and old["python_cleanup"] == [] and
            old["inputs_before"] == old["inputs_after"] and len(old["commands"]) == 1,
            "exact_ended_failed_Agentd_result")
    command = old["commands"][0]
    receipt = command["receipt"]
    io.need(command["name"] == "compile_real_agentd_lib" and
            receipt["schema"] == "ndu.owner.cargo-build-command.v3" and
            receipt["returncode"] == -9 and receipt["first_error"] ==
            {"type": "RuntimeError", "message": "absolute_deadline"} and
            receipt["elapsed_ns_before_receipt"] == 1519977242440 and
            all(receipt[k] is True for k in ("started", "wait_returned", "waitpid_ECHILD")) and
            receipt["process_group_absent"] is False and
            receipt["eof"] == {"stdout": True, "stderr": True} and
            receipt["cleanup_error"] is None and
            all(k not in receipt for k in ("pid", "PID", "pgid", "PGID")),
            "original_deadline_failure_without_invented_process_identity")
    io.need(len(old["tests"]["cases"]) == 8 and
            all(row["status"] == "not_run" and row["passed"] is False
                for row in old["tests"]["cases"]), "eight_original_cases_not_run")
    manifest = io.decode(take(OLD + "/OUTPUT_MANIFEST.json", authority["old_manifest_pin"], True))
    io.need(type(manifest["files"]) is dict and 1 <= len(manifest["files"]) <= 64 and
            manifest["files"]["RESULT.json"] == RESULT_PIN and
            sum(row["bytes"] for row in manifest["files"].values()) <= 100663296,
            "complete_old_output_manifest")
    result["old_run_top_before"] = top_snapshot(set(manifest["files"]) |
        {"OUTPUT_MANIFEST.json", "workspace", "cargo_home", "target", "tmp"})
    wanted_keep = {"PREPARATION.json", "SOURCE_TREE.json", "compile_real_agentd_lib.receipt.json"}
    for name, wanted in sorted(manifest["files"].items()):
        io.rel(name)
        io.need("/" not in name, "original_direct_evidence_basename")
        take(OLD + "/" + name, wanted, name in wanted_keep)
    for key, name in (("preparation", "PREPARATION.json"), ("source_tree", "SOURCE_TREE.json")):
        io.need(old[key] == manifest["files"][name], "result_to_full_evidence_pin")
    receipt_name = "compile_real_agentd_lib.receipt.json"
    io.need(command["receipt_pin"] == manifest["files"][receipt_name] and
            io.decode(raw[OLD + "/" + receipt_name]) == receipt, "whole_original_command_receipt")
    for stream in ("stdout", "stderr"):
        wanted = manifest["files"]["compile_real_agentd_lib." + stream + ".bin"]
        io.need(command[stream + "_pin"] == wanted and
                wanted["bytes"] == receipt["observed_bytes"][stream] == receipt["retained_log_bytes"][stream] and
                wanted["sha256"] == receipt["observed_sha256"][stream],
                "full_retained_original_stream")
    for name in ("compile_real_agentd_lib.argv.json", "compile_real_agentd_lib.stdin.bin"):
        io.need(name in manifest["files"], "original_argv_stdin_retained")
    freeze = io.decode(take(OLD_SOURCE + "/SOURCE_FREEZE.json", OLD_FREEZE_PIN, True))
    io.need(freeze["schema"] == "hepta.agentd-neuron.qualification-freeze.v1" and
            freeze["source_commit"] == COMMIT and len(freeze["files"]) == 9 and
            freeze["source_payload_bytes"] == 2663885 and
            old["source_freeze"] == OLD_FREEZE_PIN, "fixed_original_source_freeze")
    for name, wanted in sorted(freeze["files"].items()):
        io.rel(name)
        io.need("/" not in name, "original_source_basename")
        take(OLD_SOURCE + "/" + name, wanted,
             name == "AGENTD_PLAN.json" or name.startswith("SOURCE_MAP_"))
    plan = io.decode(raw[OLD_SOURCE + "/AGENTD_PLAN.json"])
    io.need(plan["external"] == freeze["external_files"] and plan["source_commit"] == COMMIT and
            plan["paths"] == freeze["paths"] and plan["paths"]["output_root"] == OLD and
            plan["paths"]["workspace"] == PATHS["workspace"] and
            plan["paths"]["cargo_home"] == PATHS["cargo_home"] and
            plan["paths"]["target"] == PATHS["target"], "original_plan_fixed_roots")
    for path, wanted in sorted(freeze["external_files"].items()):
        io.absolute(path)
        take(path, wanted, path.endswith("/CACHE_LINK_PAIRS.json") or path.endswith("/CACHE_MANIFEST.json"))
    io.need(io.valid_pin(old["authority"]) and old["authority"]["bytes"] <= 262144,
            "bounded_original_approved_AUTH")
    take(OLD_AUTH, old["authority"])
    original_inputs = {**freeze["external_files"],
        **{OLD_SOURCE + "/" + name: wanted for name, wanted in freeze["files"].items()},
        OLD_SOURCE + "/SOURCE_FREEZE.json": OLD_FREEZE_PIN, OLD_AUTH: old["authority"]}
    io.need(set(old["inputs_before"]) == set(original_inputs), "original_fixed_input_roles")
    for path, wanted in original_inputs.items():
        io.need(before[path] == old["inputs_before"][path] and before[path]["pin"] == wanted,
                "historical_source_input_identity:" + path)
    files = {}
    for index, name in enumerate(sorted(plan["source_maps"]), 1):
        part = io.decode(raw[OLD_SOURCE + "/" + name])
        io.need(part["schema"] == "hepta.agentd-neuron.qualification-source-map-part.v1" and
                part["index"] == index and part["parts"] == 4 and part["source_commit"] == COMMIT and
                len(part["files"]) == 2623 and plan["source_maps"][name] == freeze["files"][name],
                "four_original_full_source_maps")
        for row in part["files"]:
            io.rel(row["path"])
            io.need(row["path"] not in files and row["mode"] in ("100644", "100755", "120000") and
                    set(row) == {"path", "mode", "bytes", "sha256", "blob_sha"},
                    "unique_original_source_map_row")
            files[row["path"]] = {k: row[k] for k in ("mode", "bytes", "sha256")}
    io.need(len(files) == 10492 and sum(row["bytes"] for row in files.values()) == 110705193 and
            files == io.decode(raw[OLD + "/SOURCE_TREE.json"]), "complete_published_to_prepared_tree_join")
    preparation = io.decode(raw[OLD + "/PREPARATION.json"])
    summary = old["preparation_summary"]
    io.need(preparation["prepared"] is True and preparation["workspace_complete"] is True and
            preparation["workspace_after_complete"] is True and
            summary["source_files_copied"] == 10492 and summary["source_bytes_copied"] == 110705193 and
            summary["cache_files_copied"] == 2268 and summary["cache_bytes_copied"] == 343508292 and
            preparation["old_tree_before"] == preparation["old_tree_after"] ==
            {"files": 10494, "sha256": "813136da7bff2972b551606aa060504d086e9c514d9bc9755d80e7ff0cdbf90c"},
            "original_completed_preparation")
    historical = preparation["private_cache_after"]
    cache_inputs = [p for p in freeze["external_files"] if p.endswith("/CACHE_MANIFEST.json")]
    pair_inputs = [p for p in freeze["external_files"] if p.endswith("/CACHE_LINK_PAIRS.json")]
    io.need(len(cache_inputs) == len(pair_inputs) == 1, "one_fixed_cache_and_pair_record")
    cache_record, pair_record = io.decode(raw[cache_inputs[0]]), io.decode(raw[pair_inputs[0]])
    cache_files = cache_record["files"]
    io.need(cache_record["schema"] == "ndu.worker.fixed-cache-files.v1" and
            len(cache_files) == 2268 and sum(p["bytes"] for p in cache_files.values()) == 343508292 and
            historical["complete"] is True and set(historical["files"]) == set(cache_files),
            "complete_2268_original_private_cache")
    pairs = {}
    for row in pair_record["pairs"]:
        io.rel(row["primary"])
        io.rel(row["alias"])
        io.need(row["primary"] not in pairs and row["primary"] in cache_files and
                row["alias"] not in cache_files and cache_files[row["primary"]] == row["pin"],
                "fixed_original_pack_pair")
        pairs[row["primary"]] = row["alias"]
    io.need(len(pairs) == len(set(pairs.values())) == 10 and
            sum(cache_files[name]["bytes"] for name in pairs) == 77310790,
            "ten_distinct_original_cache_pairs_and_alias_bytes")
    for name, wanted in cache_files.items():
        io.rel(name)
        io.need(io.valid_pin(wanted) and wanted["bytes"] <= 67108864 and
                historical["files"][name]["pin"] == wanted, "original_fixed_cache_pin")
    result["historical"] = {"job": JOB, "unit": UNIT, "failed_actual_publication": authority["failed_actual_publication"],
        "RESULT": RESULT_PIN, "manifest": authority["old_manifest_pin"],
        "retained_output_bytes": sum(p["bytes"] for p in manifest["files"].values()) +
                                 authority["old_manifest_pin"]["bytes"],
        "first_error": old["first_error"], "passed_cases": 0, "phases": old["phases"],
        "receipt": {k: receipt[k] for k in ("returncode", "first_error", "elapsed_ns_before_receipt",
             "wait_returned", "waitpid_ECHILD", "process_group_absent", "eof")},
        "PID": None, "PGID": None, "ControlGroup": None, "launcher_pid": None,
        "remote_job_dir": "/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/" + JOB,
        "historical_group_absent_false_preserved": True}
    return files, cache_files, pairs, historical


def main():
    global io, proc, LAST_RESULT
    if not (sys.executable == "/usr/bin/python3.14" and sys.flags.isolated == 1 and
            sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1 and len(sys.argv) == 5 and
            sys.argv[1] == "--source-freeze-sha256" and sys.argv[3] == "--authority-sha256" and
            Path(__file__).resolve().as_posix() == SOURCE + "/observe_agentd.py" and
            all(len(v) == 64 and set(v) <= set("0123456789abcdef") for v in (sys.argv[2], sys.argv[4]))):
        raise RuntimeError("fixed_isolated_observation_entry")
    for name, wanted in SUPPORT.items():
        boot(SOURCE + "/" + name, wanted)
    fr, ar = boot(SOURCE + "/SOURCE_FREEZE.json"), boot(AUTH)
    if sha256(fr).hexdigest() != sys.argv[2] or sha256(ar).hexdigest() != sys.argv[4]:
        raise RuntimeError("Root_fixed_bootstrap_pins")
    sys.path.insert(0, SOURCE)
    io, proc = importlib.import_module("observe_io"), importlib.import_module("observe_process")
    io.need(Path(io.__file__).resolve().as_posix() == SOURCE + "/observe_io.py" and
            Path(proc.__file__).resolve().as_posix() == SOURCE + "/observe_process.py",
            "two_exact_observer_imports")
    io.START = ENTERED
    io.DEADLINE = ENTERED + io.LIMITS["work_seconds"]
    io.COUNTS.update(read_bytes=BOOT_BYTES, read_calls=BOOT_CALLS,
                     metadata_calls=8192, opens=4096)
    freeze, authority = io.decode(fr), io.decode(ar)
    io.need(set(freeze) == {"schema", "paths", "files", "limits"} and
            freeze["schema"] == "hepta.agentd-warm.observation-freeze.v1" and
            freeze["paths"] == PATHS and freeze["limits"] == io.LIMITS and
            set(freeze["files"]) == {"observe_agentd.py", "observe_io.py",
                                    "observe_process.py", "OBSERVATION_PLAN.json"} and
            all(freeze["files"][k] == v for k, v in SUPPORT.items()), "fixed_observer_freeze")
    io.need(set(authority) == {"schema", "approved", "paths", "limits", "source_freeze_sha256",
                              "source_publication", "failed_actual_publication",
                              "old_manifest_pin", "unit_observation_pin", "warm_compile_authorized"} and
            authority["schema"] == "hepta.agentd-warm.observation-authority.v1" and
            authority["approved"] is True and authority["paths"] == PATHS and
            authority["limits"] == io.LIMITS and authority["source_freeze_sha256"] == sys.argv[2] and
            authority["warm_compile_authorized"] is False and
            io.valid_pin(authority["old_manifest_pin"]) and io.valid_pin(authority["unit_observation_pin"]) and
            authority["old_manifest_pin"]["bytes"] <= 131072 and
            authority["unit_observation_pin"]["bytes"] <= 1048576 and
            all(type(authority[k]) is str and len(authority[k]) == 40 and
                set(authority[k]) <= set("0123456789abcdef")
                for k in ("source_publication", "failed_actual_publication")),
            "Root_readonly_authority_complete")
    before, expected, raw = dict(BOOT), {p: row["pin"] for p, row in BOOT.items()}, {}
    for name, wanted in freeze["files"].items():
        io.need(io.valid_pin(wanted), "fixed_new_source_pin")
        path = SOURCE + "/" + name
        contents, row = observed(path, wanted, name == "OBSERVATION_PLAN.json")
        if path in before:
            io.need(row == before[path], "observer_bootstrap_identity")
        before[path], expected[path] = row, wanted
        if name == "OBSERVATION_PLAN.json":
            raw[path] = contents
    plan = io.decode(raw[SOURCE + "/OBSERVATION_PLAN.json"])
    io.need(plan["schema"] == "hepta.agentd-warm.observation-plan.v1" and
            plan["paths"] == PATHS and plan["limits"] == io.LIMITS and
            plan["original_result"] == RESULT_PIN and plan["original_source_freeze"] == OLD_FREEZE_PIN and
            plan["source_commit"] == COMMIT and plan["Cargo_calls"] == plan["signals"] ==
            plan["old_domain_writes"] == 0, "exact_observation_plan")
    # Only the new owned evidence directory is created. No old domain is opened for writing.
    io.mkdir_output(ROOT, "run_v1")
    result = {"schema": "hepta.agentd-warm.readonly-result.v1", "observation_complete": False,
        "first_error": None, "cleanup_errors": [], "warm_permission": False,
        "Cargo_calls": 0, "child_execs": 0, "signals": 0, "old_domain_writes": 0,
        "tests_run": 0, "current_compiler_snapshot_performed": False,
        "process_PID_fields_from_old_receipt": None, "source_freeze": io.pin(fr),
        "authority": io.pin(ar), "phases": {}, "snapshots": {}, "comparisons": {}}
    LAST_RESULT = result
    snapshots, after, unit = {}, {}, None
    def run_phase(name, fn):
        result["phases"][name] = "started"
        try:
            value = fn()
            result["phases"][name] = "complete"
            return value
        except BaseException:
            result["phases"][name] = "incomplete"
            raise
    def one(name, fn):
        state = {}
        snapshots[name] = state
        run_phase(name, lambda: fn(state))
    try:
        contents, row = observed(UNIT_INPUT, authority["unit_observation_pin"], True)
        before[UNIT_INPUT], expected[UNIT_INPUT] = row, authority["unit_observation_pin"]
        unit = io.decode(contents)
        io.need(set(unit) == {"schema", "recorded_at_utc", "host", "job_id", "unit",
                             "projection", "raw_records", "projection_author"} and
                unit["schema"] == "hepta.agentd-warm.unit-observation.v1" and
                unit["host"] == "rog" and unit["job_id"] == JOB and unit["unit"] == UNIT and
                unit["projection_author"] == "Root from complete original tool results" and
                type(unit["recorded_at_utc"]) is str and bool(unit["recorded_at_utc"]) and
                set(unit["raw_records"]) == {"job_status", "system", "user"} and
                all(unit["raw_records"][k] for k in unit["raw_records"]),
                "retained_current_unit_raw_and_Root_projection")
        wanted_unit = {"observation_complete": True, "LoadState": "not-found",
                       "ActiveState": "inactive", "SubState": "dead", "MainPID": 0,
                       "InvocationID": "", "ControlGroup": None,
                       "resolution": "not_found", "resolution_complete": True}
        wanted_status = {"state": "failed", "exit_code": 1, "output_complete": True,
                         "output_durable": True, "output_terminal": True,
                         "cancelled": False, "timed_out": False}
        io.need(unit["projection"] == {"job_status": wanted_status,
                                      "system": wanted_unit, "user": wanted_unit},
                "exact_not_found_observation_without_synthesized_cgroup")
        result["current_unit"] = {"input": authority["unit_observation_pin"],
            "recorded_at_utc": unit["recorded_at_utc"], "projection": unit["projection"],
            "raw_projection_validated_by": "Root approved normalization; runner retains its full bytes",
            "global_writer_absence_implied": False}
        files, cache_files, pairs, historical = run_phase(
            "original_evidence", lambda: admit_old(authority, result, expected, before, raw))
        result["free_before"] = free_sample()
        one("PROCESS_BEFORE", lambda state: proc.sample(TASK, state))
        for suffix in ("BEFORE", "AFTER"):
            one("SOURCE_" + suffix, lambda state: source_snapshot(files, state))
            one("CACHE_" + suffix, lambda state: cache_snapshot(cache_files, pairs, historical, state))
            one("TARGET_" + suffix, lambda state: io.inventory(PATHS["target"], state))
            one("TMP_" + suffix, lambda state: io.inventory(PATHS["tmp"], state))
        one("PROCESS_AFTER", lambda state: proc.sample(TASK, state))
        result["old_run_top_after"] = top_snapshot(result["old_run_top_before"]["entries"])
        result["old_run_top_equal"] = result["old_run_top_before"] == result["old_run_top_after"]
        result["free_after"] = free_sample()
        for kind in ("SOURCE", "CACHE", "TARGET", "TMP"):
            result["comparisons"][kind] = differences(snapshots[kind + "_BEFORE"],
                                                       snapshots[kind + "_AFTER"])
        active = sum(snapshots[k + "_AFTER"]["logical_bytes"] for k in ("SOURCE", "CACHE", "TARGET", "TMP"))
        active += result["historical"]["retained_output_bytes"]
        free = result["free_after"]["available_bytes"]
        result["sequential_headroom_observation"] = {
            "active_logical_bytes": active, "active_limit": 12884901888,
            "remaining_growth_bytes": max(0, 12884901888 - active), "free_bytes": free,
            "reserve_bytes": 2147483648, "atomic_full_root_snapshot": False,
            "condition_observed": active <= 12884901888 and free >= 12884901888 - active + 2147483648,
            "fresh_warm_full_root_scan_still_required": True}
        result["bounded_warm_prerequisites_observed"] = (
            result["old_run_top_equal"] and
            result["sequential_headroom_observation"]["condition_observed"] and
            all(row["equal"] for row in result["comparisons"].values()) and
            all(snapshots[k]["bounded_scope_clear"] for k in ("PROCESS_BEFORE", "PROCESS_AFTER")) and
            bool(snapshots["TARGET_AFTER"]["files"]) and
            result["free_after"]["available_bytes"] >= 2147483648)
        result["observation_complete"] = True
    except BaseException as exc:
        result["first_error"] = io.error(exc)
        result["last_file"] = io.LAST_FILE
    io.DEADLINE = io.START + io.LIMITS["final_seconds"]
    for path, wanted in sorted(expected.items()):
        try:
            _, row = observed(path, wanted)
            after[path] = row
            io.need(row == before[path], "input_full_before_after:" + path)
        except BaseException as exc:
            result["cleanup_errors"].append(io.error(exc))
            result["first_error"] = result["first_error"] or io.error(exc)
            result["observation_complete"] = False
            break
    if io.CLEANUP:
        result["cleanup_errors"].extend(io.CLEANUP)
        result["first_error"] = result["first_error"] or io.CLEANUP[0]
        result["observation_complete"] = False
    result["inputs_complete_before_after"] = len(after) == len(expected) and after == before
    result["observation_complete"] = result["observation_complete"] and result["inputs_complete_before_after"]
    result["bounded_warm_prerequisites_observed"] = (result["observation_complete"] and
        result.get("bounded_warm_prerequisites_observed", False))
    result["scope_limits"] = [
        "Original process_group_absent=false remains unchanged. Current unit not-found is a separate observation.",
        "The old receipt contains no PID/PGID. No guessed PID, start time, cgroup or launcher identity is used.",
        "Only current cwd-derived processes, their current groups and observed descendants are detailed.",
        "Processes with unresolved relevance, access gaps, PID races and events between samples prevent a global writer proof.",
        "Source and declared cache bytes are fully hashed twice; target/generated-cache extras receive metadata only.",
        "Metadata equality does not prove unchanged target contents or absence of open/mapped users.",
        "No compiler is executed or freshly content-profiled. Warm use needs a new immediately checked contract.",
        "Free space is observed twice, not reserved; no per-second or continuous sampling claim is made.",
        "The approved observation never grants compile, deletion, recovery, adoption or automatic retry.",
    ]
    for name, state in snapshots.items():
        result["snapshots"][name] = io.put(OUTPUT, name + ".json", state)
    result["inputs_before"] = io.put(OUTPUT, "INPUTS_BEFORE.json", before)
    result["inputs_after"] = io.put(OUTPUT, "INPUTS_AFTER.json", after)
    result["IO_before_RESULT"] = dict(io.COUNTS)
    result["bootstrap"] = {"actual_read_bytes": BOOT_BYTES, "actual_read_calls": BOOT_CALLS,
                           "metadata_reservation": 8192, "open_reservation": 4096}
    result["wall_ns_before_RESULT"] = int((time.monotonic() - io.START) * 1000000000)
    result_pin = io.put(OUTPUT, "RESULT.json", result)
    manifest = io.put(OUTPUT, "OUTPUT_MANIFEST.json", {"files": dict(io.OUTPUTS),
        "schema": "hepta.agentd-warm.readonly-output-manifest.v1", "warm_permission": False})
    io.need(not io.CLEANUP, "all_output_and_readback_closes_complete")
    print(json.dumps({"observation_complete": result["observation_complete"],
                      "warm_permission": False, "RESULT": result_pin, "manifest": manifest,
                      "first_error": result["first_error"]}, sort_keys=True), flush=True)
    return 0 if result["observation_complete"] else 1


if __name__ == "__main__":
    try:
        status = main()
    except BaseException as exc:
        print(json.dumps({"observation_complete": False, "warm_permission": False,
                          "first_error": (LAST_RESULT or {}).get("first_error") or
                              (io.CLEANUP[0] if io is not None and io.CLEANUP and
                               type(exc) is RuntimeError and str(exc) in
                               ("output_complete_without_new_close_error",
                                "all_output_and_readback_closes_complete") else
                               {"type": type(exc).__name__, "message": str(exc)}),
                          "cleanup_errors": [] if io is None else list(io.CLEANUP),
                          "late_error": {"type": type(exc).__name__, "message": str(exc)},
                          "retained_output_prefix": None if io is None else io.OUTPUTS},
                         sort_keys=True), flush=True)
        status = 1
    raise SystemExit(status)
