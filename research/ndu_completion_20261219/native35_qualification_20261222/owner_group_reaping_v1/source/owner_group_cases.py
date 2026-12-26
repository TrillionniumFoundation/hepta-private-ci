"""Fixed seven real-process cases for the existing Owner successor; source-only until Root dispatch."""
from hashlib import sha256
from pathlib import Path
import ctypes
import json
import os
import signal
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1")
SOURCE = ROOT / "owner_group_source_v1"
OUTPUT = ROOT / "owner_group_qualification_v1"
BIO = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
PYTHON = Path("/usr/bin/python3.14")
OWNER_PIN = {"bytes": 18154, "sha256": "e4c1b17976b1079e768fc92ebabad290b52dbdbbeb918ee3e5f345f911ccda16"}
CHILD_PIN = {"bytes": 1832, "sha256": "d29daaf7c73178c06ea5f556208f1b89af6923450734e163ac5484eaf258d344"}
BIO_PIN = {"bytes": 9535, "sha256": "f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757"}
CASES = (
    ("direct_success", "direct", True, None, 0),
    ("adopt_waitable_zombie", "zombie", True, None, 0),
    ("adopt_natural_later_exit", "delayed", True, None, 0),
    ("live_descendant_stays_failure", "live", False, "child_group_not_empty", 0),
    ("nonzero_stays_failure", "nonzero", False, "child_exit_nonzero", 7),
    ("pipe_timeout_stays_failure", "pipe", False, "absolute_deadline", 0),
    ("unrelated_child_and_prior_one", "zombie", True, None, 0),
)


def require(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def _pin_before_import(path, expected):
    require(path.resolve(strict=True) == path, "canonical_qualification_source")
    before = path.lstat()
    require(before.st_nlink == 1 and before.st_size == expected["bytes"] <= 65536 and
            stat.S_ISREG(before.st_mode), "fixed_small_source")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        opened = os.fstat(stream.fileno())
        require((opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino), "opened_source")
        raw = stream.read(expected["bytes"] + 1)
        after = os.fstat(stream.fileno())
    current = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) ==
            (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns, current.st_ctime_ns)
            and {"bytes": len(raw), "sha256": sha256(raw).hexdigest()} == expected,
            "frozen_source_before_import")


class FlagOracle:
    """Independent raw prctl reads; never waits for or signals any child."""
    def __init__(self):
        self.calls = []
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.fn = self.libc.prctl
        self.fn.restype = ctypes.c_int
        self.fn.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4

    def call(self, option, value):
        require(len(self.calls) < 24, "flag_oracle_24_call_cap")
        item = {"option": option, "returned": None, "errno": None}
        self.calls.append(item)
        ctypes.set_errno(0)
        result = self.fn(option, value, 0, 0, 0)
        item["returned"], item["errno"] = result, ctypes.get_errno()
        require(result == 0, "flag_oracle_prctl")
        return item

    def get(self):
        value = ctypes.c_int(-1)
        item = self.call(37, ctypes.addressof(value))
        item["flag"] = value.value
        require(value.value in (0, 1), "flag_oracle_boolean")
        return value.value

    def set(self, value):
        require(value in (0, 1), "flag_oracle_fixed_value")
        self.call(36, value)


