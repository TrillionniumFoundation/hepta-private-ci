"""Four real-file identity bound cases; no Owner, model, or decoder dispatch."""
import time
START = time.monotonic()
START_NS = time.monotonic_ns()
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import types
import tempfile
import unittest

ROOT = Path("/home/qian-qi/.cache/ndu-audio-full-common-identity-fixture-282018167c22-v1")
SOURCE, OUTPUT = ROOT / "source_v1", ROOT / "result_v1"
PYTHON = {"bytes":7477160,"sha256":"52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
SOURCES = {
    "full_common.py": {
        "bytes": 7424,
        "sha256": "bd6bbb4448a17cc19734d04ee0e3f22525ee37c7db13b67326096e15a54966ee"
    },
    "test_identity_read_bound.py": {
        "bytes": 4074,
        "sha256": "4505d9bdb1493bbc61f074ee0728210ff77f20d436dbde03939314e5ca7dd4f5"
    },
    "IDENTITY_REVISION_MANIFEST.json": {
        "bytes": 1010,
        "sha256": "e402ab39cf43971ba1de959fb279467977e07175a283ed776600b5ae575f3565"
    }
}
NAMES = [
    "test_identity_unchanged_file_at_cap",
    "test_identity_growth_after_stat_never_returns_over_cap",
    "test_identity_empty_file_zero_cap",
    "test_identity_oversize_rejects_before_payload_open"
]
READ = {"calls":0,"returned_bytes":0,"file_attempts":0}
CLEANUP, OBSERVED, FIRST_TEST_ERROR = [], [], []
CASES = [{"name":name,"status":"not_run"} for name in NAMES]


def need(ok, text):
    if not ok:
        raise RuntimeError(text)


def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,
            s.st_size,s.st_mtime_ns,s.st_ctime_ns]


def close(stream, primary):
    try:
        stream.close()
    except BaseException as error:
        CLEANUP.append({"type":type(error).__name__,"message":str(error)})
        if primary is None:
            raise


def read_pin(path, pin, deadline, retain=False):
    row = {"path":str(path),"completed":False,"pin":None,"metadata":None}
    OBSERVED.append(row); READ["file_attempts"] += 1
    need(time.monotonic() < deadline and path.resolve(strict=True) == path, "source_time_path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
         before.st_size == pin["bytes"], "source_regular_size")
    stream, primary, total, digest, saved = path.open("rb"), None, 0, hashlib.sha256(), []
    try:
        need(stamp(before) == stamp(os.fstat(stream.fileno())), "source_open_identity")
        while True:
            amount = min(1048576, pin["bytes"] + 1 - total)
            need(time.monotonic() < deadline and READ["calls"] < 64 and amount > 0 and
                 amount <= (20 << 20) - READ["returned_bytes"], "source_read_budget")
            READ["calls"] += 1
            block = stream.read(amount); READ["returned_bytes"] += len(block); total += len(block)
            digest.update(block)
            need(total <= pin["bytes"], "source_read_extent")
            if retain:
                saved.append(block)
            if not block:
                break
        row.update(pin={"bytes":total,"sha256":digest.hexdigest()},metadata=stamp(before))
        need(row["pin"] == pin and stamp(before) == stamp(os.fstat(stream.fileno())) and
             stamp(before) == stamp(path.lstat()), "source_full_identity")
        row["completed"] = True
        return b"".join(saved), row
    except BaseException as error:
        primary = error
        raise
    finally:
        close(stream, primary)


def load(name, path, raw):
    module = types.ModuleType(name); module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


class BoundedText(io.StringIO):
    def __init__(self):
        super().__init__(); self.byte_count = 0
    def write(self, text):
        amount = len(text.encode("utf-8"))
        need(amount <= 65536 - self.byte_count, "test_text_byte_cap")
        self.byte_count += amount
        return super().write(text)


