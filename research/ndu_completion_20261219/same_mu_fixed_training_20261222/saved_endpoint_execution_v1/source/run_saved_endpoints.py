"""Ten fixed fixtures followed by one exact saved-table audit; no model dispatch."""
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
import unittest

ROOT = Path("/home/qian-qi/.cache/ndu-same-mu-saved-endpoint-audit-282018167c22-v1")
SOURCE, OUTPUT = ROOT / "source_v1", ROOT / "result_v1"
PYTHON = {"bytes":7477160,"sha256":"52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
SOURCES = {
    "same_mu_saved_endpoints.py": {
        "bytes": 11069,
        "sha256": "54c3bbeeb2b386cc4556fe98322562ab81cb2c1f1acfd4bddbfef9112fa10178"
    },
    "test_same_mu_saved_endpoints.py": {
        "bytes": 9571,
        "sha256": "ce0f6e726271f68410b23a83a735ae3698cff442ab40e459274003999a386374"
    },
    "exact_cost.py": {
        "bytes": 7310,
        "sha256": "bbb9b6feef9b224bcd9c6f946948c1685a84e24f746db200d7cb292640a90fb6"
    },
    "bounded_npz.py": {
        "bytes": 6799,
        "sha256": "aa910b647e92ea4e118f1b19801d173e9add20d6fac8e99fd4c57a0c2f3910d0"
    },
    "baseline_io.py": {
        "bytes": 14473,
        "sha256": "ce3d5b6a7ce49726600bd8da0f0a50eafc764e1b656d29e219bb8d785ebb59f3"
    },
    "saved_endpoint_inputs.py": {
        "bytes": 10374,
        "sha256": "6447ee28978e0d2f5d3375eb142cb6a778bd52da302c757e6e83fe2d9c8b2962"
    },
    "INPUT_PLAN.json": {
        "bytes": 7296,
        "sha256": "5c8bef4927f095d2742df3418ecdb62a4d16e3c254aec1c61fef4bf473db5143"
    },
    "PRODUCER_RECEIPT.json": {
        "bytes": 6799,
        "sha256": "5e74fe7f816356d7ffe33a650cd4d820a26a60edd53f7f2f353146c0fa74c790"
    },
    "KERNEL_MANIFEST.json": {
        "bytes": 2147,
        "sha256": "31a527877ac5fd410dac80b709264e0df1417b7dd7b26e60424ac1f0a49c9d6f"
    },
    "ORACLES.json": {
        "bytes": 1506,
        "sha256": "43a5e0ff74403b93d87e216c4d37a3db7e90fe9fd349549ea4b9735201d3610e"
    }
}
NAMES = [
    "test_01_reordered_real_ID_mapping_and_favorable_signs",
    "test_02_same_mu_is_not_difference_of_two_worst_values",
    "test_03_primary_population_does_not_replace_constraints",
    "test_04_negative_quality_column_has_cost_sign",
    "test_05_actual_RNE_normalization_collision_keeps_raw_MAC",
    "test_06_smallest_positive_F64_and_exact_ratio",
    "test_07_reordered_final_ID_table_is_rejected_before_values",
    "test_08_changed_baseline_copy_is_rejected_before_values",
    "test_09_nonfinite_moment_word_is_a_preserved_failure",
    "test_10_checkpoint_exception_is_not_an_expected_numeric_return"
]
READ = {"calls":0,"returned_bytes":0,"file_attempts":0}
CLEANUP, OBSERVED, FIRST_TEST_ERROR = [], [], []
CASES = [{"name":name,"status":"not_run"} for name in NAMES]
OUTPUT_IO = {"write_attempts":0,"reserved_write_bytes":0,"returned_write_bytes":0,
             "read_calls":0,"reserved_read_bytes":0,"returned_read_bytes":0}
MODULES = ("exact_cost","bounded_npz","baseline_io","same_mu_saved_endpoints",
           "test_same_mu_saved_endpoints","saved_endpoint_inputs")


def checkpoint():
    need(time.monotonic() < START + 20, "saved_endpoint_work_deadline")


def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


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
            need(time.monotonic() < deadline and READ["calls"] < 128 and amount > 0 and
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
        need(name in NAMES and test.id() == "test_same_mu_saved_endpoints.SavedEndpointCases." + name,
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
    need(cap+1 <= (36 << 20) - OUTPUT_IO["reserved_read_bytes"], "output_read_reservation")
    OUTPUT_IO["reserved_read_bytes"] += cap+1
    stream, primary = path.open("rb"), None
    try:
        OUTPUT_IO["read_calls"] += 1
        data = stream.read(cap+1)
        OUTPUT_IO["returned_read_bytes"] += len(data)
        need(len(data) == before.st_size and stamp(before) == stamp(os.fstat(stream.fileno())) and
             stamp(before) == stamp(path.lstat()), "stable_whole_output")
        return data
    except BaseException as error:
        primary = error
        raise
    finally:
        close(stream, primary)


def put(name, raw, cap):
    need(len(raw) <= cap and len(raw) <= (18 << 20) - OUTPUT_IO["reserved_write_bytes"],
         "output_size_cap")
    OUTPUT_IO["write_attempts"] += 1
    OUTPUT_IO["reserved_write_bytes"] += len(raw)
    path = OUTPUT / name
    stream, primary = path.open("xb"), None
    try:
        returned = stream.write(raw)
        OUTPUT_IO["returned_write_bytes"] += returned
        need(returned == len(raw), "complete_output_write")
        stream.flush(); os.fsync(stream.fileno())
    except BaseException as error:
        primary = error
        raise
    finally:
        close(stream, primary)
    need(bounded_output(path,len(raw)) == raw, "whole_output_readback")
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


def qualification(module, text, expected, result):
    suite = unittest.TestSuite(module.SavedEndpointCases(name) for name in NAMES)
    need(suite.countTestCases() == 10 and NAMES == expected["tests"], "exact_ten_tests")
    actual = unittest.TextTestRunner(stream=text,verbosity=2,failfast=True,
                                    resultclass=Recorded).run(suite)
    observations = module.OBSERVATIONS
    totals = {k:sum(w[k] for w in observations) for k in expected["registered_candidate_totals"]}
    passed = (actual.wasSuccessful() and actual.testsRun == 10
              and all(c["status"] == "passed" for c in CASES)
              and not actual.skipped and not actual.expectedFailures
              and not actual.unexpectedSuccesses)
    result.update(schema="hepta.same-mu.saved-endpoint-qualification.v1",passed=False,tests_passed=passed,
        cases=CASES,tests_run=actual.testsRun,failures=len(actual.failures),errors=len(actual.errors),
        skipped=len(actual.skipped),expected_failures=len(actual.expectedFailures),
        unexpected_successes=len(actual.unexpectedSuccesses),observations=observations,
        registered_totals=totals,expected_registered_totals=expected["registered_candidate_totals"],
        oracle_assertion_work="fixed unittest assertions outside candidate Book; process deadline applies")
    result["passed"] = (passed and len(observations) == expected["expected_calls"]
         and sum(w["completed"] is True for w in observations) == expected["expected_completed"]
         and sum(w["first_error"] is not None for w in observations) == expected["expected_rejected"]
         and totals == expected["registered_candidate_totals"])
    need(result["passed"], "ten_oracles_and_registered_work")
    return result


def main():
    OUTPUT.mkdir(mode=0o700)
    deadline, final = START + 20, START + 27
    text = BoundedText()
    result = {"schema":"hepta.same-mu.saved-endpoint-execution.v1","passed":False,"first_error":None,
              "cases":CASES,"cleanup_errors":CLEANUP,"source_observations":OBSERVED,
              "source_reads":READ,"source_before":{},"source_after":{},
              "input_before":{},"input_after":{},"output_IO_before_result":None,
              "qualification":{"passed":False,"status":"not_started"},
              "admission":{"completed":False,"stage":"not_started"},
              "actual_work":None,"new_model_AD_exp_log_updates":0,
              "producer_training_gate_changed":False,"physical_qplus_certified":False}
    sources, inputs, raw, modules, endpoint = {}, {}, {}, {}, None
    try:
        need(Path(sys.executable).resolve() == Path("/usr/bin/python3.14") and
             sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
             "fixed_isolated_stdlib_python")
        need(len(sys.argv) == 3 and sys.argv[1].isascii() and sys.argv[1].isdecimal() and
             0 < int(sys.argv[1]) <= 65536 and len(sys.argv[2]) == 64 and
             all(c in "0123456789abcdef" for c in sys.argv[2]), "fixed_runner_pin_arguments")
        need(Path(__file__).resolve(strict=True) == SOURCE / "run_saved_endpoints.py", "fixed_runner_path")
        sources = {Path("/usr/bin/python3.14"):PYTHON,
            SOURCE / "run_saved_endpoints.py":{"bytes":int(sys.argv[1]),"sha256":sys.argv[2]},
            **{SOURCE / name:pin for name,pin in SOURCES.items()}}
        for path, pin in sources.items():
            data, row = read_pin(path,pin,deadline,path.name in SOURCES)
            result["source_before"][str(path)] = row
            if path.name in SOURCES:
                raw[path.name] = data
        plan, receipt, expected = (json.loads(raw[n]) for n in
                                  ("INPUT_PLAN.json","PRODUCER_RECEIPT.json","ORACLES.json"))
        kernel_manifest = json.loads(raw["KERNEL_MANIFEST.json"])
        for name in ("same_mu_saved_endpoints.py","test_same_mu_saved_endpoints.py","ORACLES.json"):
            recorded = kernel_manifest["files"][name]
            need({k:recorded[k] for k in ("bytes","sha256")} == SOURCES[name],
                 "original_kernel_and_oracles_pin")
        for name in MODULES:
            modules[name] = load(name,SOURCE / (name+".py"),raw[name+".py"])
        result["modules_before_tests"] = module_origins()
        result["qualification"]["status"] = "started"
        qualification(modules["test_same_mu_saved_endpoints"],text,expected,result["qualification"])
        checkpoint()
        input_raw = {}
        inputs = {k:{"path":Path(v["path"]),"pin":v["pin"]} for k,v in plan["files"].items()}
        for key, item in inputs.items():
            data, row = read_pin(item["path"],item["pin"],deadline,True)
            result["input_before"][key] = row
            input_raw[key] = data
        payload = modules["saved_endpoint_inputs"].prepare(input_raw,plan,receipt,checkpoint,
                                                           result["admission"])
        core = modules["same_mu_saved_endpoints"]
        result["actual_work"] = core.new_work()
        endpoint = core.audit_saved_endpoints(payload,work=result["actual_work"],
                                               synthetic=False,checkpoint=checkpoint)
        need(result["actual_work"]["completed"] is True and
             all(result["actual_work"][k] == v for k,v in expected["normal_full_call"].items()),
             "actual_complete_registered_work")
        need(endpoint["all_512_vertices_checked"] is True
             and len(endpoint["vertices"]) == 512
             and endpoint["populations"] == {"primary":1078,"constraints":512},
             "complete_fixed_endpoint_scope")
        result["endpoint_status"] = {k:endpoint[k] for k in
            ("all_four_canonical_constraints","same_mu_all_strict_CE_gain",
             "all_512_vertices_checked","physical_qplus_certified","external_domain_evaluated",
             "true_exp_rounding_certified")}
        result["passed"] = True
        result["modules_after_work"] = module_origins()
        checkpoint()
    except BaseException as error:
        result["passed"] = False
        result["first_error"] = (FIRST_TEST_ERROR[0] if FIRST_TEST_ERROR else
                                {"type":type(error).__name__,"message":str(error)})
        for case in CASES:
            if case["status"] == "started":
                case["status"] = "incomplete"
        test_module = modules.get("test_same_mu_saved_endpoints")
        if test_module is not None:
            result["qualification"]["observations"] = test_module.OBSERVATIONS
    finally:
        for path,pin in sources.items():
            try:
                _, row = read_pin(path,pin,final)
                result["source_after"][str(path)] = row
                need(row == result["source_before"].get(str(path)), "same_source_run_epoch")
            except BaseException as error:
                result["passed"] = False
                item = {"type":type(error).__name__,"message":str(error)}
                CLEANUP.append(item); result["first_error"] = result["first_error"] or item
        for key,item in inputs.items():
            try:
                _, row = read_pin(item["path"],item["pin"],final)
                result["input_after"][key] = row
                need(row == result["input_before"].get(key), "same_input_run_epoch")
            except BaseException as error:
                result["passed"] = False
                item = {"type":type(error).__name__,"message":str(error)}
                CLEANUP.append(item); result["first_error"] = result["first_error"] or item
    if time.monotonic() >= final or CLEANUP:
        result["passed"] = False
        result["first_error"] = result["first_error"] or {"type":"RuntimeError","message":"final_deadline_or_cleanup"}
    result["passed_cases"] = sum(c["status"] == "passed" for c in CASES)
    result["wall_ns_before_outputs"] = time.monotonic_ns()-START_NS
    return finalize(result, text, endpoint, final)


def finalize(result, text, endpoint, final):
    try:
        outputs = {"TEST_OUTPUT.txt":put("TEST_OUTPUT.txt",text.getvalue().encode("utf-8"),65536)}
        outputs["QUALIFICATION.json"] = put("QUALIFICATION.json",encode(result["qualification"]),512 << 10)
        document = {"schema":"hepta.same-mu.saved-endpoint-actual-document.v1",
            "computed":endpoint is not None,"source_input_closure_passed":result["passed"],
            "original_H_and_reading":result["admission"],"work":result["actual_work"],
            "audit":endpoint,"first_error":result["first_error"]}
        outputs["ENDPOINTS.json"] = put("ENDPOINTS.json",encode(document),16 << 20)
        result["output_IO_before_result"] = dict(OUTPUT_IO)
        outputs["RESULT.json"] = put("RESULT.json",encode(result),1 << 20)
        outputs["OUTPUT_MANIFEST.json"] = put("OUTPUT_MANIFEST.json",encode({"files":outputs}),8192)
        need({p.name for p in OUTPUT.iterdir()} == set(outputs), "exact_output_inventory")
        for name,pin in outputs.items():
            path = OUTPUT / name; before = path.lstat()
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                 before.st_size == pin["bytes"], "final_regular_artifact")
            data = bounded_output(path,pin["bytes"])
            need(stamp(before) == stamp(path.lstat()) and hashlib.sha256(data).hexdigest() == pin["sha256"],
                 "final_full_output_identity")
        print(json.dumps({"passed":result["passed"],"passed_cases":result["passed_cases"],
                          "endpoint_status":result.get("endpoint_status"),
                          "output_IO_complete":OUTPUT_IO,"files":outputs},sort_keys=True),flush=True)
        need(time.monotonic() < final, "post_stdout_deadline")
        return 0 if result["passed"] else 1
    except BaseException as error:
        late = {"schema":"hepta.same-mu.saved-endpoint-finalization-failed.v1",
                "passed":False,"first_error":result.get("first_error") or
                    {"type":type(error).__name__,"message":str(error)},
                "late_error":{"type":type(error).__name__,"message":str(error)},
                "cases":CASES,"source_reads":READ,"output_IO":dict(OUTPUT_IO),
                "actual_work":result["actual_work"],"prior_outputs_preserved":True}
        try:
            put("FINALIZATION_FAILED.json",encode(late),65536)
        except BaseException as save_error:
            late["failure_save_error"] = {"type":type(save_error).__name__,"message":str(save_error)}
        print(json.dumps(late,sort_keys=True),flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
