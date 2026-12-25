"""One fixed 1103 selected-leaf fit; existing control results are immutable inputs."""
import argparse, ctypes, hashlib, json, os, stat, sys, time, traceback
from pathlib import Path
from types import SimpleNamespace
PROFILE_PIN = {"bytes":8166,"sha256":"20dac9788eecddea2c92d9e92d5a847575331467bd2b257bfa89ea8c21eb6b33"}
MODE = "selected_leaf_root_moment_eta5"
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
    profile = json.loads(checked(here/"SELECTED_PROFILE.json", PROFILE_PIN)); f = auth["fixture"]; q = profile["qualification"]
    need(auth["schema"] == "hepta.selected-leaf.training-authorization.v1" and auth["profile"] == profile["profile"], "fixed_profile")
    need(f["source_manifest_sha256"] == q["source_manifest_sha256"] and f["entry_source_manifest_sha256"] == q["entry_source_manifest_sha256"]
         and f["freeze_sha256"] == q["freeze_sha256"] and f["actual_H"] == q["actual_H"] and f["tests_passed"] == 12, "actual_twelve_test_identity")
    need(auth["runtime"]["preflight_complete"] is True and auth["work_seconds"] == profile["execution"]["work_seconds"] == 7200
         and type(auth["work_seconds"]) is int and auth["automatic_retry"] is False, "actual_runtime_and_fixed_deadline")
    need(str(here) == profile["source_root"] and str(args.inputs) == auth["input_directory"]
         and str(args.cohort) == auth["cohort_path"] and auth["output"] == profile["output"], "fixed_paths")
    need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1, "isolated_startup_flags")
    local = ("model.py", "train.py", "common.py", "selected_leaf.py", "training_shape.py", "selected_train_checked.py",
             "bootstrap.py", "recovered_runtime.py", "RUNTIME.json", "EPOCH_BINDINGS.json", "REFERENCE_PAIR.json")
    paths = {n: here/n for n in local}
    paths.update({"input/"+n: args.inputs/n for n in ("train.npz", "generator_1103.npz", "actor_1103.npz")}); paths["cohort"] = args.cohort
    expected = dict(profile["fixed_files"]); need(set(paths) == set(expected), "complete_fixed_input_set")
    paths["entry"] = Path(__file__).resolve(); expected["entry"] = auth["entry"]
    paths["SELECTED_PROFILE.json"] = here/"SELECTED_PROFILE.json"; expected["SELECTED_PROFILE.json"] = PROFILE_PIN
    paths["authorization"] = args.authorization; expected["authorization"] = {"bytes": args.authorization.stat().st_size, "sha256": args.authorization_sha256}
    paths["fixture_result"] = Path(f["result_path"]); expected["fixture_result"] = q["result"]
    need(all(p.is_absolute() for p in paths.values()), "absolute_fixed_paths")
    output = Path(profile["output"]); output.mkdir(parents=True, exist_ok=False)
    record = dict(schema="hepta.selected-leaf.fixed-training-result.v1", profile=profile, authorization_sha256=args.authorization_sha256,
        fixture=f, attempted=[], completed=[], runs={}, fit_work=None, first_error=None, final_errors=[], source_IO=IO,
        runtime_scope="same fourteen critical files before/after plus original three primary files; no 703-file or installed-tree requalification",
        physical_qplus_evaluation="not_run", new_certified_CE="not_run", runtime_gate_IO=None)
    runtime_files = {}; reader = recovered = critical_profile = None; rounding = None
    def critical(phase, limit):
        record[phase] = {}
        for name, row in critical_profile["files"].items():
            need(time.monotonic() < started + limit, "runtime_gate_deadline")
            record[phase][name] = recovered.bound_row(reader, row)
    try:
        before = {name: checked(path, expected[name]) for name, path in paths.items()}
        record["source_inputs_before_passed"] = True
        test_result = json.loads(before["fixture_result"])
        need(test_result["schema"] == "hepta.selected-leaf.twelve-tests.v1" and test_result["passed"] is True
             and test_result["testsRun"] == 12 and test_result["first_error"] is None
             and all(test_result[k] == [] for k in ("cleanup_errors", "failures", "errors", "skipped", "expectedFailures", "unexpectedSuccesses"))
             and test_result["source_freeze_sha256"] == q["freeze_sha256"], "actual_twelve_complete_result")
        need([n.rsplit(".", 1)[-1] for n in test_result["started_tests"]] == q["expected_names"], "exact_twelve_names")
        for name in ("model.py", "selected_leaf.py", "bootstrap.py", "recovered_runtime.py", "RUNTIME.json", "EPOCH_BINDINGS.json"):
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
        from selected_train_checked import fit_selected, new_fit_work, BATCH_SHA256, INITIAL_PARAMETERS
        import model
        names = ("bootstrap", "recovered_runtime", "model", "train", "common", "selected_leaf", "training_shape", "selected_train_checked")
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
        data = read_training(args.inputs); cohort = arrays(args.cohort)
        need(set(cohort) == set(data) and all(cohort[n].dtype == data[n].dtype and np.array_equal(cohort[n], data[n][:512]) for n in data), "saved_training_prefix_512")
        batches = np.random.default_rng(1201103).integers(1078, size=(600, 64))
        need(hashlib.sha256(batches.tobytes()).hexdigest() == BATCH_SHA256, "exact_actual_control_batches")
        npz(output/"1103_batches.npz", dict(indices=batches, train_ids=data["id"]))
        record.update(batch_sha256=BATCH_SHA256, runtime=rt, same_control_batch_bytes=True)
        work = new_fit_work(); record["fit_work"] = work
        base = output/MODE; base.mkdir(); record["attempted"].append(MODE)
        record["runs"][MODE] = fit_selected(SimpleNamespace(inputs=args.inputs, output=base), 1103, "joint", data, batches, started + 7200, work=work)
        record["completed"].append(MODE)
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
    record.update(passed=record["first_error"] is None and not record["final_errors"] and record["completed"] == [MODE],
        not_started=[] if record["attempted"] else [MODE], completed_updates_closed_fits=sum(r["completed_updates"] for r in record["runs"].values()),
        update_count_scope="closed fit plus complete caller-retained partial fit_work and original journals",
        partial_fit_logs_retained=True, elapsed_seconds=time.monotonic()-started)
    record["exit_code"] = 0 if record["passed"] else 1
    try: save(output/"SELECTED_TRAINING_RESULT.json", record)
    except BaseException:
        print(json.dumps(dict(passed=False, first_error=record["first_error"], final_errors=record["final_errors"], fit_work=record["fit_work"], result_save_error=traceback.format_exc())), flush=True); return 1
    print(json.dumps(dict(passed=record["passed"], completed=record["completed"], fit_work=record["fit_work"])), flush=True)
    need(time.monotonic() < started + 7260, "post_stdout_final_deadline")
    return 0 if record["passed"] else 1

if __name__ == "__main__": raise SystemExit(main())
