"""Two fixed inventories, then six independent exact lib-test processes."""
from pathlib import Path
from hashlib import sha256
import os
import re
import stat
import time
import byte_inputs as bio
from byte_inputs import require, check_time
import worker_checks as checks
import native35_tests as original

SHORT_TMP = Path("/home/qian-qi/.cache/n35c6-282018167c22-v3")
RUN_ROOT = Path("/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1")
SOCKET_KEY = "aaghu64s7r56mdd2v36p3hkrmcm"
TMP_STATE = {"path": str(SHORT_TMP), "created": False, "identity": None, "observations": [],
             "mkdir_attempts": 0, "lstat_calls": 0, "scandir_calls": 0,
             "directory_open_attempts": 0, "fsync_returns": 0, "close_returns": 0}


def _identity(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid]


def _directory():
    TMP_STATE["lstat_calls"] += 2
    st, parent = SHORT_TMP.lstat(), RUN_ROOT.lstat()
    require(SHORT_TMP.resolve(strict=True) == SHORT_TMP and
            RUN_ROOT.resolve(strict=True) == RUN_ROOT and stat.S_ISDIR(st.st_mode) and
            stat.S_IMODE(st.st_mode) == 0o700 and st.st_uid == os.getuid() == os.geteuid() == 1000 and
            st.st_gid == os.getegid() and st.st_dev == parent.st_dev,
            "short_tmp_owned_0700_canonical_same_counted_filesystem")
    return st


