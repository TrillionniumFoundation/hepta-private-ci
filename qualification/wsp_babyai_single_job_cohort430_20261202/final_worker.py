"""Final single-row worker. No worlds before the complete authorized closure is authenticated."""
import argparse
import ctypes
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

START_WALL, START_CPU = time.monotonic(), time.process_time()
OUT = None
OWNED = False
PROGRESS = {"completed_endpoints": [], "episodes_requested": 0, "episodes_completed": 0,
            "models_constructed": 0, "new_training_steps": 0}

def require(v, text):
    if not v:
        raise RuntimeError(text)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def dump(path, value):
    b = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    require(path.read_bytes() == b, "output readback")

def event(value):
    with (OUT / "EVENTS.jsonl").open("ab") as f:
        f.write((json.dumps(value, sort_keys=True, allow_nan=False)+"\n").encode())
        f.flush(); os.fsync(f.fileno())

def local_source(name, raw, path):
    spec = importlib.util.spec_from_loader(name, loader=None)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

def native_pins(raw, budget):
    rows = json.loads(raw)["files"]
    for item in rows:
        budget()
        path = Path(item["path"])
        h = hashlib.sha256()
        with path.open("rb") as f:
            for b in iter(lambda: f.read(1048576), b""):
                h.update(b)
        require(path.stat().st_size == item["bytes"] and h.hexdigest() == item["sha256"]
                and str(path.resolve()) == item["resolved_path"], "actual final-process native pin")
    return len(rows)