def run_cases(owner, bio, deadline, state):
    oracle = FlagOracle()
    state["flag_oracle"] = oracle.calls
    initial = oracle.get()
    state["initial_subreaper_flag"] = initial
    try:
        oracle.set(0)
        require(oracle.get() == 0, "explicit_zero_prior")
        for index, (name, mode, expected_pass, expected_first, expected_rc) in enumerate(CASES):
            bio.check_time(deadline)
            if index == 6:
                oracle.set(1)
                require(oracle.get() == 1, "explicit_one_prior")
            prior = oracle.get()
            require(prior == (1 if index == 6 else 0), "fixed_case_prior_flag")
            record = {"name": name, "started": True, "passed": False, "first_error": None,
                      "unrelated": None, "owner_returned": False, "owner_exception": None}
            state["cases"].append(record)
            unrelated = None
            try:
                if index == 6:
                    unrelated = os.fork()
                    if unrelated == 0:
                        os._exit(17)
                    observed = os.waitid(os.P_PID, unrelated, os.WEXITED | os.WNOWAIT)
                    require(observed.si_pid == unrelated and observed.si_code == os.CLD_EXITED and
                            observed.si_status == 17, "real_unrelated_waitable_child")
                    record["unrelated"] = {"pid": unrelated, "group": os.getpgrp(),
                        "waitable_status": 17, "owner_did_not_reap": False}
                command = [str(PYTHON), "-I", "-S", "-B", str(SOURCE / "owner_group_child.py"), mode]
                limit = min(deadline, time.monotonic() + (2.0 if mode == "pipe" else 10.0))
                try:
                    owner.run(command, SOURCE, {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"},
                        OUTPUT / "commands", name, limit, 512, stderr_limit=512)
                    record["owner_returned"] = True
                except BaseException as exc:
                    record["owner_exception"] = {"type": type(exc).__name__, "message": str(exc)}
                restored = oracle.get()
                require(restored == prior, "independent_prior_flag_restored")
                receipt_path = OUTPUT / "commands" / (name + ".receipt.json")
                pin, raw, _ = bio.read_file(receipt_path, deadline, 128 * 1024, keep=True)
                receipt = json.loads(raw)
                stdout = bio.raw_file(OUTPUT / "commands" / (name + ".stdout.bin"), deadline, 512)
                stderr = bio.raw_file(OUTPUT / "commands" / (name + ".stderr.bin"), deadline, 512)
                marker = json.loads(stdout)
                require(marker["mode"] == mode and type(marker["leader"]) is int and
                        marker["leader"] > 1 and marker["leader"] != os.getpgrp() and stderr == b"",
                        "actual_child_marker_and_group")
                require(receipt["passed"] is expected_pass and receipt["returncode"] == expected_rc and
                        receipt["wait_returned"] is True and receipt["waitpid_ECHILD"] is True and
                        receipt["process_group_absent"] is True and receipt["eof"] ==
                        {"stdout": True, "stderr": True} and receipt["cleanup_error"] is None,
                        "unchanged_original_close_conditions")
                first = receipt["first_error"]
                require((first is None if expected_first is None else
                         first == {"type": "RuntimeError", "message": expected_first}),
                        "original_first_error_not_laundered")
                require(record["owner_returned"] is expected_pass and
                        (record["owner_exception"] is None if expected_pass else
                         record["owner_exception"] == {"type": "RuntimeError",
                             "message": "owned_command_failed:" + name}), "original_run_result_contract")
                lifecycle = receipt["linux_subreaper"]
                phases = lifecycle["phases"]
                require(lifecycle["prior_flag"] == prior == lifecycle["restored_flag"] and
                        lifecycle["enabled_before_spawn"] is True and lifecycle["restored"] is True and
                        len(lifecycle["prctl"]) <= 8 and phases["cleanup"]["complete"] is True,
                        "real_subreaper_setup_and_restoration")
                reaped = [item for phase in phases.values() for item in phase["reaped"]]
                require(all(phase["wait_calls"] <= 1024 and len(phase["reaped"]) <= 128
                            for phase in phases.values()), "fixed_reap_caps")
                if mode == "direct":
                    require(marker["child"] is None and reaped == [], "direct_child_not_group_reaped")
                else:
                    expected_exit = 0 if expected_pass else -signal.SIGKILL
                    require(len(reaped) == 1 and reaped[0]["pid"] == marker["child"] and
                            reaped[0]["exit_code"] == expected_exit, "exact_real_descendant_reaped")
                if expected_pass:
                    require(phases["natural"]["complete"] is True, "natural_completion")
                elif mode == "live":
                    require(phases["natural"]["complete"] is False and
                            phases["natural"]["deadline_reached"] is True and
                            phases["natural"]["reaped"] == [], "live_natural_gate_rejected")
                else:
                    require("natural" not in phases, "prior_error_skips_success_phase")
                if unrelated is not None:
                    waited_pid, status = os.waitpid(unrelated, os.WNOHANG)
                    require(waited_pid == unrelated and os.WIFEXITED(status) and
                            os.WEXITSTATUS(status) == 17 and
                            all(item["pid"] != unrelated for item in reaped), "unrelated_PGID_not_stolen")
                    record["unrelated"]["owner_did_not_reap"] = True
                    unrelated = None
                record.update(passed=True, receipt_pin=pin, marker=marker,
                              reaped=reaped, prior_flag=prior, restored_flag=restored,
                              expected_owner_pass=expected_pass, expected_first_error=expected_first)
            except BaseException as exc:
                record["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
                raise
            finally:
                if unrelated is not None:
                    try:
                        waited_pid, status = os.waitpid(unrelated, os.WNOHANG)
                        require(waited_pid == unrelated, "known_waitable_unrelated_cleanup")
                        record["unrelated_cleanup"] = {"pid": waited_pid, "raw_wait_status": status}
                    except BaseException as exc:
                        state["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
    finally:
        try:
            if oracle.get() != initial:
                oracle.set(initial)
            state["final_subreaper_flag"] = oracle.get()
            require(state["final_subreaper_flag"] == initial, "qualification_initial_flag_restored")
        except BaseException as exc:
            state["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})


def main():
    require(sys.platform == "linux" and Path(sys.executable).resolve() == PYTHON.resolve() and
            Path(__file__).resolve() == SOURCE / "owner_group_cases.py" and len(sys.argv) == 1,
            "fixed_linux_qualification_entry")
    _pin_before_import(SOURCE / "owned_command.py", OWNER_PIN)
    _pin_before_import(SOURCE / "owner_group_child.py", CHILD_PIN)
    _pin_before_import(BIO / "byte_inputs.py", BIO_PIN)
    sys.path.insert(0, str(BIO))
    sys.path.insert(0, str(SOURCE))
    import byte_inputs as bio
    import owned_command as owner
    require(Path(bio.__file__).resolve() == BIO / "byte_inputs.py" and
            Path(owner.__file__).resolve() == SOURCE / "owned_command.py", "exact_module_origins")
    # Reserve three pre-import reads, seven possible returned stdout reads, and 14 pipe logs.
    bio.READ_CAP = 4 * 1024 ** 2 - sum(pin["bytes"] + 1 for pin in (OWNER_PIN, CHILD_PIN, BIO_PIN)) - 7 * 512
    bio.READ_CALL_CAP, bio.WRITE_CAP = 1014, 2 * 1024 ** 2 - 14 * 512
    start = time.monotonic()
    work_end, final_end = start + 45.0, start + 55.0
    sources = [SOURCE / "owned_command.py", SOURCE / "owner_group_child.py",
               SOURCE / "owner_group_cases.py", BIO / "byte_inputs.py"]
    state = {"schema": "hepta.owner.group-reaping-qualification.v1", "passed": False,
        "cases": [], "first_error": None, "cleanup_errors": [], "source_before": {},
        "source_after": {}, "created_output": False,
        "prior_actual_failure_classification": "unknown_live_or_zombie"}
    try:
        require(ROOT.resolve(strict=True) == ROOT, "existing_canonical_qualification_parent")
        OUTPUT.mkdir(mode=0o700)
        state["created_output"] = True
        (OUTPUT / "commands").mkdir(mode=0o700)
        for path in sources:
            state["source_before"][str(path)] = bio.file_identity(path, work_end, 65536)
        run_cases(owner, bio, work_end, state)
        require([item["name"] for item in state["cases"]] == [item[0] for item in CASES] and
                all(item["passed"] for item in state["cases"]), "seven_fixed_cases")
    except BaseException as exc:
        state["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        for path in sources:
            try:
                state["source_after"][str(path)] = bio.file_identity(path, final_end, 65536)
            except BaseException as exc:
                state["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
    if not state["created_output"]:
        print(json.dumps({"passed": False, "created_output": False, "first_error": state["first_error"]}))
        return 1
    state["source_equal"] = len(state["source_before"]) == len(sources) and state["source_before"] == state["source_after"]
    state["passed"] = state["first_error"] is None and not state["cleanup_errors"] and not bio.CLEANUP and state["source_equal"]
    state["byte_inputs_io_before_result"], state["byte_inputs_cleanup_before_result"] = dict(bio.IO), list(bio.CLEANUP)
    state["elapsed_before_result"] = time.monotonic() - start
    raw = (json.dumps(state, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    require(len(raw) <= 256 * 1024, "qualification_result_cap")
    bio.write_new(OUTPUT / "RESULT.json", raw)
    require(bio.raw_file(OUTPUT / "RESULT.json", final_end, 256 * 1024) == raw, "whole_result_readback")
    print(json.dumps({"passed": state["passed"], "tests": len(state["cases"]),
                      "result_bytes": len(raw), "result_sha256": sha256(raw).hexdigest()}, sort_keys=True))
    return 0 if state["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
