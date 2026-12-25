"""Sixteen same-mu contract/metric tests; retain the original fourteen-file physical gate."""
import sys, time
START, CPU_START = time.monotonic(), time.process_time()
import ctypes, hashlib, importlib.util, json, os, signal, traceback, unittest
from pathlib import Path
HERE = Path("/home/qian-qi/.cache/ndu-same-mu-training-contract-tests-282018167c22-v1/source_v1")
OUT = HERE.parent / "run_v1"
VENV = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1/venv")
SITE = VENV / "lib/python3.14/site-packages"
NAMES = ["test_01_explicit_ids_and_uniform_population_weight","test_02_nonuniform_context_importance_is_not_self_normalized","test_03_repeated_contexts_scatter_and_absent_vertices","test_04_old_dual_snapshot_cannot_be_replaced_by_current_update","test_05_incorrect_state_order_is_a_preserved_rejection","test_06_same_batch_noisy_argmax_has_wrong_gradient","test_07_projected_dual_cap_does_not_prove_hard_feasibility","test_08_baseline_is_stopped_and_copied","test_09_invalid_inputs_and_partial_arithmetic_are_retained","test_10_probability_reward_and_physical_cost_gradients_keep_their_signs","test_11_same_mu_difference_is_not_difference_of_worst_values","test_12_full_dimensions_keep_outside_subset_objective","test_13_selected_original_moment_and_all_eighteen_gradients_are_unchanged","test_14_complete_nonuniform_leaf_weighting_matches_four_full_metrics","test_15_wrong_token_quality_does_not_determine_pixel_error","test_16_full_snapshot_reuses_tree_and_refuses_insufficient_budgets"]
FILES = {"model.py", "selected_leaf.py", "selected_metrics.py", "full_metrics.py", "same_mu_contract.py",
         "test_same_mu_contract.py", "bootstrap.py", "recovered_runtime.py", "RUNTIME.json", "EPOCH_BINDINGS.json", "run_tests.py"}
