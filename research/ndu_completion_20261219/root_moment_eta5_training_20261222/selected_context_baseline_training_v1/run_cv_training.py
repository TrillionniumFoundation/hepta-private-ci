"""Two fixed 1103 CV fits, n=1 then n=2; all historical controls remain immutable."""
import argparse, ctypes, hashlib, json, os, stat, sys, time, traceback
from pathlib import Path
from types import SimpleNamespace
PROFILE_PIN = {"bytes":10280,"sha256":"af37c5c36b0c2c5da3084e83a22247aca9c591f2a41b5fef70637b9592a63a27"}
MODES = ("cv_n1", "cv_n2")
IO = dict(file_checks=0, reads_attempted=0, reads_returned=0, reserved_bytes=0, returned_bytes=0, observations=[])

def need(ok, why):
    if not ok: raise ValueError(why)

def checked(path, expected):
    event = dict(path=str(path), expected=expected, observed=None, stable=None, error=None)
    IO["file_checks"] += 1; IO["observations"].append(event)
    try:
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and type(expected["bytes"]) is int and 0 <= expected["bytes"] <= 16777216 and before.st_size == expected["bytes"], "regular_bounded_input")
        IO["reads_attempted"] += 1; IO["reserved_bytes"] += expected["bytes"] + 1
        need(IO["reads_attempted"] <= 64 and IO["reserved_bytes"] <= 32 << 20, "named_input_IO_cap")
        with path.open("rb") as stream:
            raw = stream.read(expected["bytes"] + 1)
            IO["reads_returned"] += 1; IO["returned_bytes"] += len(raw)
            event["observed"] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        after = path.lstat()
        event["stable"] = tuple(getattr(before, k) for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")) == tuple(getattr(after, k) for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"))
        need(event["stable"], "stable_input")
        need(event["observed"] == expected, "exact_input_bytes")
        return raw
    except BaseException as error:
        event["error"] = dict(type=type(error).__name__, message=str(error)[:1000]); raise