def main():
    global OUT, OWNED
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--captured-root", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--inventory", required=True)
    p.add_argument("--closure", required=True)
    p.add_argument("--closure-sha256", required=True)
    p.add_argument("--chunk-index", type=int, required=True)
    p.add_argument("--deadline-monotonic", type=float, required=True)
    args = p.parse_args()
    require(0 <= args.chunk_index < 16, "fixed chunk range")
    def budget():
        if time.monotonic() >= args.deadline_monotonic:
            raise TimeoutError("frozen final chunk science deadline")
    root, captured = Path(args.root).resolve(), Path(args.captured_root).resolve()
    closure_raw = Path(args.closure).read_bytes()
    require(sha(closure_raw) == args.closure_sha256, "caller-pinned complete closure")
    closure = json.loads(closure_raw)
    require(closure["schema"] == "hepta.babyai.fresh_cohort.execution_closure.v1"
            and closure["execution_authorized"] is True and closure["backend"] == "H_CPU_FIXED",
            "final scope remains locked")
    require(closure["final_design_sha256"] == "322a9adb26e3ecc5ec7edcccd2d22bfdc3c5c4439ee074553aa4e468fe4333de"
            and closure["new_training_steps"] == 0 and closure["no_backend_switch_after_first_world"] is True,
            "original final family and no adaptive training/backend")
    frozen = {}
    for name, item in closure["pinned_files"].items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts, "captured relative name")
        raw = (captured / name).read_bytes()
        require(pin(raw) == {k: item[k] for k in ("bytes","sha256")}, "captured closure input")
        frozen[name] = raw
    require(frozen["final_worker.py"] == Path(__file__).read_bytes(), "worker exact source")
    core = local_source("frozen_record_auth", frozen["authenticated_records.py"], captured/"authenticated_records.py")
    design, endpoints, _, _ = core.fixed_bindings(frozen["FINAL_DESIGN.json"], frozen["ENDPOINTS.json"],
            frozen["SIX_SELECTION_LINEAGE.json"], frozen["SIX_FAMILY_COMPLETE.json"])
    require(sha(frozen["SEEDS.json"]) == design["seed_contract"]["seed_file_sha256"]
            and json.loads(frozen["SEEDS.json"]) == list(range(4300000, 4301024)),
            "full fixed separate seed array")
    require(closure["activation"]["original_inference_retired"] is True
            and closure["activation"]["new_cohort_only_formal_inference"] is True,
            "old unfinished study retained separately, without selection across attempts")
    require(sha(frozen["rowwise_engine.py"]) == core.ENGINE_SHA256, "qualified numerical guard source")
    qualification = json.loads(frozen["QUALIFICATION_RESULT.json"])
    require(qualification["status"] == "complete" and qualification["all_15_labels_qualified"] is True
            and qualification["training_steps"] == 0, "complete prior qualification")
    require(qualification["final_test_worlds"] == 0 and set(qualification["endpoints"]) == set(core.LABELS),
            "all15 qualified without final access")
    profile = closure["fixed_profile"]
    require(profile["runtime_contract_sha256"] == sha(frozen["EXPECTED_RUNTIME.json"])
            and profile["engine_sha256"] == core.ENGINE_SHA256
            and profile["forward_sha256"] == sha(frozen["forward.py"])
            and profile["endpoint_declarations_sha256"] == core.ENDPOINTS_SHA256, "qualified profile components")
    runtime_raw = Path(args.inventory).read_bytes()
    actual_runtime = json.loads(runtime_raw)
    expected_runtime = json.loads(frozen["EXPECTED_RUNTIME.json"])
    for key, value in expected_runtime["required_fields"].items():
        require(actual_runtime[key] == value, "fixed actual H runtime field: " + key)
    require(actual_runtime["native_files"] == expected_runtime["native_files"], "actual native core")
    wanted_native = {k: expected_runtime["all_native_files_manifest"][k] for k in ("bytes","sha256")}
    require(pin(frozen["NATIVE_FILES.json"]) == wanted_native
            and actual_runtime["all_native_files_manifest"] == wanted_native, "all135 native inventory")
    OUT = Path(args.output).resolve()
    require(OUT == Path(args.closure).resolve().parent / "segments" / ("segment%02d" % args.chunk_index) / "output",
            "exclusive fixed segment output; shared immutable input root")
    OUT.mkdir()
    OWNED = True
    kernel = local_source("frozen_final_kernel", frozen["kernel_binding.py"], captured/"kernel_binding.py")
    native_argv = kernel.expected_args(closure["native_execution"], args.closure_sha256, args.chunk_index)
    kernel_before = kernel.capture(closure["native_execution"], native_argv, "worker_before_worlds")
    kernel.same_binding(json.loads((Path(args.closure).parent/"KERNEL_BEFORE.json").read_bytes()), kernel_before)
    dump(OUT/"KERNEL_BEFORE.json", kernel_before)
    budget()
    helpers = local_source("frozen_qualification_helpers", frozen["qualifier.py"], captured/"qualifier.py")
    manifest, input_files, manifest_sha = helpers.pinned_inputs(root)
    require(manifest_sha == closure["input_manifest_sha256"], "unchanged qualified input manifest")
    require(sha(input_files["official/weightcode/models/e14_policy.py"]) == core.POLICY_SOURCE_SHA256,
            "exact sequential module architecture for count reconstruction")
    require(input_files["rowwise_engine.py"] == frozen["rowwise_engine.py"]
            and input_files["ENDPOINTS.json"] == frozen["ENDPOINTS.json"]
            and input_files["forward.py"] == frozen["forward.py"], "captured engine/endpoints/native inputs")
    require(not any(n == "weightcode" or n.startswith("weightcode.") for n in sys.modules),
            "official code imported before capture")
    verified_native_count = native_pins(frozen["NATIVE_FILES.json"], budget)
    sys.meta_path.insert(0, helpers.SourceLoader(root, input_files))
    import numpy as np
    import torch
    from threadpoolctl import threadpool_limits, threadpool_info
    threadpool_limits(1)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.mkldnn.enabled = False
    torch._C._set_cpu_allow_fp16_reduced_precision_reduction(False)
    rounding = ctypes.CDLL(None).fegetround
    rounding.restype = ctypes.c_int
    require(rounding() == 0 and torch.get_num_threads() == torch.get_num_interop_threads() == 1
            and not torch.backends.mkldnn.enabled and torch.are_deterministic_algorithms_enabled()
            and not torch._C._get_cpu_allow_fp16_reduced_precision_reduction()
            and all(pool["num_threads"] == 1 for pool in threadpool_info())
            and np.__version__ == actual_runtime["numpy"] and torch.__version__ == actual_runtime["torch"],
            "actual final worker numeric/thread configuration")
    from weightcode.common.identity import params_sha256
    from weightcode.data import e14 as D
    from weightcode.evalkit import e14 as E
    from weightcode.models import e14_policy as P
    engine = helpers.local_module("rowwise_engine", "rowwise_engine.py", root, input_files)
    native = helpers.local_module("pinned_native_forward", "forward.py", root, input_files)
    require(D.MAX_STEPS == 64 and tuple(D.ACTIONS) == ("left","right","forward","pickup","drop","toggle","done")
            and D.PICKUP == 3, "frozen task/action contract")
    parameters = {}
    for key, item in endpoints["weights"].items():
        raw = input_files[item["path"]]
        require(raw == frozen[item["path"]] and pin(raw) == {k:item[k] for k in ("bytes","sha256")},
                "no new checkpoint or changed words")
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            values = {k:np.ascontiguousarray(z[k]) for k in z.files}
        P.config_from_params(values)
        require(len(values) == 20 and sum(a.size for a in values.values()) == 1151799
                and all(a.dtype == np.float32 and np.isfinite(a).all() for a in values.values())
                and params_sha256(values) == item["canonical_sha256"], "exact stored parameter state")
        parameters[key] = values
    identities, first, aliases = {}, {}, {}
    for endpoint in endpoints["endpoints"]:
        identity = {"canonical_weights": endpoints["weights"][endpoint["weight"]]["canonical_sha256"],
                    "backend": endpoint["backend"], "rule": endpoint.get("rule"),
                    "epsilon": 1e-5 if endpoint["backend"].startswith("torch") else None,
                    "engine_sha256": core.ENGINE_SHA256, "forward_sha256": sha(frozen["forward.py"]),
                    "runtime_contract_sha256": sha(frozen["EXPECTED_RUNTIME.json"]), "batch_size": 1}
        key = sha(core.canonical(identity))
        identities[endpoint["label"]] = {"identity":identity,"sha256":key}
        if key in first:
            aliases[endpoint["label"]] = first[key]
        else:
            first[key] = endpoint["label"]
    require(identities == profile["endpoint_identities"] and aliases == core.ALIASES,
            "all15 full identities and exactly4 predeclared aliases")
    seeds = list(range(4300000 + 64*args.chunk_index,4300000 + 64*(args.chunk_index+1)))
    dump(OUT/"PRE_MODEL_SEAL.json", {"closure_sha256":args.closure_sha256,"chunk_index":args.chunk_index,
         "seeds":seeds,"profile":profile,"runtime_identity_sha256":sha(runtime_raw),
         "native_files_verified_in_actual_process":verified_native_count,
         "new_final_worlds_before_seal":0,"new_training_steps":0,"input_manifest_sha256":manifest_sha,
         "kernel_binding_sha256":sha((OUT/"KERNEL_BEFORE.json").read_bytes())})
    results, current = {}, None
    try:
        for endpoint in endpoints["endpoints"]:
            budget()
            label = endpoint["label"]
            if label in aliases:
                owner = aliases[label]
                require(owner in results, "alias precedes owner")
                results[label] = {"alias_of":owner,"policy_identity":identities[label],"role":endpoint["role"],
                                  "added_model_calls":0,"added_worlds":0}
                PROGRESS["completed_endpoints"].append(label)
                continue
            params = parameters[endpoint["weight"]]
            cwall, ccpu = time.monotonic(), time.process_time()
            if endpoint["backend"] == "native":
                fn = lambda rows,p=params:native.forward(p,rows)
                if endpoint.get("rule"):
                    require(endpoint["rule"] == "wrapper_v2_goto", "no new rule")
                    fn = E.control_logits_fn(native.forward,params,**E.T11_RULES["wrapper_v2_goto"])
                policy = engine.NativePolicy(fn,params)
            else:
                dtype = {"torch_f32":torch.float32,"torch_f16":torch.float16}[endpoint["backend"]]
                policy = engine.TorchPolicy(torch,P,params,dtype)
                PROGRESS["models_constructed"] += 1
            current = (label,policy)
            construction = {"CPU_seconds":time.process_time()-ccpu,"wall_seconds":time.monotonic()-cwall}
            qualified_load = qualification["endpoints"][label]["load_summary"]
            if endpoint["backend"] == "native":
                require(policy.load_summary == qualified_load, "native loaded state differs from qualification")
            else:
                for key in ("nonfinite_parameters","per_tensor_nonfinite","runtime_parameter_hash","dtype","epsilon"):
                    require(policy.load_summary[key] == qualified_load[key], "Torch loaded state differs from qualification")
            endpoint_dir = OUT/label
            endpoint_dir.mkdir()
            records = []
            event({"event":"ENDPOINT_CONSTRUCTED","label":label,"construction_cost":construction,
                   "load_summary":policy.load_summary})
            try:
                for mission in ("old","new"):
                    for seed in seeds:
                        budget()
                        PROGRESS["episodes_requested"] += 1
                        event({"event":"FINAL_EPISODE_REQUESTED","label":label,"mission":mission,"seed":seed})
                        try:
                            record = engine.run_episode(D,policy,mission,seed,trace_actions=True,budget_check=budget)
                        except engine.EpisodeContractError as exc:
                            dump(endpoint_dir/"FAILED_EPISODE_PREFIX.json",{"prefix":exc.prefix,
                                 "cause_type":exc.cause_type,"message":str(exc),"counts":helpers.counts(policy)})
                            raise
                        core.validate_episode(record,seed,mission,endpoint["backend"])
                        records.append(record)
                        PROGRESS["episodes_completed"] += 1
                        with (endpoint_dir/"EPISODES.jsonl").open("ab") as stream:
                            stream.write((json.dumps(record,sort_keys=True,allow_nan=False)+"\n").encode())
                            stream.flush();os.fsync(stream.fileno())
                stable = policy.seal_state()
                result = {"role":endpoint["role"],"policy_identity":identities[label],"episodes":len(records),
                          "load_summary":policy.load_summary,"state_seal":stable,
                          "construction_cost":construction,"counts":helpers.counts(policy)}
                result["reconstructed_work"] = core.validate_counts(endpoint,records,result,qualification["endpoints"][label])
                results[label] = result
                dump(endpoint_dir/"RESULT.json",result)
                arrays = {}
                for mission in ("old","new"):
                    for key,value in engine.records_to_arrays([r for r in records if r["mission"]==mission]).items():
                        arrays[mission+"_"+key] = value
                helpers.save_arrays(endpoint_dir/"PER_EPISODE.npz",arrays,np)
                PROGRESS["completed_endpoints"].append(label)
            finally:
                dump(endpoint_dir/"FINAL_COUNTERS.json",helpers.counts(policy))
                for handle in getattr(policy,"handles",[]):
                    handle.remove()
            current = None
            del policy
        _,_,ending_manifest = helpers.pinned_inputs(root)
        require(ending_manifest == manifest_sha,"input bytes changed")
        require(PROGRESS["episodes_requested"] == PROGRESS["episodes_completed"] == 1408
                and PROGRESS["models_constructed"] == 6 and len(results) == 15,
                "complete11 unique policies plus4 identities on old64/new64")
        budget()
        kernel_after = kernel.capture(closure["native_execution"], native_argv, "worker_after_worlds")
        kernel.same_binding(kernel_before, kernel_after)
        dump(OUT/"KERNEL_AFTER.json", kernel_after)
        dump(OUT/"RESULT.json",{"schema":"hepta.babyai.final.single_row.chunk.v1","status":"complete",
             "chunk_index":args.chunk_index,"seeds":seeds,"closure_sha256":args.closure_sha256,
             "profile":profile,"identity_aliases":aliases,"endpoints":results,
             "all_15_labels_complete":True,"progress":PROGRESS,"new_training_steps":0,
             "final_seed_mission_slots":128,"actual_final_episode_instances":1408,
             "runtime_identity_sha256":sha(runtime_raw),"input_manifest_sha256":manifest_sha,
             "CPU_seconds":time.process_time()-START_CPU,"wall_seconds":time.monotonic()-START_WALL,
             "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
        print(json.dumps({"status":"complete","chunk_index":args.chunk_index,"episodes":1408,
                          "endpoint_labels":15,"new_training_steps":0}),flush=True)
    except BaseException:
        if current is not None:
            PROGRESS["partial_endpoint"] = current[0]
            PROGRESS["partial_endpoint_counts"] = helpers.counts(current[1])
        raise

if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if OWNED:
            dump(OUT/"FAILURE.json",{"status":"FAILED_FINAL_CHUNK","exception_type":type(exc).__name__,
                 "message":str(exc),"progress":PROGRESS,"new_training_steps":0,
                 "automatic_retry":False,"CPU_seconds":time.process_time()-START_CPU,
                 "wall_seconds":time.monotonic()-START_WALL})
        traceback.print_exc()
        raise SystemExit(2)
