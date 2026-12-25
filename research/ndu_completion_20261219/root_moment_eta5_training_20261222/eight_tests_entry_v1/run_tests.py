"""Exactly eight semantic tests, with the existing fourteen-file physical identity subset."""
import sys, time
START, CPU_START = time.monotonic(), time.process_time()
import ctypes, hashlib, importlib.util, json, os, signal, traceback, unittest
from pathlib import Path
HERE = Path("/home/qian-qi/.cache/ndu-root-moment-eta5-tests-282018167c22-v1/source_v1")
OUT = HERE.parent / "run_v1"
VENV = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1/venv")
SITE = VENV / "lib/python3.14/site-packages"
NAMES = ["test_default_model_values_and_gradients_match_parent","test_explicit_mode_and_moment_admission","test_fixed_cost_contributes_through_probability_gradient","test_probability_parameter_gradient_and_difference","test_reward_parameter_gradient_and_difference","test_root_mode_one_tree_and_independent_leaf_oracle","test_sample_count_weighted_batches_equal_full_moment","test_two_leaf_mean_increases_root_ce_decreases"]
FILES = {"model.py", "train.py", "test_root_moment_eta5.py", "common.py", "parent_model.py",
         "bootstrap.py", "recovered_runtime.py", "RUNTIME.json", "EPOCH_BINDINGS.json", "run_tests.py"}
record = dict(schema="hepta.root-moment-eta5.eight-tests.v1", passed=False, first_error=None, cleanup_errors=[],
              testsRun=0, failures=[], errors=[], skipped=[], expectedFailures=[], unexpectedSuccesses=[], started_tests=[],
              runtime_scope="14 critical files only; no 703-file or installed-tree requalification", optimizer_updates=0)
reader = result = profile = freeze = freeze_pin = None
record["source_IO"] = dict(read_calls=0, returned_bytes=0)
def need(ok, message):
    if not ok: raise ValueError(message)
def check(limit=150):
    if time.monotonic() - START >= limit: raise TimeoutError("absolute_deadline_" + str(limit))
class WorkDeadline(KeyboardInterrupt): pass
def alarm(signum, frame): raise WorkDeadline("absolute_work_deadline_150")
def failure(exc): return dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
def read(name, pin):
    need(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 65536, "source_byte_cap")
    with (HERE / name).open("rb") as stream: raw = stream.read(pin["bytes"] + 1)
    record["source_IO"]["read_calls"] += 1; record["source_IO"]["returned_bytes"] += len(raw)
    need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "source_identity:" + name)
    return raw
def sources(phase):
    record[phase] = {}; values = {}
    for name, pin in freeze["files"].items():
        check(170 if phase.endswith("after") else 150); values[name] = read(name, pin); record[phase][name] = pin
    return values
def load(name, raw):
    need(name not in sys.modules, "first_local_module:" + name)
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py")); module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module; exec(compile(raw[name + ".py"], str(HERE / (name + ".py")), "exec"), module.__dict__)
    return module
def critical(phase):
    record[phase] = {}
    for name, row in profile["files"].items():
        check(170 if phase.endswith("after") else 150); record[phase][name] = recovered.bound_row(reader, row)
def paths():
    return {n: v for n, m in sorted(sys.modules.items()) if isinstance(v := getattr(m, "__dict__", {}).get("__file__"), str)}