class Recorded(unittest.TextTestResult):
    def startTest(self, test):
        need(time.monotonic() < START + 20, "case_work_deadline")
        name = test._testMethodName
        need(name in NAMES and test.id() == "test_identity_read_bound.IdentityReadBoundCases." + name,
             "fixed_case_identity")
        self.active = CASES[NAMES.index(name)]
        need(self.active["status"] == "not_run", "one_attempt_per_case")
        self.active["status"] = "started"
        super().startTest(test)
    def addSuccess(self, test):
        self.active["status"] = "passed"; super().addSuccess(test)
    def addFailure(self, test, error):
        self.active.update(status="failed",error_type=error[0].__name__,error=str(error[1]))
        if not FIRST_TEST_ERROR:
            FIRST_TEST_ERROR.append({"type":error[0].__name__,"message":str(error[1]),"case":self.active["name"]})
        super().addFailure(test,error)
    def addError(self, test, error):
        self.active.update(status="error",error_type=error[0].__name__,error=str(error[1]))
        if not FIRST_TEST_ERROR:
            FIRST_TEST_ERROR.append({"type":error[0].__name__,"message":str(error[1]),"case":self.active["name"]})
        super().addError(test,error)


def bounded_output(path, cap):
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
         "bounded_output_regular")
    stream, primary = path.open("rb"), None
    try:
        data = stream.read(cap+1)
        need(len(data) == before.st_size and stamp(before) == stamp(os.fstat(stream.fileno())) and
             stamp(before) == stamp(path.lstat()), "stable_whole_output")
        return data
    except BaseException as error:
        primary = error
        raise
    finally:
        close(stream, primary)


def put(name, raw, cap):
    need(len(raw) <= cap, "output_size_cap")
    path = OUTPUT / name
    stream, primary = path.open("xb"), None
    try:
        need(stream.write(raw) == len(raw), "complete_output_write")
        stream.flush(); os.fsync(stream.fileno())
    except BaseException as error:
        primary = error
        raise
    finally:
        close(stream, primary)
    need(bounded_output(path,cap) == raw, "whole_output_readback")
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def module_origins():
    # -I -S disables user/site additions. This is an origin observation, not a
    # substitute for a separately qualified full stdlib/native runtime profile.
    stdlib = Path(os.__file__).resolve(strict=True).parent
    rows = {}
    for name, module in sorted(sys.modules.copy().items()):
        path = getattr(module, "__file__", None)
        if path is None:
            continue
        resolved = Path(path).resolve(strict=True)
        need(resolved == Path(__file__).resolve() or
             resolved in {SOURCE / n for n in SOURCES} or
             (resolved.is_relative_to(stdlib) and not
              {"site-packages","dist-packages"}.intersection(resolved.parts)),
             "stdlib_or_frozen_source_module")
        rows[name] = str(resolved)
    need(len(rows) <= 256 and not any(n in sys.modules for n in ("torch","torchaudio","numpy")),
         "no_neural_runtime_module")
    return {"stdlib_root":str(stdlib),"file_origins":rows,"full_stdlib_byte_profile_verified":False}