EXPECTED_WORK = {"tests":16,"contract_calls":23,"contract_complete":20,"contract_failed":3,"step_work":24,"step_complete":12,"step_failed":12,"projection_units":2,"scalar_units":1,"pixel_units":1,"selected_metric_calls":4,"selected_metric_complete":2,"selected_metric_rejected":2,"old_selected_calls":1,"old_selected_complete":1,"full_metric_calls":3,"full_metric_complete":2,"full_metric_rejected":1,"original_full_reference_calls":1,"original_full_reference_contexts":2,"reverse_calls":12,"rejections":21,"total_work_objects":60,"selected_metric_attempted_mac":2214880,"selected_metric_returned_mac":2214880,"old_selected_attempted_mac":32768,"old_selected_returned_mac":32768,"full_metric_attempted_mac":1939296,"full_metric_returned_mac":1939296,"original_full_reference_mac":1292864,"model_forward_mac":5479808,"model_moment_exp":1930,"synthetic_torch_exp":2,"synthetic_math_exp":2,"new_selected_metric_scalar":87413,"new_full_metric_scalar":105064,"projection_unit_scalar":31,"pixel_unit_scalar":447,"scalar_unit_attempted":7,"scalar_unit_returned":0,"optimizer_updates":0}
record = dict(schema="hepta.same-mu.training-contract-tests.v1", passed=False, first_error=None, cleanup_errors=[],
              testsRun=0, failures=[], errors=[], skipped=[], expectedFailures=[], unexpectedSuccesses=[], started_tests=[],
              runtime_scope="14 critical files only; no 703-file or installed-tree requalification", optimizer_updates=0,
              scientific_scope="synthetic fixed-ID weighting and four-metric graph tests; no training or actual hard-gate acceptance",
              expected_registered_work=EXPECTED_WORK, registered_work=None)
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
def work_snapshot():
    module = sys.modules.get("test_same_mu_contract")
    if module is None: return None
    rows, rejected, reverse, observations = (getattr(module, name, [])
        for name in ("WORK", "REJECTIONS", "REVERSE", "OBSERVATIONS"))
    grouped = {role: [r["work"] for r in rows if r["role"] == role]
        for role in ("contract", "step", "projection_unit", "scalar_unit", "pixel_unit",
                     "selected_metrics", "old_selected", "full_metrics", "original_full_reference")}
    complete = lambda role: sum(w.get("completed", False) for w in grouped[role])
    phase = lambda role, value: sum(w.get("phase") == value for w in grouped[role])
    total = lambda role, field: sum(w[field] for w in grouped[role])
    extra_exp = [r for r in observations if r.get("kind") == "two_leaf_exp"]
    observed = dict(tests=result.testsRun if result is not None else 0,
        contract_calls=len(grouped["contract"]), contract_complete=phase("contract", "complete"),
        contract_failed=phase("contract", "failed"), step_work=len(grouped["step"]),
        step_complete=phase("step", "complete"), step_failed=phase("step", "failed"),
        projection_units=len(grouped["projection_unit"]), scalar_units=len(grouped["scalar_unit"]),
        pixel_units=len(grouped["pixel_unit"]), selected_metric_calls=len(grouped["selected_metrics"]),
        selected_metric_complete=complete("selected_metrics"),
        selected_metric_rejected=len(grouped["selected_metrics"])-complete("selected_metrics"),
        old_selected_calls=len(grouped["old_selected"]), old_selected_complete=complete("old_selected"),
        full_metric_calls=len(grouped["full_metrics"]), full_metric_complete=complete("full_metrics"),
        full_metric_rejected=len(grouped["full_metrics"])-complete("full_metrics"),
        original_full_reference_calls=len(grouped["original_full_reference"]),
        original_full_reference_contexts=total("original_full_reference", "batch"),
        reverse_calls=len(reverse), rejections=len(rejected), total_work_objects=len(rows),
        selected_metric_attempted_mac=total("selected_metrics", "linear_attempted_mac"),
        selected_metric_returned_mac=total("selected_metrics", "linear_returned_mac"),
        old_selected_attempted_mac=total("old_selected", "linear_attempted_mac"),
        old_selected_returned_mac=total("old_selected", "linear_returned_mac"),
        full_metric_attempted_mac=total("full_metrics", "linear_attempted_mac"),
        full_metric_returned_mac=total("full_metrics", "linear_returned_mac"),
        original_full_reference_mac=total("original_full_reference", "returned_mac"),
        model_forward_mac=sum(total(role, "linear_returned_mac") for role in
            ("selected_metrics","old_selected","full_metrics"))+total("original_full_reference","returned_mac"),
        model_moment_exp=sum(total(role, "moment_exp_returned_elements") for role in
            ("selected_metrics","old_selected","full_metrics"))+total("original_full_reference","moment_exp"),
        synthetic_torch_exp=sum(r["torch_returned"] for r in extra_exp),
        synthetic_math_exp=sum(r["math_returned"] for r in extra_exp),
        new_selected_metric_scalar=total("selected_metrics", "metric_scalar_returned"),
        new_full_metric_scalar=total("full_metrics", "metric_scalar_returned"),
        projection_unit_scalar=total("projection_unit", "scalar_returned"),
        pixel_unit_scalar=total("pixel_unit", "metric_scalar_returned"),
        scalar_unit_attempted=total("scalar_unit", "scalar_attempted"),
        scalar_unit_returned=total("scalar_unit", "scalar_returned"), optimizer_updates=0)
    state_work = grouped["contract"] + grouped["step"] + grouped["projection_unit"] + grouped["scalar_unit"]
    state_totals = {field: sum(w[field] for w in state_work) for field in
        ("scalar_attempted", "scalar_returned", "validated_elements", "index_elements",
         "cloned_bytes", "sort_elements")}
    admissible = (all(r["observed"] for r in rejected) and all(r["returned"] for r in reverse)
        and all(w.get("first_error") is not None for role in ("contract","step")
                for w in grouped[role] if w["phase"] == "failed")
        and all(w.get("first_error") is not None for role in ("selected_metrics","full_metrics")
                for w in grouped[role] if not w["completed"])
        and all(w["returned"] for w in grouped["original_full_reference"])
        and all(r["torch_attempted"] == r["torch_returned"] == 2
                and r["math_attempted"] == r["math_returned"] == 2 for r in extra_exp))
    caps = dict(scalar_attempted=6422535, scalar_returned=6422535, validated_elements=3276800,
                index_elements=819200, cloned_bytes=13107200, sort_elements=102400)
    within = all(state_totals[name] <= limit for name, limit in caps.items())
    record["registered_work"] = dict(work=rows, rejections=rejected, reverse_calls=reverse,
        observations=observations, observed=observed, state_totals=state_totals,
        state_caps=caps, caps_satisfied=within, all_expected_checks_complete=admissible and within)
    return observed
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
    f = json.loads(raw_freeze); need(f["schema"] == "hepta.same-mu.training-contract-tests-freeze.v1" and set(f["files"]) == FILES and f["source_root"] == str(HERE), "fixed_source_set"); freeze = f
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
    for name in ("model", "selected_leaf", "selected_metrics", "full_metrics", "same_mu_contract", "test_same_mu_contract"): load(name, raw)
    for name in ("bootstrap", "recovered_runtime", "model", "selected_leaf", "selected_metrics", "full_metrics", "same_mu_contract", "test_same_mu_contract"):
        need(Path(sys.modules[name].__file__) == HERE / (name + ".py"), "local_module_path:" + name)
    for name, module in (("numpy", np), ("torch", torch)): need(Path(module.__file__) == SITE / name / "__init__.py", "package_path:" + name)
    need(torch.get_num_threads() == 2 and torch.get_num_interop_threads() == 1 and rounding() == 0, "numeric_settings")
    record["runtime"] = dict(executable=sys.executable, python=sys.version, prefix=sys.prefix, numpy=np.__version__, torch=torch.__version__,
                            threads=2, interop_threads=1, deterministic=torch.are_deterministic_algorithms_enabled(), FE_TONEAREST=rounding())
    record["module_paths_before"] = paths(); case = sys.modules["test_same_mu_contract"].SameMuTests
    need(unittest.defaultTestLoader.getTestCaseNames(case) == NAMES, "exact_sixteen_test_names")
    unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=Result).run(unittest.TestSuite(case(n) for n in NAMES))
    check(); need(result.testsRun == 16 and result.wasSuccessful() and not result.skipped and not result.expectedFailures
                  and not result.unexpectedSuccesses, "sixteen_actual_tests")
    need(work_snapshot() == EXPECTED_WORK and record["registered_work"]["all_expected_checks_complete"],
         "complete_same_mu_contract_work")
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
    for task in (work_snapshot, lambda: sources("source_after") if freeze is not None else None,
                 lambda: need(read("SOURCE_FREEZE.json", freeze_pin) == raw_freeze, "freeze_after") if freeze_pin is not None else None,
                 lambda: critical("critical_after") if reader is not None and profile is not None else None):
        try: task()
        except BaseException as exc: record["cleanup_errors"].append(failure(exc)); record["passed"] = False
    record["not_started_tests"] = [name for name in NAMES if not any(t.endswith("." + name) for t in record["started_tests"])]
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