class Result(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        global result
        super().__init__(*args, **kwargs); result = self
    def startTest(self, test):
        check(); record["started_tests"].append(test.id()); super().startTest(test)
owned = False
signal.signal(signal.SIGALRM, alarm); signal.setitimer(signal.ITIMER_REAL, max(.001, 150 - (time.monotonic() - START)))
try:
    need(len(sys.argv) == 2 and Path(__file__).absolute() == HERE / "run_tests.py", "fixed_entry")
    OUT.mkdir(); owned = True
    need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1, "startup_flags")
    with (HERE / "SOURCE_FREEZE.json").open("rb") as stream: raw_freeze = stream.read(65537)
    record["source_IO"]["read_calls"] += 1; record["source_IO"]["returned_bytes"] += len(raw_freeze)
    need(len(raw_freeze) <= 65536 and hashlib.sha256(raw_freeze).hexdigest() == sys.argv[1], "freeze_sha")
    f = json.loads(raw_freeze); need(f["schema"] == "hepta.root-moment-eta5.eight-tests.freeze.v1" and set(f["files"]) == FILES and f["source_root"] == str(HERE), "fixed_source_set"); freeze = f
    freeze_pin = dict(bytes=len(raw_freeze), sha256=sys.argv[1]); record["source_freeze"] = freeze_pin
    need(set(p.name for p in HERE.iterdir()) == FILES | {"SOURCE_FREEZE.json"} and all(p.is_file() and not p.is_symlink() for p in HERE.iterdir()), "exact_source_inventory")
    raw = sources("source_before"); sys.path[:] = [str(HERE), str(SITE), "/usr/lib/python314.zip", "/usr/lib/python3.14", "/usr/lib/python3.14/lib-dynload"]
    load("bootstrap", raw); recovered = load("recovered_runtime", raw); reader = recovered.Reader()
    p = json.loads(raw["RUNTIME.json"]); epoch = json.loads(raw["EPOCH_BINDINGS.json"])
    need(p["schema"] == "hepta.e96.new-physical-runtime-epoch.v1" and len(p["files"]) == 14, "fixed_critical_profile")
    need(sys.executable == p["executable"] == str(VENV / "bin/python") and sys.prefix == sys.exec_prefix == str(VENV)
         and sys.version == p["python_version"] and sys.byteorder == "little", "same_physical_interpreter"); profile = p
    critical("critical_before"); record["epoch_provenance"] = epoch; record["source_freeze_sha256"] = sys.argv[1]
    rounding = ctypes.CDLL(None).fegetround; rounding.argtypes = []; rounding.restype = ctypes.c_int
    need(rounding() == 0, "FE_TONEAREST_before_import")
    import numpy as np, torch
    need(np.__version__ == p["package_versions"]["numpy"] and torch.__version__ == p["package_versions"]["torch"]
         and torch.version.cuda is None and torch.version.hip is None, "fixed_CPU_versions")
    torch.set_num_threads(2); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
    for name in ("model", "common", "parent_model", "train", "test_root_moment_eta5"): load(name, raw)
    for name in ("bootstrap", "recovered_runtime", "model", "common", "parent_model", "train", "test_root_moment_eta5"):
        need(Path(sys.modules[name].__file__) == HERE / (name + ".py"), "local_module_path:" + name)
    for name, module in (("numpy", np), ("torch", torch)): need(Path(module.__file__) == SITE / name / "__init__.py", "package_path:" + name)
    need(torch.get_num_threads() == 2 and torch.get_num_interop_threads() == 1 and rounding() == 0, "numeric_settings")
    record["runtime"] = dict(executable=sys.executable, python=sys.version, prefix=sys.prefix, numpy=np.__version__, torch=torch.__version__,
                            threads=2, interop_threads=1, deterministic=torch.are_deterministic_algorithms_enabled(), FE_TONEAREST=rounding())
    record["module_paths_before"] = paths(); case = sys.modules["test_root_moment_eta5"].RootMomentEta5Tests
    need(unittest.defaultTestLoader.getTestCaseNames(case) == NAMES, "exact_eight_test_names")
    unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=Result).run(unittest.TestSuite(case(n) for n in NAMES))
    check(); need(result.testsRun == 8 and result.wasSuccessful() and not result.skipped and not result.expectedFailures
                  and not result.unexpectedSuccesses, "eight_actual_tests")
    record["numeric_after"] = dict(FE_TONEAREST=rounding(), threads=torch.get_num_threads(), interop_threads=torch.get_num_interop_threads())
    need(record["numeric_after"] == dict(FE_TONEAREST=0, threads=2, interop_threads=1), "numeric_settings_after")
    record["passed"] = True
except BaseException as exc: record["first_error"] = failure(exc)
finally:
    signal.setitimer(signal.ITIMER_REAL, 0)
    if result is not None:
        record.update(testsRun=result.testsRun, failures=[(str(t), e) for t, e in result.failures], errors=[(str(t), e) for t, e in result.errors],
                      skipped=[(str(t), e) for t, e in result.skipped], expectedFailures=[(str(t), e) for t, e in result.expectedFailures],
                      unexpectedSuccesses=[str(t) for t in result.unexpectedSuccesses], unittest_success=result.wasSuccessful())
    for task in (lambda: sources("source_after") if freeze is not None else None,
                 lambda: need(read("SOURCE_FREEZE.json", freeze_pin) == raw_freeze, "freeze_after") if freeze_pin is not None else None,
                 lambda: critical("critical_after") if reader is not None and profile is not None else None):
        try: task()
        except BaseException as exc: record["cleanup_errors"].append(failure(exc)); record["passed"] = False
    record["module_paths_after"] = paths(); record["critical_IO"] = reader.obs if reader is not None else None
    record["elapsed_seconds"] = time.monotonic() - START; record["cpu_seconds"] = time.process_time() - CPU_START
try:
    need(owned, "owned_output")
    if time.monotonic() - START >= 170: record["cleanup_errors"].append(dict(type="TimeoutError", message="final_170"))
    record["passed"] = record["passed"] and record["first_error"] is None and not record["cleanup_errors"]
    raw = (json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode(); need(len(raw) <= 4 << 20, "result_4MiB")
    with (OUT / "RESULT.json").open("xb") as stream: stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    with (OUT / "RESULT.json").open("rb") as stream: need(stream.read(len(raw) + 1) == raw, "whole_result_readback")
    manifest = {"RESULT.json": dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())}
    with (OUT / "MANIFEST.json").open("x") as stream: json.dump(manifest, stream, sort_keys=True); stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
    need(set(p.name for p in OUT.iterdir()) == {"RESULT.json", "MANIFEST.json"}, "complete_output_inventory")
    print(json.dumps(dict(passed=record["passed"], testsRun=record["testsRun"], result=manifest["RESULT.json"])), flush=True); check(170)
except BaseException:
    traceback.print_exc(); raise SystemExit(1)
raise SystemExit(0 if record["passed"] else 1)
