"""Fixed seed 1103, two fresh joint fits; Root supplies actual runtime/fixture authorization."""
import argparse, hashlib, json, os, stat, sys, time, traceback
from pathlib import Path
from types import SimpleNamespace
PROFILE_PIN = {"bytes":3431,"sha256":"c743e1784e909f54123a79ae6a38d203754fbaf8c43d0fa40b48b2fd73cbb2dc"}
MODES = ("mean_utility", "root_moment_eta5")

def need(ok, why):
    if not ok: raise ValueError(why)

def checked(path, expected):
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and type(expected["bytes"]) is int and 0 <= expected["bytes"] <= 16777216 and before.st_size == expected["bytes"], "regular_bounded_input")
    with path.open("rb") as stream: raw = stream.read(expected["bytes"] + 1)
    after = path.lstat()
    need(tuple(getattr(before, k) for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")) ==
         tuple(getattr(after, k) for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")), "stable_input")
    need({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} == expected, "exact_input_bytes")
    return raw

def save(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream: need(stream.write(raw) == len(raw), "complete_result_write"); stream.flush(); os.fsync(stream.fileno())
    need(path.read_bytes() == raw, "complete_result_readback")

def main():
    started = time.monotonic(); parser = argparse.ArgumentParser(__doc__)
    for name in ("inputs", "cohort", "authorization"): parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--authorization-sha256", required=True); args = parser.parse_args(); here = Path(__file__).resolve().parent
    need(args.authorization.stat().st_size <= 65536, "authorization_size")
    auth = json.loads(checked(args.authorization, {"bytes": args.authorization.stat().st_size, "sha256": args.authorization_sha256}))
    profile = json.loads(checked(here/"PAIR_PROFILE.json", PROFILE_PIN)); f = auth["fixture"]
    need(auth["schema"] == "hepta.root-moment-pair.authorization.v1" and auth["profile"] == profile["profile"], "fixed_profile")
    need(f["source_manifest_sha256"] == profile["fixture_source_manifest_sha256"] and f["tests_passed"] == 8
         and type(f["actual_exit_code"]) is int and f["actual_exit_code"] == 0
         and all(f[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed", "stdout_eof", "stderr_eof")), "actual_eight_tests")
    need(auth["runtime"]["preflight_complete"] is True and type(auth["work_seconds"]) is int and 0 < auth["work_seconds"] <= 7200, "actual_runtime_and_deadline")
    paths = {n: here/n for n in ("model.py", "train.py", "common.py")}
    paths.update({"input/"+n: args.inputs/n for n in ("train.npz", "generator_1103.npz", "actor_1103.npz")}); paths["cohort"] = args.cohort
    expected = dict(profile["fixed_files"]); paths["entry"] = Path(__file__).resolve(); expected["entry"] = auth["entry"]
    paths["PAIR_PROFILE.json"] = here/"PAIR_PROFILE.json"; expected["PAIR_PROFILE.json"] = PROFILE_PIN
    paths["authorization"] = args.authorization; expected["authorization"] = {"bytes": args.authorization.stat().st_size, "sha256": args.authorization_sha256}
    need(all(p.is_absolute() for p in paths.values()), "absolute_fixed_paths")
    output = Path(profile["output"]); output.mkdir(parents=True, exist_ok=False)
    record = dict(profile=profile, authorization_sha256=args.authorization_sha256, fixture=f, attempted=[], completed=[], runs={}, first_error=None, final_errors=[], physical_qplus_evaluation="not_run")
    runtime_files = {}
    try:
        for name, path in paths.items(): checked(path, expected[name])
        record["source_inputs_before_passed"] = True
        import numpy as np
        import torch
        from common import PLAN, read_training, arrays, npz
        from train import fit
        import model
        need(all(Path(sys.modules[n].__file__).resolve() == here/(n+".py") for n in ("model", "train", "common")), "actual_source_module_paths")
        rt = auth["runtime"]
        need(PLAN == profile["original_plan"] and sys.version_info[:3] == (3, 14, 4) and np.__version__ == "2.3.5"
             and torch.__version__ == "2.14.0+cpu" and torch.version.cuda is None and torch.version.hip is None, "original_plan_and_cpu_versions")
        need(str(Path(sys.prefix).resolve()) == rt["prefix"] and str(Path(sys.executable).resolve()) == rt["executable"]
             and all(Path(p).resolve().is_relative_to(Path(rt["prefix"])) for p in (np.__file__, torch.__file__)), "isolated_runtime_paths")
        runtime_files = {Path(p): v for p, v in rt["primary_files"].items()}
        need(set(runtime_files) == {Path(p).resolve() for p in (sys.executable, np.__file__, torch.__file__)}, "three_runtime_primary_roles")
        for path, value in runtime_files.items(): checked(path, value)
        torch.set_num_threads(2); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
        need(torch.get_default_device().type == "cpu", "cpu_default")
        data = read_training(args.inputs); cohort = arrays(args.cohort)
        need(set(cohort) == set(data) and all(cohort[n].dtype == data[n].dtype and np.array_equal(cohort[n], data[n][:512]) for n in data), "saved_training_prefix_512")
        batches = np.random.default_rng(1201103).integers(1078, size=(600, 64))
        npz(output/"1103_batches.npz", dict(indices=batches, train_ids=data["id"]))
        record.update(batch_sha256=hashlib.sha256(batches.tobytes()).hexdigest(), runtime=rt, fixture=f, shared_batch_table=True)
        for mode in MODES:
            base = output/mode; base.mkdir(); record["attempted"].append(mode)
            record["runs"][mode] = fit(SimpleNamespace(inputs=args.inputs, output=base), 1103, "joint", data, batches, started + auth["work_seconds"], objective_mode=mode)
            record["completed"].append(mode)
            need(hashlib.sha256(batches.tobytes()).hexdigest() == record["batch_sha256"], "shared_batch_unchanged")
        need(record["runs"][MODES[0]]["parameter_before"] == record["runs"][MODES[1]]["parameter_before"], "identical_initial_parameters")
    except BaseException: record["first_error"] = traceback.format_exc()
    try:
        for name, path in paths.items(): checked(path, expected[name])
        for path, value in runtime_files.items(): checked(path, value)
        record["source_inputs_runtime_after_passed"] = True
    except BaseException: record["final_errors"].append(traceback.format_exc())
    record.update(passed=record["first_error"] is None and not record["final_errors"], not_started=[m for m in MODES if m not in record["attempted"]],
                  completed_updates_closed_fits=sum(r["completed_updates"] for r in record["runs"].values()), update_count_scope="only closed fits; partial progress remains in the failed fit journals", partial_fit_logs_retained=True, elapsed_seconds=time.monotonic()-started)
    record["exit_code"] = 0 if record["passed"] else 1
    try: save(output/"PAIR_RESULT.json", record)
    except BaseException:
        print(json.dumps(dict(passed=False, first_error=record["first_error"], final_errors=record["final_errors"], result_save_error=traceback.format_exc())), flush=True); return 1
    print(json.dumps(dict(passed=record["passed"], completed=record["completed"])), flush=True)
    return 0 if record["passed"] else 1

if __name__ == "__main__": raise SystemExit(main())
