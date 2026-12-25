"""Fixed eight-test and saved-STUDY run; CPU stdlib only, no model or exp/log."""
from pathlib import Path
from hashlib import sha256
import contextlib
import io
import json
import os
import stat
import sys
import time
import traceback
import types
import unittest

ROOT = Path("/home/qian-qi/.cache/ndu-shared-ti-correlation-282018167c22-v1")
SOURCE, OUTPUT = ROOT / "source_v1", ROOT / "run_v1"
STUDY = Path("/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/shared_ti_pilot_v2/STUDY.json")
FIXED = {
    "correlated_shared_ti.py": (SOURCE / "correlated_shared_ti.py", 5837, "c2fc10bcb716e806eaea54372bb529380cbfc00e0c0ae95bc9caf2775d07dbc3"),
    "test_correlated_shared_ti.py": (SOURCE / "test_correlated_shared_ti.py", 3164, "7cd5210b7f9c5472af3e3edd112b3a876064397ca622b03b2446e02366f022a6"),
    "STUDY.json": (STUDY, 2297708, "3c06c5eee9a548eea1db38c5e50125b08404c9e894ae89e21b740c5415cdc1a8")}
NAMES = (
    "test_01_same_arguments_are_correlated_despite_interval_width",
    "test_02_overlapping_enclosures_do_not_identify_arguments",
    "test_03_equal_average_argument_is_not_atomwise_equality",
    "test_04_changed_law_is_not_correlated_by_this_gate",
    "test_05_changed_context_or_fee_scope_is_rejected",
    "test_06_duplicate_or_partial_atoms_are_rejected",
    "test_07_wrong_token_quality_zero_does_not_freeze_pixel",
    "test_08_rare_factor_and_same_mu_support_are_exact")
EXPECTED = ["test_correlated_shared_ti.CorrelationTests." + n for n in NAMES]
START, READ_LIMIT, WRITE_LIMIT = time.monotonic(), 8 * 1024 ** 2, 4 * 1024 ** 2
READ = {"bytes": 0, "calls": 0, "opens": 0}
WRITTEN, ACTIVE = 0, None
BEFORE, AFTER, ERRORS, FILES = {}, {}, [], {}


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def clock(final=False):
    need(time.monotonic() - START <= (55 if final else 45), "final_deadline" if final else "work_deadline")


def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid, st.st_nlink,
            st.st_size, str(st.st_mtime_ns), str(st.st_ctime_ns)]


def read_input(name, spec, record, keep=False, final=False):
    clock(final)
    path, size, digest = spec
    row = {"path": str(path), "expected": {"bytes": size, "sha256": digest},
           "bytes": 0, "sha256": None, "complete": False, "verified": False}
    record[name] = row
    before = path.lstat()
    row["metadata"] = stamp(before)
    need(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode) and
         before.st_size == size, "fixed_ordinary_input:" + name)
    READ["opens"] += 1
    need(READ["opens"] <= 12, "input_open_limit")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    data, h, total, primary = [], sha256(), 0, None
    try:
        need(stamp(os.fstat(fd)) == row["metadata"], "opened_input_identity")
        while True:
            clock(final)
            amount = min(65536, size - total) if total < size else 1
            need(amount <= READ_LIMIT - READ["bytes"], "8MiB_read_reservation")
            READ["calls"] += 1
            need(READ["calls"] <= 256, "read_call_limit")
            raw = os.read(fd, amount)
            READ["bytes"] += len(raw)
            if total == size:
                need(not raw, "input_growth")
                break
            need(raw and len(raw) <= amount, "complete_bounded_input")
            h.update(raw)
            total += len(raw)
            row["bytes"] = total
            if keep:
                data.append(raw)
        row["sha256"], row["complete"] = h.hexdigest(), True
        need(stamp(os.fstat(fd)) == row["metadata"], "input_open_metadata_after")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        row["sha256"] = h.hexdigest()
        try:
            os.close(fd)
        except OSError as exc:
            row["close_error"] = {"type": type(exc).__name__, "message": str(exc)}
            if primary is None:
                raise
    need(stamp(path.lstat()) == row["metadata"], "input_path_metadata_after")
    need(row["bytes"] == size and row["sha256"] == digest, "input_full_pin:" + name)
    row["verified"] = True
    return b"".join(data) if keep else None


class Capture(io.StringIO):
    def __init__(self):
        super().__init__()
        self.bytes, self.complete = 0, True

    def write(self, value):
        raw = value.encode("utf-8")
        if len(raw) > 1024 ** 2 - self.bytes:
            self.complete = False
            raise RuntimeError("captured_stream_1MiB_limit")
        self.bytes += len(raw)
        return super().write(value)


class ExactResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        global ACTIVE
        super().__init__(*args, **kwargs)
        self.started = []
        ACTIVE = self

    def startTest(self, test):
        clock()
        self.started.append(test.id())
        super().startTest(test)


def load_verified(name, raw):
    need(name not in sys.modules, "no_preexisting_candidate_module")
    module = types.ModuleType(name)
    module.__file__, module.__package__ = str(SOURCE / (name + ".py")), ""
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def inventory(suite):
    result = []
    for item in suite:
        result.extend(inventory(item) if isinstance(item, unittest.TestSuite) else [item.id()])
    return result


def put(name, raw):
    global WRITTEN
    clock(final=True)
    need(name in {"stdout.txt", "stderr.txt", "ANALYSIS.json", "RESULT.json", "MANIFEST.json"} and
         len(raw) <= WRITE_LIMIT - WRITTEN, "fixed_output_and_4MiB_reservation")
    fd = os.open(OUTPUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    h, total = sha256(), 0
    FILES[name] = {"bytes": 0, "sha256": None, "complete": False}
    try:
        while total < len(raw):
            clock(final=True)
            count = os.write(fd, raw[total:total + 65536])
            need(0 < count <= min(65536, len(raw) - total), "output_partial_write")
            h.update(raw[total:total + count])
            total += count
            WRITTEN += count
            FILES[name]["bytes"] = total
        os.fsync(fd)
        FILES[name].update(sha256=h.hexdigest(), complete=True)
    finally:
        os.close(fd)


def encoded(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("ascii")


def main():
    out, err = Capture(), Capture()
    inputs, modules, found, analysis = {}, {}, [], None
    phase, output_created, analysis_attempts = "admission", False, 0
    try:
        need(len(sys.argv) == 3 and sys.argv[1].isascii() and sys.argv[1].isdigit() and
             1 <= len(sys.argv[1]) <= 6 and str(int(sys.argv[1])) == sys.argv[1] and
             0 < int(sys.argv[1]) <= 65536 and len(sys.argv[2]) == 64 and
             all(c in "0123456789abcdef" for c in sys.argv[2]), "fixed_runner_pin_arguments")
        need(sys.executable == "/usr/bin/python3.14" and sys.flags.isolated == 1 and
             sys.flags.no_site == 1 and sys.dont_write_bytecode, "fixed_isolated_stdlib_python")
        need(Path(__file__) == SOURCE / "run_correlation.py" and
             ROOT.resolve(strict=True) == ROOT and stat.S_ISDIR(ROOT.lstat().st_mode),
             "fixed_source_and_output_root")
        inputs = {"run_correlation.py": (SOURCE / "run_correlation.py", int(sys.argv[1]), sys.argv[2]), **FIXED}
        OUTPUT.mkdir(mode=0o700)
        output_created = True
        raw = {name: read_input(name, spec, BEFORE, keep=True) for name, spec in inputs.items()}
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            phase = "load_verified_modules"
            core = load_verified("correlated_shared_ti", raw["correlated_shared_ti.py"])
            tests = load_verified("test_correlated_shared_ti", raw["test_correlated_shared_ti.py"])
            modules = {m.__name__: m.__file__ for m in (core, tests)}
            loader = unittest.TestLoader()
            suite = loader.loadTestsFromModule(tests)
            found = inventory(suite)
            need(not loader.errors and found == EXPECTED and suite.countTestCases() == 8,
                 "exact_eight_test_inventory")
            phase = "qualification"
            observed = unittest.TextTestRunner(stream=err, verbosity=2, resultclass=ExactResult,
                                               failfast=False, buffer=False).run(suite)
            clock()
            need(observed.testsRun == 8 and observed.started == EXPECTED and
                 observed.wasSuccessful() and not observed.skipped and
                 not observed.expectedFailures and not observed.unexpectedSuccesses,
                 "all_eight_actual_tests_without_skips")
            phase = "saved_analysis"
            analysis_attempts += 1
            analysis = core.analyze_fixed_study(raw["STUDY.json"])
            clock()
            need(analysis["model_calls"] == analysis["exp_calls"] == analysis["log_calls"] == 0 and
                 analysis["direct_old_count_sum_recomputed"] is False and
                 analysis["modified_original_outputs"] is False and
                 analysis["full_domain_or_physical_certificate"] is None, "fixed_analysis_scope")
            phase = "completed"
    except BaseException as exc:
        ERRORS.append({"phase": phase, "type": type(exc).__name__, "message": str(exc),
                       "traceback": traceback.format_exc()})
    finally:
        for name, spec in inputs.items():
            try:
                read_input(name, spec, AFTER, final=True)
            except BaseException as exc:
                ERRORS.append({"phase": "after:" + name, "type": type(exc).__name__, "message": str(exc),
                               "traceback": traceback.format_exc()})
    equal = (set(BEFORE) == set(AFTER) == set(inputs) and len(inputs) == 4 and
             all(BEFORE[n].get("verified") and AFTER[n].get("verified") for n in inputs) and
             BEFORE == AFTER)
    if not equal:
        ERRORS.append({"phase": "after", "type": "RuntimeError", "message": "all_input_pins_and_metadata_equal"})
    if not (out.complete and err.complete):
        ERRORS.append({"phase": "logs", "type": "RuntimeError", "message": "complete_captured_streams_required"})
    failures = lambda name: [{"test": t.id(), "traceback": value} for t, value in getattr(ACTIVE, name, [])]
    test_result = {"expected_inventory": EXPECTED, "actual_inventory": found,
        "started": getattr(ACTIVE, "started", []), "testsRun": getattr(ACTIVE, "testsRun", 0),
        "failures": failures("failures"), "errors": failures("errors"),
        "skipped": [{"test": t.id(), "reason": reason} for t, reason in getattr(ACTIVE, "skipped", [])],
        "expectedFailures": failures("expectedFailures"),
        "unexpectedSuccesses": [t.id() for t in getattr(ACTIVE, "unexpectedSuccesses", [])]}
    success = not ERRORS and phase == "completed" and analysis is not None
    report = {"schema": "hepta.shared-ti.correlation-run.v1", "passed": success,
        "phase": phase, "first_error": ERRORS[0] if ERRORS else None, "all_errors": ERRORS,
        "tests": test_result, "analysis_attempts": analysis_attempts, "analysis_completed": analysis is not None,
        "source_and_study_before": BEFORE, "source_and_study_after": AFTER,
        "input_before_after_equal": equal, "module_paths": modules,
        "python": {"executable": sys.executable, "version": sys.version,
                   "implementation": sys.implementation.name, "cache_tag": sys.implementation.cache_tag,
                   "isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
                   "dont_write_bytecode": sys.dont_write_bytecode,
                   "qualification_scope": "reported CPU stdlib interpreter; no full runtime-library recertification"},
        "read_io": dict(READ), "read_limit_bytes": READ_LIMIT,
        "logs": {"stdout_bytes": out.bytes, "stderr_bytes": err.bytes,
                 "complete": out.complete and err.complete},
        "work": {"new_model_calls": 0, "new_exp_calls": 0, "new_log_calls": 0,
                 "training_updates": 0, "network_requests": 0, "subprocess_starts": 0},
        "wall_seconds_before_output": time.monotonic() - START,
        "limits": {"work_seconds": 45, "final_seconds": 55, "host_seconds": 60,
                   "memory_bytes": 268435456, "cpu_quota_percent": 100, "write_bytes": WRITE_LIMIT},
        "scope": "Eight finite tests and fixed two-context saved algebra; no independent old leaf-count rescan or general-domain certificate."}
    try:
        need(output_created, "new_output_created")
        put("stdout.txt", out.getvalue().encode("utf-8"))
        put("stderr.txt", err.getvalue().encode("utf-8"))
        put("ANALYSIS.json", encoded({"status": "completed" if analysis is not None else "not_run",
                                     "value": analysis}))
        report["output_prefix"] = dict(FILES)
        report["bytes_written_before_result"] = WRITTEN
        put("RESULT.json", encoded(report))
        put("MANIFEST.json", encoded({"schema": "hepta.output-manifest.v1", "files": dict(FILES),
                                     "bytes_before_manifest": WRITTEN,
                                     "readback": "Root must fully receive and verify these files and successful H terminal"}))
        fd = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        clock(final=True)
    except BaseException as exc:
        print(json.dumps({"passed": False, "phase": "output_finalization", "type": type(exc).__name__,
                          "message": str(exc), "prior_first_error": report["first_error"],
                          "written": FILES, "actual_written_bytes": WRITTEN}), file=sys.stderr)
        traceback.print_exc()
        return 1
    print(json.dumps({"passed": success, "testsRun": test_result["testsRun"],
                      "analysis_completed": analysis is not None, "read_io": READ,
                      "written_bytes": WRITTEN, "result": FILES["RESULT.json"]}, sort_keys=True))
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
