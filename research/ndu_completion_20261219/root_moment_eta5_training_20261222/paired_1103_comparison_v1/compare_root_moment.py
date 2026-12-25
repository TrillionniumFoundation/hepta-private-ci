"""Three fixed F64 training-domain endpoints; no training, selection, q+ or interval claim."""
import argparse, hashlib, json, math, sys, time, traceback
from pathlib import Path
import run_root_moment_pair as owner
from run_root_moment_pair import PROFILE_PIN, checked, need, save
MODES = ("mean_utility", "root_moment_eta5")
ENDPOINTS = (("initial", MODES[0], "initial_"), ("mean600", MODES[0], ""), ("moment600", MODES[1], ""))
HELPER_PIN = {"bytes": 7554, "sha256": "b51fcc3d8218ba89e5bffdd008b1f681efbebcbe4ed27131a7487435e0d3e362"}
FIT_MEMBERS = {"initial_generator.npz", "initial_actor.npz", "initial_training.npz", "START.json", "updates.jsonl",
               "attempts.jsonl", "generator.npz", "actor.npz", "optimizer.npz", "final_training.npz", "RESULT.json"}

def output_pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    started = time.monotonic(); parser = argparse.ArgumentParser(__doc__)
    for name in ("inputs", "authorization"): parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--authorization-sha256", required=True); args = parser.parse_args(); here = Path(__file__).resolve().parent
    need(args.authorization.stat().st_size <= 65536, "authorization_size")
    auth_pin = {"bytes": args.authorization.stat().st_size, "sha256": args.authorization_sha256}
    auth = json.loads(checked(args.authorization, auth_pin)); profile = json.loads(checked(here/"PAIR_PROFILE.json", PROFILE_PIN))
    need(auth["schema"] == "hepta.root-moment-three-endpoints.authorization.v1" and auth["profile"] == "paired1103_three_endpoints_F64_v1", "fixed_comparison")
    h = auth["paired_H"]
    need(type(h["actual_exit_code"]) is int and h["actual_exit_code"] == 0
         and all(h[n] is True for n in ("output_complete", "output_durable", "terminal_publication_confirmed", "stdout_eof", "stderr_eof")), "actual_completed_pair")
    need(type(auth["work_seconds"]) is int and 0 < auth["work_seconds"] <= 240 and auth["runtime"]["preflight_complete"] is True, "bounded_current_runtime")
    parent = Path(profile["output"]); output = parent.parent/"comparison_run_v1"
    relative = {"PAIR_RESULT.json", *(m+"/1103_joint/"+n for m in MODES for n in ("MANIFEST.json", "RESULT.json"))}
    relative.update(m+"/1103_joint/"+p+n+".npz" for _, m, p in ENDPOINTS for n in ("generator", "actor"))
    need(set(auth["parent_files"]) == relative, "exact_eleven_parent_files")
    paths = {n: parent/n for n in sorted(relative)}; expected = dict(auth["parent_files"])
    for n in ("model.py", "train.py", "common.py"): paths["source/"+n] = here/n; expected["source/"+n] = profile["fixed_files"][n]
    for name, path, pin in (("entry", Path(__file__).resolve(), auth["entry"]), ("helper", here/"run_root_moment_pair.py", HELPER_PIN),
                           ("profile", here/"PAIR_PROFILE.json", PROFILE_PIN), ("train", args.inputs/"train.npz", profile["fixed_files"]["input/train.npz"]),
                           ("authorization", args.authorization, auth_pin)):
        paths[name] = path; expected[name] = pin
    need(all(p.is_absolute() for p in paths.values()) and owner.__file__ == str(here/"run_root_moment_pair.py"), "fixed_paths")
    output.mkdir(parents=True, exist_ok=False)
    work = dict(batch_attempts=0, batch_returns=0, context_attempts=0, context_returns=0, root_log_attempts=0, root_log_returns=0)
    record = dict(profile=auth["profile"], paired_H=h, attempted=[], completed=[], endpoints={}, work=work,
                  first_error=None, final_errors=[], numeric_scope="ordinary_F64_continuous_surrogate_in_domain", physical_qplus_evaluated=False)
    runtime_files = {}; produced = []
    try:
        for name, path in paths.items(): checked(path, expected[name])
        pair = json.loads(checked(parent/"PAIR_RESULT.json", expected["PAIR_RESULT.json"]))
        need(pair["passed"] is True and pair["exit_code"] == 0 and pair["first_error"] is None and pair["final_errors"] == []
             and pair["profile"] == profile and pair["attempted"] == pair["completed"] == list(MODES) and pair["not_started"] == []
             and pair["completed_updates_closed_fits"] == 1200 and pair["source_inputs_before_passed"] is True
             and pair["source_inputs_runtime_after_passed"] is True and pair["runtime"] == auth["runtime"], "closed_same_pair")
        infos = {}
        for mode in MODES:
            base = mode+"/1103_joint/"; files = json.loads(checked(parent/(base+"MANIFEST.json"), expected[base+"MANIFEST.json"]))
            info = json.loads(checked(parent/(base+"RESULT.json"), expected[base+"RESULT.json"])); infos[mode] = info
            need(set(files) == FIT_MEMBERS and info == pair["runs"][mode] and info["seed"] == 1103 and info["arm"] == "joint"
                 and info["completed_updates"] == 600 and info["fixed_parameters_unchanged"] is True and info["buffers_unchanged"] is True
                 and info.get("training_objective", "mean_utility") == mode, "fit_result_and_manifest")
            need(all(files[n[len(base):]] == expected[n] for n in relative if n.startswith(base) and not n.endswith("MANIFEST.json")), "used_parent_members_match_original_manifest")
        need(infos[MODES[0]]["parameter_before"] == infos[MODES[1]]["parameter_before"], "same_initial_parameters")
        import numpy as np
        import torch
        from common import PLAN, arrays, npz, read_training
        from model import JointLowCost, GENERATOR_SHAPES
        from train import parameter_identity, score_training
        need(all(Path(sys.modules[n].__file__).resolve() == here/(n+".py") for n in ("model", "train", "common")), "actual_source_modules")
        rt = auth["runtime"]; runtime_files = {Path(p): v for p, v in rt["primary_files"].items()}
        need(PLAN == profile["original_plan"] and sys.version_info[:3] == (3,14,4) and np.__version__ == "2.3.5" and torch.__version__ == "2.14.0+cpu"
             and torch.version.cuda is None and torch.version.hip is None and str(Path(sys.prefix).resolve()) == rt["prefix"]
             and str(Path(sys.executable).resolve()) == rt["executable"] and set(runtime_files) == {Path(p).resolve() for p in (sys.executable,np.__file__,torch.__file__)}, "same_cpu_runtime")
        for path, pin in runtime_files.items(): checked(path, pin)
        torch.set_num_threads(2); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
        need(torch.get_default_device().type == "cpu", "cpu_default")
        data = read_training(args.inputs); coordinates = None
        class Measured(JointLowCost):
            def objective(self, inputs, *a, **kw):
                work["batch_attempts"] += 1; work["context_attempts"] += len(inputs)
                value = super().objective(inputs, *a, **kw)
                work["batch_returns"] += 1; work["context_returns"] += len(inputs)
                return value
        for endpoint, mode, prefix in ENDPOINTS:
            record["attempted"].append(endpoint); base = parent/mode/"1103_joint"
            generator, actor = arrays(base/(prefix+"generator.npz")), arrays(base/(prefix+"actor.npz"))
            need(set(generator) == set(GENERATOR_SHAPES) and set(actor) == {"standard_weight","standard_bias","mean","scale","weight","bias"}
                 and all(v.dtype == np.float64 for v in (*generator.values(), *actor.values())), "saved_export_inventory_and_F64")
            if coordinates is None: coordinates = {n: actor[n].copy() for n in ("mean", "scale")}
            need(all(np.array_equal(actor[n], coordinates[n]) for n in coordinates), "same_normalizer")
            model = Measured(generator, actor); model.eval()
            wanted = infos[mode]["parameter_before" if prefix else "parameter_after"]
            need(parameter_identity(model) == wanted, "saved_parameter_identity")
            values, summary = score_training(model, data, False, started+auth["work_seconds"], objective_mode="root_moment_eta5")
            need(parameter_identity(model) == wanted and all(p.grad is None for p in model.parameters()), "no_updates_or_backward")
            moment = summary["root_moment_eta5"]; need(math.isfinite(moment) and moment > 0, "positive_finite_full_root_moment")
            work["root_log_attempts"] += 1; ce = -math.log(moment)/5.0; work["root_log_returns"] += 1
            row = dict(summary, root_CE_eta5=ce, rows=1078, prefix512_root_moment=float(values["root_moment_eta5"][:512].mean()), prefix512_CE=None)
            for tag, content in (("rows", values), ("prefix512", {n: v[:512] for n, v in values.items()})):
                name = endpoint+"."+tag+".npz"; produced.append(name); npz(output/name, content)
            record["endpoints"][endpoint] = row; record["completed"].append(endpoint)
        need(work["batch_returns"] == 51 and work["context_returns"] == 3234 and work["root_log_returns"] == 3, "fixed_complete_scoring_work")
        j = {n: r["root_CE_eta5"] for n,r in record["endpoints"].items()}
        record["F64_root_gains"] = dict(mean600_minus_initial=j["mean600"]-j["initial"], moment600_minus_initial=j["moment600"]-j["initial"], moment600_minus_mean600=j["moment600"]-j["mean600"])
    except BaseException: record["first_error"] = traceback.format_exc()
    try:
        for name, path in paths.items(): checked(path, expected[name])
        for path, pin in runtime_files.items(): checked(path, pin)
    except BaseException: record["final_errors"].append(traceback.format_exc())
    record.update(passed=record["first_error"] is None and not record["final_errors"], not_started=[n for n,_,_ in ENDPOINTS if n not in record["attempted"]],
                  moment_exp_elements_in_returned_batches=320*work["context_returns"], unreturned_batch_actual_work_unknown=work["batch_attempts"]!=work["batch_returns"],
                  elapsed_seconds=time.monotonic()-started, elapsed_scope="through final input checks; excludes RESULT/MANIFEST saving and stdout", new_optimizer_updates=0, new_backward_calls=0)
    record["exit_code"] = 0 if record["passed"] else 1
    try:
        save(output/"RESULT.json", record); produced.append("RESULT.json")
        save(output/"MANIFEST.json", {n: output_pin(output/n) for n in produced if (output/n).is_file()})
    except BaseException:
        print(json.dumps(dict(passed=False, first_error=record["first_error"], final_errors=record["final_errors"], save_error=traceback.format_exc())), flush=True); return 1
    print(json.dumps(dict(passed=record["passed"], completed=record["completed"], work=work)), flush=True)
    return record["exit_code"]

if __name__ == "__main__": raise SystemExit(main())
