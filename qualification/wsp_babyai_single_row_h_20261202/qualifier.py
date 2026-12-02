"""Single-row disclosed qualification; never dispatches a final-test world or training."""
import argparse
from collections import Counter
import hashlib
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

START_WALL, START_CPU = time.perf_counter(), time.process_time()
OWNED = False
OUT = None
PROGRESS = {"models_constructed": 0, "completed_endpoints": [], "new_optimizer_steps": 0,
            "new_final_worlds": 0, "probe_attempts": 0, "episodes_started": 0,
            "episodes_completed": 0, "extra_bridge_episodes": 0}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def dump(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise RuntimeError("JSON disk readback mismatch")


def event(value):
    with (OUT / "EVENTS.jsonl").open("ab") as f:
        f.write((json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode())
        f.flush()
        os.fsync(f.fileno())


def pinned_inputs(root):
    manifest_raw = (root / "INPUT_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_raw)
    files = {}
    for name, expected in manifest["files"].items():
        path = root / name
        if Path(name).is_absolute() or ".." in Path(name).parts or path.is_symlink():
            raise RuntimeError("input path escape")
        raw = path.read_bytes()
        if len(raw) != expected["bytes"] or digest(raw) != expected["sha256"]:
            raise RuntimeError("input identity: " + name)
        files[name] = raw
    return manifest, files, digest(manifest_raw)


class SourceLoader(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Execute the exact previously hashed source bytes, including package initializers."""
    def __init__(self, root, files):
        self.root = root
        self.files = files

    def find_spec(self, fullname, path=None, target=None):
        if fullname != "weightcode" and not fullname.startswith("weightcode."):
            return None
        name = "official/" + fullname.replace(".", "/")
        for relative, package in ((name + "/__init__.py", True), (name + ".py", False)):
            if relative in self.files:
                spec = importlib.util.spec_from_loader(fullname, self, is_package=package)
                spec.loader_state = relative
                return spec
        raise ImportError("uncaptured official module: " + fullname)

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        relative = module.__spec__.loader_state
        module.__file__ = str(self.root / relative)
        if module.__spec__.submodule_search_locations is not None:
            module.__path__ = [str((self.root / relative).parent)]
        exec(compile(self.files[relative], module.__file__, "exec"), module.__dict__)


def local_module(name, relative, root, files):
    spec = importlib.util.spec_from_loader(name, loader=None)
    obj = importlib.util.module_from_spec(spec)
    obj.__file__ = str(root / relative)
    sys.modules[name] = obj
    exec(compile(files[relative], obj.__file__, "exec"), obj.__dict__)
    return obj


def save_arrays(path, arrays, np):
    with path.open("xb") as f:
        np.savez_compressed(f, **arrays)
        f.flush()
        os.fsync(f.fileno())
    with np.load(path, allow_pickle=False) as z:
        if sorted(z.files) != sorted(arrays):
            raise RuntimeError("NPZ key readback")
        for k, a in arrays.items():
            b = z[k]
            if b.dtype != a.dtype or b.shape != a.shape or b.tobytes() != a.tobytes():
                raise RuntimeError("NPZ word readback: " + k)


def counts(policy):
    return {"decisions": dict(policy.counts),
            "modules": {k: dict(v) for k, v in getattr(policy, "module_counts", {}).items()},
            "max_abs_finite_preLN": getattr(policy, "max_abs_finite_preLN", None)}


def original_bridge(D, policy, mission, seed, record, budget):
    """Pinned original D.rollouts never closes envs; this wrapper owns their closure."""
    import numpy as np
    environments, actions, operations = [], [], Counter()
    prior_make = D.make_env

    class OwnedEnvironment:
        def __init__(self, value):
            self.value = value
            self.close_returns = 0

        def __getattr__(self, name):
            return getattr(self.value, name)

        def reset(self, *args, **kwargs):
            operations["reset_requested"] += 1
            result = self.value.reset(*args, **kwargs)
            operations["reset_returned"] += 1
            return result

        def step(self, *args, **kwargs):
            operations["step_requested"] += 1
            result = self.value.step(*args, **kwargs)
            operations["step_returned"] += 1
            return result

        def close(self):
            operations["close_requested"] += 1
            if self.close_returns:
                raise RuntimeError("duplicate original-bridge environment close")
            self.value.close()
            self.close_returns += 1
            operations["close_returned"] += 1

    def make(m):
        budget()
        operations["make_requested"] += 1
        env = OwnedEnvironment(prior_make(m))
        operations["make_returned"] += 1
        environments.append(env)
        return env

    def fn(x):
        budget()
        result = policy.predict(x)
        actions.append(int(np.argmax(result, axis=1)[0]))
        return result

    D.make_env = make
    try:
        try:
            prior = D.rollouts(fn, mission, [int(seed)])
        finally:
            D.make_env = prior_make
            for env in environments:
                env.close()
    except BaseException as exc:
        dump(OUT / ("FAILED_ORIGINAL_BRIDGE_%s_%d.json" % (mission, seed)),
             {"mission": mission, "seed": seed, "actions": actions,
              "operations": dict(operations), "exception_type": type(exc).__name__,
              "policy_counts": counts(policy)})
        raise
    fields = ("seeds", "success", "length", "article", "obj_type", "obj_color", "n_pickups")
    keys = ("seed", "success", "length", "article", "obj_type", "obj_color", "n_pickups")
    for field, key in zip(fields, keys):
        if np.asarray(getattr(prior, field)).shape != (1,) or getattr(prior, field)[0] != record[key]:
            raise RuntimeError("single-row original bridge field: " + field)
    if actions != record["actions"]:
        raise RuntimeError("single-row original bridge actions")
    if operations["close_requested"] != 1 or operations["close_returned"] != 1:
        raise RuntimeError("original-bridge close cardinality")
    return {"mission": mission, "seed": seed, "fields": list(fields), "actions": actions,
            "new_episodes": 1, "new_forward_rows": len(actions),
            "operations": dict(operations), "all_equal": True,
            "close_ownership": "Pinned D.rollouts has no close call; wrapper records actual requested/returned close."}


def main():
    global OWNED, OUT
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--deadline-monotonic", type=float, required=True)
    args = parser.parse_args()
    root = Path(args.root).resolve()
    OUT = root / "output"
    OUT.mkdir()
    OWNED = True
    def budget():
        if time.monotonic() >= args.deadline_monotonic:
            raise TimeoutError("frozen cooperative qualification deadline")
    budget()
    manifest, files, manifest_sha = pinned_inputs(root)
    protocol = json.loads(files["QUALIFICATION_PROTOCOL.json"])
    endpoints = json.loads(files["ENDPOINTS.json"])
    expected_runtime = json.loads(files["EXPECTED_RUNTIME.json"])
    runtime_raw = Path(args.inventory).read_bytes()
    runtime = json.loads(runtime_raw)
    # The new runtime is not claimed continuous with either prior training image.
    for key, value in expected_runtime["required_fields"].items():
        if runtime[key] != value:
            raise RuntimeError("new-runtime hard identity gate: " + key)
    for key, value in expected_runtime["native_files"].items():
        if runtime["native_files"][key] != value:
            raise RuntimeError("new-runtime native binary identity: " + key)
    if not set(expected_runtime["required_CPU_flags"]).issubset(set(runtime["cpu"]["flags"].split())):
        raise RuntimeError("new-runtime required CPU capabilities")
    native_manifest = json.loads(files["NATIVE_FILES.json"])
    if digest(files["NATIVE_FILES.json"]) != expected_runtime["all_native_files_manifest"]["sha256"]:
        raise RuntimeError("full native manifest identity")
    native_checks_started = time.process_time()
    for item in native_manifest["files"]:
        budget()
        path = Path(item["path"])
        h = hashlib.sha256()
        with path.open("rb") as f:
            for block in iter(lambda: f.read(1048576), b""):
                h.update(block)
        if path.stat().st_size != item["bytes"] or h.hexdigest() != item["sha256"] or str(path.resolve()) != item["resolved_path"]:
            raise RuntimeError("actual-process native file mismatch: " + item["path"])
    event({"stage": "all_native_pins_verified_before_import", "files": len(native_manifest["files"]),
           "CPU_seconds": time.process_time() - native_checks_started})
    if any(name == "weightcode" or name.startswith("weightcode.") for name in sys.modules):
        raise RuntimeError("official modules loaded before source capture")
    sys.meta_path.insert(0, SourceLoader(root, files))
    import numpy as np
    import torch
    from threadpoolctl import threadpool_limits, threadpool_info
    threadpool_limits(1)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.mkldnn.enabled = False
    torch._C._set_cpu_allow_fp16_reduced_precision_reduction(False)
    if (np.__version__ != runtime["numpy"] or torch.__version__ != runtime["torch"]
            or torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1
            or torch.backends.mkldnn.enabled
            or torch._C._get_cpu_allow_fp16_reduced_precision_reduction()
            or not torch.are_deterministic_algorithms_enabled()
            or any(p["num_threads"] != 1 for p in threadpool_info() if p["user_api"] == "blas")):
        raise RuntimeError("actual evaluation process configuration mismatch")
    import ctypes
    rounding = ctypes.CDLL(None).fegetround
    rounding.restype = ctypes.c_int
    if rounding() != 0:
        raise RuntimeError("actual process floating rounding mode")
    from weightcode.common.identity import params_sha256
    from weightcode.data import e14 as D
    from weightcode.evalkit import e14 as E
    from weightcode.models import e14_policy as P
    engine = local_module("rowwise_engine", "rowwise_engine.py", root, files)
    native = local_module("pinned_native_forward", "forward.py", root, files)
    controls = local_module("synthetic_controls", "synthetic_controls.py", root, files)
    parameters = {}
    for key, item in endpoints["weights"].items():
        import io
        if (len(files[item["path"]]) != item["bytes"]
                or digest(files[item["path"]]) != item["sha256"]):
            raise RuntimeError("endpoint weight file identity")
        with np.load(io.BytesIO(files[item["path"]]), allow_pickle=False) as z:
            values = {k: np.ascontiguousarray(z[k]) for k in z.files}
        P.config_from_params(values)
        if (len(values) != 20 or sum(a.size for a in values.values()) != 1151799
                or any(a.dtype != np.float32 or not np.isfinite(a).all() for a in values.values())
                or params_sha256(values) != item["canonical_sha256"]):
            raise RuntimeError("stored weight layout/canonical mismatch")
        parameters[key] = values
    with np.load(io.BytesIO(files["evidence.npz"]), allow_pickle=False) as z:
        evidence = {k: z[k] for k in z.files}
    D.check_rows(evidence["x_new"], D.mission_verbs("new"))
    D.check_rows(evidence["x_old"], D.mission_verbs("old"))
    x = np.concatenate([evidence["x_new"], evidence["x_old"]]).astype(np.int64)
    stored = np.concatenate([evidence["logits_new"], evidence["logits_old"]])
    if x.shape != (101, 197) or len(evidence["x_new"]) != 37 or len(evidence["x_old"]) != 64:
        raise RuntimeError("original101 shape")
    seeds = list(range(4100000, 4100128))
    if protocol["development_seeds"] != seeds or protocol["new_final_worlds"] != 0:
        raise RuntimeError("qualification seed/holdout boundary")
    labels = [e["label"] for e in endpoints["endpoints"]]
    if labels != protocol["endpoint_labels"] or len(labels) != 15 or len(set(labels)) != 15:
        raise RuntimeError("endpoint declaration mismatch")
    lineage = json.loads(files["SIX_SELECTION_LINEAGE.json"])
    training_labels = ("original101_bc_emb_head", "original101_f1_full", "original101_ft_full_lwf",
                       "same_rule_bc_emb_head", "same_rule_f1_full", "same_rule_ft_full_lwf")
    if lineage["status"] != "complete" or set(lineage["selected_bindings"]) != set(training_labels):
        raise RuntimeError("six locked training lineages incomplete")
    for endpoint in endpoints["endpoints"]:
        if endpoint["label"] in training_labels:
            selected = lineage["selected_bindings"][endpoint["label"]]
            weight = endpoints["weights"][endpoint["weight"]]
            if any(selected[a] != weight[b] for a, b in (
                    ("bytes", "bytes"), ("sha256", "sha256"), ("canonical_sha256", "canonical_sha256"))):
                raise RuntimeError("training endpoint differs from locked selection")
    # All aliases derive from complete parameter/backend/rule identity before any forward.
    identities, first, aliases = {}, {}, {}
    for endpoint in endpoints["endpoints"]:
        identity = {"canonical_weights": endpoints["weights"][endpoint["weight"]]["canonical_sha256"],
                    "backend": endpoint["backend"], "rule": endpoint.get("rule"),
                    "epsilon": 1e-5 if endpoint["backend"].startswith("torch") else None,
                    "engine_sha256": digest(files["rowwise_engine.py"]),
                    "forward_sha256": digest(files["forward.py"]),
                    "runtime_identity_sha256": digest(runtime_raw), "batch_size": 1}
        h = digest(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode())
        identities[endpoint["label"]] = {"sha256": h, "identity": identity}
        if h in first:
            aliases[endpoint["label"]] = first[h]
        else:
            first[h] = endpoint["label"]
    if aliases != endpoints["expected_identity_aliases"]:
        raise RuntimeError("alias set differs from the four predeclared KEEP identities")
    dump(OUT / "PRE_MODEL_SEAL.json", {
        "schema": "hepta.babyai.single-row.pre-model-seal.v1", "manifest_sha256": manifest_sha,
        "runtime_identity_sha256": digest(runtime_raw), "endpoint_identities": identities,
        "identity_aliases": aliases, "protocol_sha256": digest(files["QUALIFICATION_PROTOCOL.json"]),
        "six_family_lineage_sha256": digest(files["SIX_SELECTION_LINEAGE.json"]),
        "threads": threadpool_info(), "CPU_fp16_reduced_precision_reduction": False,
        "new_forward_calls": 0, "new_optimizer_steps": 0, "new_final_worlds": 0,
        "environment_continuity_with_training_claimed": False,
        "lifecycle": "One endpoint at a time: construct, probe, disclosed episodes, state seal, remove hooks, release."})
    synthetic = controls.run(engine, D)
    dump(OUT / "SYNTHETIC_CONTROLS.json", synthetic)
    results, bridge, current = {}, [], None
    try:
        for endpoint in endpoints["endpoints"]:
            label = endpoint["label"]
            budget()
            if label in aliases:
                original = aliases[label]
                if original not in results:
                    raise RuntimeError("alias precedes owner")
                finite = results[original]["finite_on_all_qualification"]
                qualified = finite or endpoint["role"] == "causal_control"
                if not qualified:
                    raise RuntimeError("aliased candidate nonfinite qualification gate: " + label)
                results[label] = {"alias_of": original, "policy_identity": identities[label],
                                  "role": endpoint["role"], "finite_on_all_qualification": finite,
                                  "added_model_calls": 0, "added_worlds": 0,
                                  "qualified": qualified}
                PROGRESS["completed_endpoints"].append(label)
                continue
            params = parameters[endpoint["weight"]]
            construct_wall, construct_cpu = time.perf_counter(), time.process_time()
            if endpoint["backend"] == "native":
                fn = lambda rows, p=params: native.forward(p, rows)
                if endpoint.get("rule"):
                    if endpoint["rule"] != "wrapper_v2_goto":
                        raise RuntimeError("unexpected wrapper rule")
                    fn = E.control_logits_fn(native.forward, params, **E.T11_RULES[endpoint["rule"]])
                policy = engine.NativePolicy(fn, params)
            else:
                dtype = {"torch_f32": torch.float32, "torch_f16": torch.float16}[endpoint["backend"]]
                policy = engine.TorchPolicy(torch, P, params, dtype)
                PROGRESS["models_constructed"] += 1
            current = (label, policy)
            construction_cost = {"wall_seconds": time.perf_counter()-construct_wall,
                                 "CPU_seconds": time.process_time()-construct_cpu}
            event({"event": "ENDPOINT_CONSTRUCTED", "label": label,
                   "load_summary": policy.load_summary, "construction_cost": construction_cost})
            probe_meta, arrays, records = [], {}, []
            endpoint_dir = OUT / label
            endpoint_dir.mkdir()
            try:
                for i in range(101):
                    budget()
                    PROGRESS["probe_attempts"] += 1
                    event({"event": "PROBE_REQUESTED", "label": label, "index": i})
                    row = {"index": i, "numerical_failure": False, "failure_stage": "",
                           "failure_nonfinite_values": 0}
                    try:
                        logits = policy.predict(x[i:i+1], capture=True)
                        row["argmax"] = int(logits.argmax(axis=1)[0])
                    except engine.ModelNonfinite as exc:
                        row.update(numerical_failure=True, failure_stage=exc.stage,
                                   failure_nonfinite_values=exc.count)
                    for key, value in policy.last_trace.items():
                        arrays["row%03d_%s" % (i, key)] = value.copy()
                    probe_meta.append(row)
                save_arrays(endpoint_dir / "PROBE_ARRAYS.npz", arrays, np)
                dump(endpoint_dir / "PROBES.json", probe_meta)
                if label == "base":
                    got = np.concatenate([arrays["row%03d_logits" % i] for i in range(101)])
                    if got.dtype != stored.dtype or not np.array_equal(got, stored):
                        raise RuntimeError("original101 native batch1 numeric parity gate")
                    different = int(np.count_nonzero(got.view(np.uint32) != stored.view(np.uint32)))
                    dump(endpoint_dir / "ORIGINAL101_PARITY.json",
                         {"numeric_equal": True, "different_F32_words": different,
                          "difference_if_any_limited_to_signed_zero": True,
                          "requested_and_returned_native_rows": 101,
                          "baseline_old_training_parity_not_redefined": True})
                for mission in ("old", "new"):
                    for seed in seeds:
                        budget()
                        PROGRESS["episodes_started"] += 1
                        event({"event": "EPISODE_REQUESTED", "label": label, "mission": mission, "seed": seed})
                        try:
                            record = engine.run_episode(D, policy, mission, seed,
                                                        trace_actions=True, budget_check=budget)
                        except engine.EpisodeContractError as exc:
                            dump(endpoint_dir / "FAILED_EPISODE_PREFIX.json",
                                 {"prefix": exc.prefix, "cause_type": exc.cause_type,
                                  "message": str(exc), "counts": counts(policy)})
                            raise
                        records.append(record)
                        PROGRESS["episodes_completed"] += 1
                        with (endpoint_dir / "EPISODES.jsonl").open("ab") as log:
                            log.write((json.dumps(record, sort_keys=True, allow_nan=False)+"\n").encode())
                            log.flush()
                            os.fsync(log.fileno())
                        if label == "base" and seed in seeds[:2]:
                            PROGRESS["extra_bridge_episodes"] += 1
                            bridge.append(original_bridge(D, policy, mission, seed, record, budget))
                output_arrays = {}
                for mission in ("old", "new"):
                    subset = [r for r in records if r["mission"] == mission]
                    for name, value in engine.records_to_arrays(subset).items():
                        output_arrays[mission + "_" + name] = value
                save_arrays(endpoint_dir / "DEVELOPMENT.npz", output_arrays, np)
                stable = policy.seal_state()
                finite = (not any(p["numerical_failure"] for p in probe_meta)
                          and not any(r["numerical_failure"] for r in records))
                qualified = finite or endpoint["role"] == "causal_control"
                if not qualified:
                    raise RuntimeError("candidate nonfinite qualification gate: " + label)
                outcome = {m: {"successes": sum(int(r["success"]) for r in records if r["mission"] == m),
                               "numerical_failures": sum(int(r["numerical_failure"]) for r in records if r["mission"] == m),
                               "episodes": 128,
                               "actions": sum(r["length"] for r in records if r["mission"] == m)}
                           for m in ("old", "new")}
                results[label] = {"qualified": qualified, "finite_on_all_qualification": finite,
                                  "role": endpoint["role"], "policy_identity": identities[label],
                                  "load_summary": policy.load_summary, "state_seal": stable,
                                  "construction_cost": construction_cost, "counts": counts(policy),
                                  "outcomes": outcome, "probe_numerical_failures":
                                  sum(int(p["numerical_failure"]) for p in probe_meta)}
                dump(endpoint_dir / "RESULT.json", results[label])
                PROGRESS["completed_endpoints"].append(label)
            finally:
                dump(endpoint_dir / "FINAL_COUNTERS.json", counts(policy))
                for handle in getattr(policy, "handles", []):
                    handle.remove()
            current = None
            del policy
        # Independent inputs and exact imported-byte contract remain unchanged.
        _, _, final_manifest_sha = pinned_inputs(root)
        if final_manifest_sha != manifest_sha:
            raise RuntimeError("input manifest changed")
        dump(OUT / "ORIGINAL_ENGINE_BRIDGE.json", bridge)
        if len(bridge) != 4 or PROGRESS["extra_bridge_episodes"] != 4:
            raise RuntimeError("original bridge count")
        if PROGRESS["probe_attempts"] > 1515 or PROGRESS["episodes_completed"] > 3840:
            raise RuntimeError("qualification work budget")
        budget()
        dump(OUT / "RESULT.json",
             {"schema": "hepta.babyai.single-row.qualification.v1", "status": "complete",
              "endpoints": results, "progress": PROGRESS, "identity_aliases": aliases,
              "all_15_labels_qualified": len(results) == 15,
              "training_steps": 0, "final_test_worlds": 0, "parameter_edits": 0,
              "no_backend_or_weight_selection_from_development_results": True,
              "CPU_seconds": time.process_time()-START_CPU, "wall_seconds": time.perf_counter()-START_WALL,
              "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "runtime_identity_sha256": digest(runtime_raw), "manifest_sha256": manifest_sha,
              "cost_scope": "From early stdlib entry; NumPy/Torch imports, construction, all success/failure forwards, guards, original bridge, artifact serialization included. Parent setup/inventory/packaging and native provider control costs are separate."})
        print(json.dumps({"status": "complete", "endpoints": len(results), "progress": PROGRESS}), flush=True)
    except BaseException:
        if current is not None:
            PROGRESS["partial_endpoint"] = current[0]
            PROGRESS["partial_endpoint_counts"] = counts(current[1])
        raise


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if OWNED:
            dump(OUT / "FAILURE.json", {"status": "FAILED_QUALIFICATION",
                 "exception_type": type(exc).__name__, "message": str(exc),
                 "progress": PROGRESS, "CPU_seconds": time.process_time()-START_CPU,
                 "wall_seconds": time.perf_counter()-START_WALL,
                 "new_optimizer_steps": 0, "new_final_worlds": 0,
                 "automatic_retry": False})
        traceback.print_exc()
        raise SystemExit(2)