def _sync(path):
    TMP_STATE["directory_open_attempts"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    primary = None
    try:
        os.fsync(fd)
        TMP_STATE["fsync_returns"] += 1
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
            TMP_STATE["close_returns"] += 1
        except BaseException as exc:
            bio.CLEANUP.append({"type": type(exc).__name__, "message": str(exc)})
            if primary is None:
                raise


def observe_tmp(label, deadline):
    check_time(deadline)
    require(TMP_STATE["created"] is True and len(TMP_STATE["observations"]) < 20,
            "bounded_owned_tmp_observations")
    row = {"label": label, "complete": False, "remaining_entries": [], "first_error": None}
    TMP_STATE["observations"].append(row)
    try:
        before = _directory()
        require(_identity(before) == TMP_STATE["identity"], "same_owned_short_tmp_identity")
        row["metadata_before"] = list(bio.stamp(before))
        TMP_STATE["scandir_calls"] += 1
        scan, primary = os.scandir(SHORT_TMP), None
        try:
            for entry in scan:
                check_time(deadline)
                require(len(row["remaining_entries"]) < 128, "short_tmp_entry_observation_cap")
                row["remaining_entries"].append(entry.name)
        except BaseException as exc:
            primary = exc
            raise
        finally:
            bio.close_one(scan, primary)
        after = _directory()
        row["metadata_after"] = list(bio.stamp(after))
        require(bio.stamp(before) == bio.stamp(after), "stable_empty_short_tmp_observation")
        require(not row["remaining_entries"], "owned_short_tmp_must_be_empty_between_processes")
        row["complete"] = True
    except BaseException as exc:
        row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    return row


def prepare_tmp(deadline):
    check_time(deadline)
    require(TMP_STATE["mkdir_attempts"] == 0 and SHORT_TMP.parent.resolve(strict=True) == SHORT_TMP.parent,
            "one_short_tmp_create_attempt")
    TMP_STATE["mkdir_attempts"] += 1
    SHORT_TMP.mkdir(mode=0o700)
    TMP_STATE["created"] = True
    TMP_STATE["identity"] = _identity(_directory())
    _sync(SHORT_TMP)
    _sync(SHORT_TMP.parent)
    representative = str(SHORT_TMP) + "/.tmpABC123/agent/fleet/run/" + SOCKET_KEY + ".ctl"
    authority = str(SHORT_TMP) + "/.tmpABC123/cognitive-authority.sock"
    require(len(os.fsencode(representative)) == 101 and len(os.fsencode(authority)) == 78 and
            max(len(os.fsencode(representative)), len(os.fsencode(authority))) < 108,
            "fixed_linux_pathname_socket_byte_bound")
    TMP_STATE["pathname_contract"] = {"temporary_root_bytes": 42, "tempfile_component_bytes": 10,
        "agent_socket_bytes": 101, "authority_socket_bytes": 78, "sun_path_array_bytes": 108,
        "old_root_bytes": 75, "old_agent_socket_lower_bound_excluding_tempfile": 123,
        "old_default_agent_socket_bytes": 134, "old_default_authority_socket_bytes": 111,
        "actual_historical_startup_error_text": None}
    observe_tmp("created_empty", deadline)
    return TMP_STATE


def expected_commands():
    groups = [g for g in original.GROUPS.values() if g["stage"] == "cli6"]
    return [g["id"] + "_list" for g in groups] + [
        g["id"] + "_exact_" + str(i + 1) for g in groups for i in range(g["count"])]


def run(artifacts, tree, target, output, env, deadline, meter):
    state = original.STATE
    groups = [g for g in original.GROUPS.values() if g["stage"] == "cli6"]
    require(state["stage"] is None and len(groups) == 2 and
            all(g["count"] == len(g["names"]) == 3 and not g["skip"] and g["seconds"] == 180
                for g in groups) and set(artifacts) == set(original.PACKAGES) and
            sum(a["pin"]["bytes"] for a in artifacts.values()) <= 1024 ** 3,
            "same_six_cases_and_three_actual_lib_test_artifacts")
    require(env.get("TMPDIR") == str(SHORT_TMP) and
            env.get("HEPTA_COGNITIVE_TEST_CODEX_EXE") == original.CLI["path"],
            "fixed_short_tmp_and_original_cli_environment")
    state.update(stage="cli6", mode="two-inventories-six-independent-exact-processes",
                 expected_commands=expected_commands(), passed_cases=0)
    original_commands, caught, active = len(checks.OBSERVED), None, None
    require(original_commands == 0, "CLI_successor_has_no_Cargo_or_other_Owner_command")
    for group in groups:
        state["groups"][group["id"]] = {"passed": False, "list_status": "not_run",
            "run_status": "not_run", "listed_names": [], "actual_names": [], "passed_names": [],
            "cases": {n: "not_run" for n in group["names"]}, "run_commands": [],
            "group_deadline": None}
    try:
        for package, artifact in artifacts.items():
            state["artifact_before"][package] = original._artifact(
                artifact, package, tree, target, deadline)
        state["CLI_before"] = bio.file_identity(Path(original.CLI["path"]), deadline)
        require(state["CLI_before"] == {k: original.CLI[k] for k in ("bytes", "sha256")},
                "same_actual_cli_complete_bytes")
        for group in groups:
            record, name = state["groups"][group["id"]], group["id"]
            active = {"group": name, "kind": "list", "command": name + "_list", "case": None}
            record["list_status"] = "started"
            argv = [artifacts[group["package"]]["path"], group["prefix"], "--list", "--color", "never"]
            streams, item = checks.command(argv, tree / "codex-rs" / original.PACKAGES[group["package"]],
                env, output / "commands", active["command"], deadline, 10, 1024 ** 2, meter)
            record["list_command"] = item
            text = streams["stdout"].decode("utf-8", "strict")
            listed = re.findall(r"^(\S+): test$", text, flags=re.MULTILINE)
            lines = [line for line in text.splitlines() if line]
            record["listed_names"] = listed
            require(len(listed) == 3 and sorted(listed) == sorted(group["names"]) and
                    lines.count("3 tests, 0 benchmarks") == 1 and len(lines) == 4 and
                    all(line == "3 tests, 0 benchmarks" or line.endswith(": test") for line in lines) and
                    streams["stderr"] == b"", "complete_exact_original_three_name_inventory")
            record["list_status"] = "completed"
        active = None
        for group in groups:
            name, record = group["id"], state["groups"][group["id"]]
            group_deadline = min(deadline, time.monotonic() + group["seconds"])
            record["group_deadline"], record["run_status"] = group_deadline, "started"
            for index, test_name in enumerate(group["names"], 1):
                check_time(group_deadline)
                command = name + "_exact_" + str(index)
                active = {"group": name, "kind": "run", "command": command, "case": test_name}
                observe_tmp(command + "_before", group_deadline)
                record["cases"][test_name] = "unobserved"
                argv = [artifacts[group["package"]]["path"], test_name, "--exact",
                        "--test-threads=1", "--color", "never", "--format", "pretty"]
                streams, item = checks.command(argv,
                    tree / "codex-rs" / original.PACKAGES[group["package"]], env,
                    output / "commands", command, group_deadline, group["seconds"], 1024 ** 2, meter)
                record["run_commands"].append(item)
                one = {"actual_names": [], "passed_names": [], "cases": {test_name: "unobserved"}}
                text = original._observe(streams["stdout"], [test_name], one)
                record["actual_names"].extend(one["actual_names"])
                record["cases"].update(one["cases"])
                record["passed_names"] = [n for n in group["names"] if record["cases"][n] == "passed"]
                state["passed_cases"] = sum(len(g["passed_names"]) for g in state["groups"].values())
                require(one["actual_names"] == [test_name] and one["passed_names"] == [test_name] and
                        len(re.findall(r"^running 1 test$", text, flags=re.MULTILINE)) == 1 and
                        len(re.findall(r"^test result: ok\. 1 passed; 0 failed; 0 ignored; "
                            r"0 measured; [0-9]+ filtered out; finished in [0-9.]+s$",
                            text, flags=re.MULTILINE)) == 1,
                        "one_exact_original_test_really_passed")
                observe_tmp(command + "_after", group_deadline)
                active = None
            record["passed"], record["run_status"] = True, "completed"
        require([c["name"] for c in checks.OBSERVED] == expected_commands() and
                len(checks.OBSERVED) == 8 and all(c["complete"] is True for c in checks.OBSERVED),
                "two_inventory_six_exact_original_Owner_closures")
        state["passed_cases"] = sum(len(g["passed_names"]) for g in state["groups"].values())
        require(state["passed_cases"] == 6, "six_original_CLI_cases_complete")
    except BaseException as exc:
        caught = exc
        state["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        if active is not None:
            record = state["groups"][active["group"]]
            record[active["kind"] + "_status"] = "incomplete"
            if checks.OBSERVED and checks.OBSERVED[-1]["name"] == active["command"]:
                item = checks.OBSERVED[-1]
                record["failed_command"] = item
                if active["kind"] == "run" and item["stdout_pin"] is not None:
                    try:
                        raw = bio.raw_file(output / "commands" / (active["command"] + ".stdout.bin"),
                                           deadline, 1024 ** 2)
                        require({"bytes": len(raw), "sha256": sha256(raw).hexdigest()} ==
                                item["stdout_pin"], "failed_exact_stdout_original_bytes")
                        one = {"actual_names": [], "passed_names": [],
                               "cases": {active["case"]: "unobserved"}}
                        original._observe(raw, [active["case"]], one)
                        if active["case"] not in record["actual_names"]:
                            record["actual_names"].extend(one["actual_names"])
                        record["cases"].update(one["cases"])
                        record["passed_names"] = [n for n in original.GROUPS[active["group"]]["names"]
                                                 if record["cases"][n] == "passed"]
                        state["passed_cases"] = sum(len(g["passed_names"]) for g in state["groups"].values())
                    except BaseException as secondary:
                        record["failed_stdout_observation_error"] = {
                            "type": type(secondary).__name__, "message": str(secondary)}
    finally:
        state["after_errors"] = []
        for package, artifact in artifacts.items():
            try:
                state["artifact_after"][package] = original._artifact(
                    artifact, package, tree, target, deadline)
            except BaseException as exc:
                state["after_errors"].append({"artifact": package, "type": type(exc).__name__,
                                              "message": str(exc)})
        if state["CLI_before"] is not None:
            try:
                state["CLI_after"] = bio.file_identity(Path(original.CLI["path"]), deadline)
                require(state["CLI_after"] == state["CLI_before"], "same_cli_after_stage")
            except BaseException as exc:
                state["after_errors"].append({"artifact": "CLI", "type": type(exc).__name__,
                                              "message": str(exc)})
    if caught is not None:
        raise caught
    require(not state["after_errors"], "native_stage_final_artifact_identity")
    state["passed"] = True
    return state
