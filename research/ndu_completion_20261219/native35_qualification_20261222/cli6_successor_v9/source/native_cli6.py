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

SHORT_TMP = Path("/home/qian-qi/.cache/n35c6-282018167c22-v4")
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