def save(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    need(len(raw) <= 4 << 20, "training_result_4MiB")
    with path.open("xb") as stream: need(stream.write(raw) == len(raw), "complete_result_write"); stream.flush(); os.fsync(stream.fileno())
    need(path.read_bytes() == raw, "complete_result_readback")

def main():
    started = time.monotonic(); parser = argparse.ArgumentParser(__doc__)
    for name in ("inputs", "cohort", "authorization"): parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--authorization-sha256", required=True); args = parser.parse_args(); here = Path(__file__).resolve().parent
    need(args.authorization.stat().st_size <= 65536, "authorization_size")
    auth = json.loads(checked(args.authorization, {"bytes": args.authorization.stat().st_size, "sha256": args.authorization_sha256}))
    profile = json.loads(checked(here/"CV_PROFILE.json", PROFILE_PIN)); f = auth["fixture"]; q = profile["qualification"]
    need(auth["schema"] == "hepta.selected-context-baseline.training-authorization.v1" and auth["profile"] == profile["profile"], "fixed_profile")
    need(f["source_manifest_sha256"] == q["source_manifest_sha256"] and f["freeze_sha256"] == q["freeze_sha256"]
         and f["tests_passed"] == 10 and f["result_path"] == q["result_path"], "actual_ten_test_identity")
    h = f["actual_H"]
    need(type(h) is dict and set(h) == {"job_id", "request_digest", "exit_code", "complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof"}
         and type(h["exit_code"]) is int and h["exit_code"] == 0 and type(h["job_id"]) is str and bool(h["job_id"])
         and type(h["request_digest"]) is str and len(h["request_digest"]) == 64
         and all(c in "0123456789abcdef" for c in h["request_digest"])
         and all(h[k] is True for k in ("complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof")),
         "Root_attested_actual_ten_H")
    need(type(f["result"]) is dict and set(f["result"]) == {"bytes", "sha256"}
         and type(f["result"]["bytes"]) is int and 0 < f["result"]["bytes"] <= 4 << 20,
         "bounded_actual_ten_result")
    need(profile["modes"] == [{"name": "cv_n1", "samples": [1]*5}, {"name": "cv_n2", "samples": [2]*5}],
         "fixed_two_arm_order")
    need(auth["runtime"]["preflight_complete"] is True and auth["work_seconds"] == profile["execution"]["work_seconds"] == 7200
         and type(auth["work_seconds"]) is int and auth["automatic_retry"] is False, "actual_runtime_and_fixed_deadline")
    need(str(here) == profile["source_root"] and str(args.inputs) == auth["input_directory"]
         and str(args.cohort) == auth["cohort_path"] and auth["output"] == profile["output"], "fixed_paths")
    need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1, "isolated_startup_flags")
    local = ("model.py", "train.py", "common.py", "selected_leaf.py", "selected_context_baseline.py", "training_shape.py",
             "cv_baseline.py", "cv_train.py", "bootstrap.py", "recovered_runtime.py", "RUNTIME.json", "EPOCH_BINDINGS.json",
             "REFERENCE_PAIR.json", "REFERENCE_SELECTED.json")
    paths = {n: here/n for n in local}
    paths.update({"input/"+n: args.inputs/n for n in ("train.npz", "generator_1103.npz", "actor_1103.npz")}); paths["cohort"] = args.cohort
    expected = dict(profile["fixed_files"]); need(set(paths) == set(expected), "complete_fixed_input_set")
    paths["entry"] = Path(__file__).resolve(); expected["entry"] = auth["entry"]
    paths["CV_PROFILE.json"] = here/"CV_PROFILE.json"; expected["CV_PROFILE.json"] = PROFILE_PIN
    paths["authorization"] = args.authorization; expected["authorization"] = {"bytes": args.authorization.stat().st_size, "sha256": args.authorization_sha256}
    paths["fixture_result"] = Path(f["result_path"]); expected["fixture_result"] = f["result"]
    need(all(p.is_absolute() for p in paths.values()), "absolute_fixed_paths")
    output = Path(profile["output"]); output.mkdir(parents=True, exist_ok=False)
    record = dict(schema="hepta.selected-context-baseline.two-fit-result.v1", profile=profile, authorization_sha256=args.authorization_sha256,
        fixture=f, attempted=[], completed=[], runs={}, fit_work={}, first_error=None, final_errors=[], source_IO=IO,
        runtime_scope="same fourteen critical files before/after plus original three primary files; no 703-file or installed-tree requalification",
        physical_qplus_evaluation="not_run", new_certified_CE="not_run", runtime_gate_IO=None)
    runtime_files = {}; reader = recovered = critical_profile = None; rounding = None
    def critical(phase, limit):
        record[phase] = {}
        for name, row in critical_profile["files"].items():
            need(time.monotonic() < started + limit, "runtime_gate_deadline")
            record[phase][name] = recovered.bound_row(reader, row)
    def observe_api(phase, work):
        need(phase in ("before", "after") and not work["api"][phase], "one_API_observation_per_phase")
        for name in ("model.py", "selected_leaf.py", "selected_context_baseline.py"):
            need(time.monotonic() < started + (7200 if phase == "before" else 7260), "API_observation_deadline")
            index = len(IO["observations"])
            try: checked(paths[name], expected[name])
            finally:
                if len(IO["observations"]) > index: work["api"][phase][name] = IO["observations"][index]
        if phase == "after":
            need(set(work["api"]["before"]) == set(work["api"]["after"])
                 and all(work["api"]["before"][n]["observed"] == work["api"]["after"][n]["observed"]
                         and work["api"]["before"][n]["error"] is None for n in work["api"]["after"]),
                 "actual_API_bytes_unchanged")
    try:
        before = {name: checked(path, expected[name]) for name, path in paths.items()}
        record["source_inputs_before_passed"] = True
        test_result = json.loads(before["fixture_result"])
        need(test_result["schema"] == q["result_schema"] and test_result["passed"] is True
             and test_result["testsRun"] == 10 and test_result["first_error"] is None
             and all(test_result[k] == [] for k in ("cleanup_errors", "failures", "errors", "skipped", "expectedFailures", "unexpectedSuccesses"))
             and test_result["source_freeze_sha256"] == q["freeze_sha256"], "actual_ten_complete_result")
        need([n.rsplit(".", 1)[-1] for n in test_result["started_tests"]] == q["expected_names"], "exact_ten_names")
        need(test_result["registered_work"]["observed"] == q["expected_registered_work"]
             and test_result["registered_work"]["all_expected_checks_complete"] is True, "actual_ten_work_complete")
        for name in ("model.py", "selected_leaf.py", "selected_context_baseline.py", "bootstrap.py", "recovered_runtime.py", "RUNTIME.json", "EPOCH_BINDINGS.json"):
            need(test_result["source_before"][name] == test_result["source_after"][name] == expected[name], "same_tested_dependency:" + name)
        critical_profile = json.loads(before["RUNTIME.json"]); epoch = json.loads(before["EPOCH_BINDINGS.json"])
        need(critical_profile["schema"] == "hepta.e96.new-physical-runtime-epoch.v1" and len(critical_profile["files"]) == 14, "fixed_fourteen_runtime_profile")
        venv = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1/venv"); site = venv/"lib/python3.14/site-packages"
        sys.path[:] = [str(here), str(site), "/usr/lib/python314.zip", "/usr/lib/python3.14", "/usr/lib/python3.14/lib-dynload"]
        import recovered_runtime as recovered
        reader = recovered.Reader()
        need(sys.executable == critical_profile["executable"] == str(venv/"bin/python") and sys.prefix == sys.exec_prefix == str(venv)
             and sys.version == critical_profile["python_version"] and sys.byteorder == "little", "same_physical_interpreter")
        critical("critical_before", 7200); record["epoch_provenance"] = epoch
        rounding = ctypes.CDLL(None).fegetround; rounding.argtypes = []; rounding.restype = ctypes.c_int
        need(rounding() == 0, "FE_TONEAREST_before_import")
        import numpy as np
        import torch
        from common import PLAN, read_training, arrays, npz
        from cv_train import fit_cv, new_fit_work, BATCH_SHA256, INITIAL_PARAMETERS
        import model
        names = ("bootstrap", "recovered_runtime", "model", "train", "common", "selected_leaf", "selected_context_baseline", "training_shape", "cv_baseline", "cv_train")
        need(all(Path(sys.modules[n].__file__).resolve() == here/(n+".py") for n in names), "actual_source_module_paths")
        rt = auth["runtime"]
        need(PLAN == profile["original_plan"] and sys.version_info[:3] == (3, 14, 4) and np.__version__ == "2.3.5"
             and torch.__version__ == "2.14.0+cpu" and torch.version.cuda is None and torch.version.hip is None, "original_plan_and_cpu_versions")
        need(str(Path(sys.prefix).resolve()) == rt["prefix"] and str(Path(sys.executable).resolve()) == rt["executable"]
             and all(Path(p).resolve().is_relative_to(Path(rt["prefix"])) for p in (np.__file__, torch.__file__)), "isolated_runtime_paths")
        runtime_files = {Path(p): v for p, v in rt["primary_files"].items()}
        need(set(runtime_files) == {Path(p).resolve() for p in (sys.executable, np.__file__, torch.__file__)}, "three_runtime_primary_roles")
        for path, value in runtime_files.items(): checked(path, value)
        torch.set_num_threads(2); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
        need(torch.get_default_device().type == "cpu" and rounding() == 0, "cpu_default_and_RNE")
        control = json.loads(before["REFERENCE_PAIR.json"])
        need(control["passed"] is True and control["first_error"] is None and control["final_errors"] == []
             and control["batch_sha256"] == BATCH_SHA256 == profile["execution"]["batch_sha256"]
             and control["completed"] == ["mean_utility", "root_moment_eta5"]
             and all(control["runs"][m]["completed_updates"] == 600 and control["runs"][m]["parameter_before"] == INITIAL_PARAMETERS
                     for m in control["completed"]), "actual_full_tree_control_identity")
        raw_control = json.loads(before["REFERENCE_SELECTED.json"])
        need(raw_control["schema"] == "hepta.selected-leaf.fixed-fit.root-actual-review.v1"
             and raw_control["first_error"] is None and raw_control["final_errors"] == []
             and raw_control["source_runtime"]["same_original_batch_SHA"] == BATCH_SHA256
             and raw_control["source_runtime"]["initial18_parameter_SHA_equal_to_both_controls"] is True
             and raw_control["work"]["updates"] == 600, "published_raw_selected_control_review")
        record["historical_comparators"] = dict(pair_pin=expected["REFERENCE_PAIR.json"],
            selected_root_review_pin=expected["REFERENCE_SELECTED.json"], repeated=False)
        data = read_training(args.inputs); cohort = arrays(args.cohort)
        need(set(cohort) == set(data) and all(cohort[n].dtype == data[n].dtype and np.array_equal(cohort[n], data[n][:512]) for n in data), "saved_training_prefix_512")
        batches = np.random.default_rng(1201103).integers(1078, size=(600, 64))
        need(hashlib.sha256(batches.tobytes()).hexdigest() == BATCH_SHA256, "exact_actual_control_batches")
        npz(output/"1103_batches.npz", dict(indices=batches, train_ids=data["id"]))
        record.update(batch_sha256=BATCH_SHA256, runtime=rt, same_control_batch_bytes=True)
        for mode, count in zip(MODES, (1, 2)):
            need(time.monotonic() < started + 7200, "before_fixed_fit_deadline")
            work = new_fit_work(); record["fit_work"][mode] = work
            base = output/mode; base.mkdir(); record["attempted"].append(mode)
            record["runs"][mode] = fit_cv(SimpleNamespace(inputs=args.inputs, output=base), 1103, "joint",
                data, batches, started + 7200, work=work, sample_count=count, api_observer=observe_api)
            record["completed"].append(mode)
        need(record["fit_work"]["cv_n1"]["baseline"]["before"] == record["fit_work"]["cv_n2"]["baseline"]["before"],
             "same_paid_initial_baseline_values_and_IDs")
        need(hashlib.sha256(batches.tobytes()).hexdigest() == BATCH_SHA256, "shared_batch_unchanged")
        need(torch.get_num_threads() == 2 and torch.get_num_interop_threads() == 1 and torch.are_deterministic_algorithms_enabled()
             and rounding() == 0, "numeric_settings_after")
    except BaseException: record["first_error"] = traceback.format_exc()
    for final in (
        lambda: [checked(path, expected[name]) for name, path in paths.items()],
        lambda: [checked(path, value) for path, value in runtime_files.items()],
        lambda: critical("critical_after", 7260) if reader is not None and critical_profile is not None else None):
        try: final()
        except BaseException: record["final_errors"].append(traceback.format_exc())
    record["source_inputs_runtime_after_passed"] = not record["final_errors"] and reader is not None and "critical_after" in record
    record["runtime_gate_IO"] = reader.obs if reader is not None else None
    if time.monotonic() >= started + 7260: record["final_errors"].append("final_deadline_7260")
    record.update(passed=record["first_error"] is None and not record["final_errors"] and record["completed"] == list(MODES),
        not_started=[name for name in MODES if name not in record["attempted"]], completed_updates_closed_fits=sum(r["completed_updates"] for r in record["runs"].values()),
        update_count_scope="closed fit plus complete caller-retained partial fit_work and original journals",
        partial_fit_logs_retained=True, elapsed_seconds=time.monotonic()-started)
    record["exit_code"] = 0 if record["passed"] else 1
    try: save(output/"CV_TRAINING_RESULT.json", record)
    except BaseException:
        print(json.dumps(dict(passed=False, first_error=record["first_error"], final_errors=record["final_errors"], fit_work=record["fit_work"], result_save_error=traceback.format_exc())), flush=True); return 1
    print(json.dumps(dict(passed=record["passed"], completed=record["completed"], fit_work=record["fit_work"])), flush=True)
    need(time.monotonic() < started + 7260, "post_stdout_final_deadline")
    return 0 if record["passed"] else 1

if __name__ == "__main__": raise SystemExit(main())