def main():
    OUTPUT.mkdir(mode=0o700)
    deadline, final = START + 20, START + 27
    text = BoundedText()
    result = {"schema":"ndu.audio-owner.full-common-identity-file-fixtures.v1","passed":False,"first_error":None,
              "cases":CASES,"cleanup_errors":CLEANUP,"source_observations":OBSERVED,
              "source_reads":READ,"source_before":{},"source_after":{},
              "backend_or_model_or_decoder_calls":0,"rust_compilation":False}
    sources, raw = {}, {}
    temporary_parent = ROOT / "fixture_files_v1"
    previous_tempdir = tempfile.tempdir
    try:
        need(Path(sys.executable).resolve() == Path("/usr/bin/python3.14") and
             sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
             "fixed_isolated_stdlib_python")
        need(len(sys.argv) == 3 and sys.argv[1].isascii() and sys.argv[1].isdecimal() and
             0 < int(sys.argv[1]) <= 65536 and len(sys.argv[2]) == 64 and
             all(c in "0123456789abcdef" for c in sys.argv[2]), "fixed_runner_pin_arguments")
        need(Path(__file__).resolve(strict=True) == SOURCE / "run_identity_fields.py", "fixed_runner_path")
        sources = {Path("/usr/bin/python3.14"):PYTHON,
            SOURCE / "run_identity_fields.py":{"bytes":int(sys.argv[1]),"sha256":sys.argv[2]},
            **{SOURCE / name:pin for name,pin in SOURCES.items()}}
        for path, pin in sources.items():
            data, row = read_pin(path,pin,deadline,path.name in SOURCES)
            result["source_before"][str(path)] = row
            if path.name in SOURCES:
                raw[path.name] = data
        for name in ("full_common","test_identity_read_bound"):
            module = load(name,SOURCE / (name+".py"),raw[name+".py"])
        result["modules_before_tests"] = module_origins()
        temporary_parent.mkdir(mode=0o700)
        tempfile.tempdir = str(temporary_parent)
        result["fixture_directory"] = str(temporary_parent)
        result["identity_revision_manifest_pin"] = SOURCES["IDENTITY_REVISION_MANIFEST.json"]
        suite = unittest.TestSuite(module.IdentityReadBoundCases(name) for name in NAMES)
        need(suite.countTestCases() == 4, "exact_four_tests")
        actual = unittest.TextTestRunner(stream=text,verbosity=2,failfast=True,
                                        resultclass=Recorded).run(suite)
        for case in CASES:
            if case["status"] == "started":
                case["status"] = "incomplete"
        result["tests_run"] = actual.testsRun
        result["passed"] = actual.wasSuccessful() and actual.testsRun == 4 and all(
            c["status"] == "passed" for c in CASES)
        if not result["passed"]:
            result["first_error"] = FIRST_TEST_ERROR[0] if FIRST_TEST_ERROR else {
                "type":"TestFailure","message":"frozen four identity cases incomplete or failed"}
        result["modules_after_tests"] = module_origins()
        need(time.monotonic() < deadline, "work_completion_deadline")
    except BaseException as error:
        result["passed"] = False
        result["first_error"] = result["first_error"] or {"type":type(error).__name__,"message":str(error)}
        for case in CASES:
            if case["status"] == "started":
                case["status"] = "incomplete"
    finally:
        tempfile.tempdir = previous_tempdir
        result["fixture_parent_retained"] = str(temporary_parent)
        for path,pin in sources.items():
            try:
                _, row = read_pin(path,pin,final)
                result["source_after"][str(path)] = row
                need(row == result["source_before"].get(str(path)), "same_source_run_epoch")
            except BaseException as error:
                result["passed"] = False
                item = {"type":type(error).__name__,"message":str(error)}
                CLEANUP.append(item); result["first_error"] = result["first_error"] or item
    if time.monotonic() >= final or CLEANUP:
        result["passed"] = False
        result["first_error"] = result["first_error"] or {"type":"RuntimeError","message":"final_deadline_or_cleanup"}
    result["passed_cases"] = sum(c["status"] == "passed" for c in CASES)
    result["wall_ns_before_outputs"] = time.monotonic_ns()-START_NS
    return finalize(result, text, final)


def finalize(result, text, final):
    try:
        outputs = {"TEST_OUTPUT.txt":put("TEST_OUTPUT.txt",text.getvalue().encode("utf-8"),65536)}
        raw_result = (json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        outputs["RESULT.json"] = put("RESULT.json",raw_result,65536)
        raw_manifest = (json.dumps({"files":outputs},sort_keys=True,separators=(",",":"))+"\n").encode()
        outputs["OUTPUT_MANIFEST.json"] = put("OUTPUT_MANIFEST.json",raw_manifest,8192)
        need({p.name for p in OUTPUT.iterdir()} == set(outputs), "exact_output_inventory")
        for name,pin in outputs.items():
            path = OUTPUT / name; before = path.lstat()
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                 before.st_size == pin["bytes"], "final_regular_artifact")
            data = bounded_output(path,pin["bytes"])
            need(stamp(before) == stamp(path.lstat()) and hashlib.sha256(data).hexdigest() == pin["sha256"],
                 "final_full_output_identity")
        print(json.dumps({"passed":result["passed"],"passed_cases":result["passed_cases"],
                          "files":outputs},sort_keys=True),flush=True)
        need(time.monotonic() < final, "post_stdout_deadline")
        return 0 if result["passed"] else 1
    except BaseException as error:
        late = {"schema":"ndu.audio-owner.full-common-identity-file-fixtures.finalization-failed.v1",
                "passed":False,"first_error":result.get("first_error") or
                    {"type":type(error).__name__,"message":str(error)},
                "late_error":{"type":type(error).__name__,"message":str(error)},
                "cases":CASES,"source_reads":READ,"prior_outputs_preserved":True}
        try:
            put("FINALIZATION_FAILED.json",
                (json.dumps(late,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode(),65536)
        except BaseException as save_error:
            late["failure_save_error"] = {"type":type(save_error).__name__,"message":str(save_error)}
        print(json.dumps(late,sort_keys=True),flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
