"""Fixed fc-only counterfactual; original epsilon, two dtypes, no training or retries."""

import contextlib
import ctypes
import hashlib
import importlib.abc
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import resource
import shutil
import sys
import time
from fractions import Fraction

START_CPU, START_WALL = time.process_time(), time.monotonic()
HERE = Path(__file__).resolve().parent
OUT = HERE / "execution_v1"
OWNED = False
EVENTS = None
PHASES = {}
ACTIVE_PHASE = None
RUNNERS = {}
COUNTS = {"positive_bounds": 0, "exact_dot_checks": 0, "models_constructed": 0,
          "qualification_requested": 0, "qualification_returned": 0,
          "ln_audit_requested": 0, "ln_audit_returned": 0,
          "episode_batches_started": 0, "episodes_completed": 0}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    return digest.hexdigest()


def write_bytes(name, data):
    with (OUT / name).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    assert (OUT / name).read_bytes() == data
    return {"bytes": len(data), "sha256": sha(data)}


def write(name, value):
    return write_bytes(name, (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


def event(stage, **fields):
    EVENTS.write(json.dumps({"stage": stage, "unix": time.time(), **fields}, sort_keys=True, allow_nan=False) + "\n")
    EVENTS.flush()
    os.fsync(EVENTS.fileno())


def budget():
    if time.monotonic() - START_WALL > P["budget"]["total_wall_seconds"]:
        raise TimeoutError("frozen total wall budget")
    if ACTIVE_PHASE is not None:
        row = PHASES[ACTIVE_PHASE]
        limit = P["budget"].get(ACTIVE_PHASE + "_cpu_seconds")
        if limit is not None and time.process_time() - row["start_CPU"] > limit:
            raise TimeoutError("frozen phase CPU budget: " + ACTIVE_PHASE)


@contextlib.contextmanager
def phase(name):
    global ACTIVE_PHASE
    assert ACTIVE_PHASE is None and name not in PHASES
    ACTIVE_PHASE = name
    row = PHASES[name] = {"start_CPU": time.process_time(), "start_wall": time.monotonic()}
    event("phase_start", name=name)
    try:
        yield
        budget()
    finally:
        row["CPU_seconds"] = time.process_time() - row["start_CPU"]
        row["wall_seconds"] = time.monotonic() - row["start_wall"]
        event("phase_end", name=name, CPU_seconds=row["CPU_seconds"], wall_seconds=row["wall_seconds"])
        ACTIVE_PHASE = None


def cost():
    phases = {name: {k: v for k, v in row.items() if not k.startswith("start_")}
              for name, row in PHASES.items()}
    total = time.process_time() - START_CPU
    return {"process_CPU_seconds": total, "process_wall_seconds": time.monotonic() - START_WALL,
            "phases": phases, "CPU_outside_phases_seconds": total - sum(r.get("CPU_seconds", 0) for r in phases.values()),
            "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "excluded": ["Python process startup before standard-library imports", "source preparation/format/Git",
                         "remote transport", "later evidence packaging"]}


def load_npz(data):
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        return {name: np.ascontiguousarray(archive[name]) for name in archive.files}


def save_npz(name, arrays):
    data = io.BytesIO()
    np.savez_compressed(data, **arrays)
    receipt = write_bytes(name, data.getvalue())
    actual = load_npz((OUT / name).read_bytes())
    assert set(actual) == set(arrays)
    for key, value in arrays.items():
        assert actual[key].dtype == value.dtype and actual[key].shape == value.shape
        assert actual[key].tobytes() == value.tobytes(), (name, key)
    return receipt


def summary(array):
    finite = np.isfinite(array)
    values = np.abs(array[finite].astype(np.float64))
    tiny = np.finfo(array.dtype).tiny
    return {"dtype": str(array.dtype), "shape": list(array.shape), "words": int(array.size),
            "nonfinite": int((~finite).sum()), "max_abs_finite": float(values.max(initial=0)),
            "nonzero_subnormal": int(((np.abs(array) > 0) & (np.abs(array) < tiny)).sum())}


def comparison(a, b):
    assert a.shape == b.shape
    finite = bool(np.isfinite(a).all() and np.isfinite(b).all())
    same_dtype = a.dtype == b.dtype
    word_type = np.uint32 if a.dtype == np.float32 else np.uint16
    return {"finite": finite, "all_words_equal": same_dtype and a.tobytes() == b.tobytes(),
            "different_words": int((a.view(word_type) != b.view(word_type)).sum()) if same_dtype else None,
            "max_abs_difference": float(np.max(np.abs(a.astype(np.float64) - b.astype(np.float64)), initial=0)) if finite else None,
            "argmax_mismatches": int((a.argmax(1) != b.argmax(1)).sum()) if finite else None}


def official_modules(parent):
    work = Path(parent["work"]) / "official"
    captured = {}
    for relative, expected in parent["official_source_pins"].items():
        data = (work / relative).read_bytes()
        assert sha(data) == expected, relative
        if relative.endswith(".py"):
            parts = Path(relative).with_suffix("").parts
            package = parts[-1] == "__init__"
            name = ".".join(parts[:-1] if package else parts)
            captured[name] = (data, work / relative, package)
    assert not any(n == "weightcode" or n.startswith("weightcode.") for n in sys.modules)

    class FrozenOfficial(importlib.abc.MetaPathFinder, importlib.abc.Loader):
        def find_spec(self, fullname, path=None, target=None):
            if fullname in captured:
                _, source, package = captured[fullname]
                return importlib.util.spec_from_loader(fullname, self, origin=str(source), is_package=package)
            return None

        def create_module(self, spec):
            return None

        def exec_module(self, module):
            data, source, package = captured[module.__spec__.name]
            module.__file__ = str(source)
            if package:
                module.__path__ = [str(source.parent)]
            exec(compile(data, str(source), "exec"), module.__dict__)

    finder = FrozenOfficial()
    sys.meta_path.insert(0, finder)
    from weightcode.data import e14
    from weightcode.models import e14_policy
    from weightcode.common.identity import params_sha256
    for name, module in sys.modules.items():
        if name == "weightcode" or name.startswith("weightcode."):
            assert name in captured and module.__loader__ is finder
    return e14, e14_policy, params_sha256


class Runner:
    def __init__(self, name, params, dtype, eps, module):
        self.name, self.last, self.stages, self.current = name, {}, {}, None
        self.counts = {"requested_calls": 0, "returned_calls": 0, "returned_rows": 0,
                       "finite_calls": 0, "CPU_seconds": 0.0, "wall_seconds": 0.0}
        self.digest = hashlib.sha256()
        self.first_nonfinite = None
        self.model = module.build_policy(module.config_from_params(params), params, dtype=dtype)
        COUNTS["models_constructed"] += 1
        assert self.model.ln.eps.hex() == P["implementation"]["original_epsilon_hex"]
        self.model.ln.eps = eps
        for name, tensor in self.model.state_dict().items():
            actual = tensor.detach().cpu().numpy()
            wanted = params[name].astype(np.float16 if dtype == torch.float16 else np.float32)
            assert actual.dtype == wanted.dtype and actual.shape == wanted.shape and actual.tobytes() == wanted.tobytes()
            assert np.isfinite(actual).all()
        self.model.fc.register_forward_pre_hook(lambda module, args: self.capture("pre_fc", args[0]))
        self.model.fc.register_forward_hook(lambda module, args, out: self.capture("pre_ln", out))
        self.model.ln.register_forward_hook(lambda module, args, out: self.capture("post_ln", out))

    def capture(self, stage, tensor):
        value = tensor.detach().cpu().numpy().copy()
        self.last[stage] = value
        s = summary(value)
        row = self.stages.setdefault(stage, {"calls": 0, "words": 0, "nonfinite": 0, "max_abs_finite": 0.0})
        row["calls"] += 1
        row["words"] += s["words"]
        row["nonfinite"] += s["nonfinite"]
        row["max_abs_finite"] = max(row["max_abs_finite"], s["max_abs_finite"])

    def __call__(self, x):
        budget()
        self.current = np.ascontiguousarray(x, dtype=np.int64)
        self.last = {}
        self.counts["requested_calls"] += 1
        cpu, wall = time.process_time(), time.monotonic()
        try:
            with torch.inference_mode():
                logits = self.model(torch.from_numpy(self.current)).detach().cpu().numpy().copy()
            assert logits.shape == (len(x), 7)
            self.capture("logits", torch.from_numpy(logits))
            self.counts["returned_calls"] += 1
            self.counts["returned_rows"] += len(x)
            finite = all(np.isfinite(value).all() for value in self.last.values())
            self.digest.update(self.current.tobytes())
            self.digest.update(logits.tobytes())
            if finite:
                self.counts["finite_calls"] += 1
            elif self.first_nonfinite is None:
                self.first_nonfinite = {"call": self.counts["requested_calls"],
                                        "stages": {s: summary(v) for s, v in self.last.items()}}
                bad_rows = np.unique(np.concatenate([np.flatnonzero(~np.isfinite(v).reshape(len(x), -1).all(1))
                                                     for v in self.last.values()]))[:16]
                keep = {"bad_row_indices": bad_rows, "inputs": self.current[bad_rows],
                        **{s: v[bad_rows] for s, v in self.last.items()}}
                save_npz(self.name + "__FIRST_NONFINITE.npz", keep)
            if not finite and ACTIVE_PHASE == "development":
                raise FloatingPointError(self.name + " critical activation/logit nonfinite")
            return logits
        finally:
            self.counts["CPU_seconds"] += time.process_time() - cpu
            self.counts["wall_seconds"] += time.monotonic() - wall

    def record(self):
        return {"counts": self.counts, "stages": self.stages, "trajectory_sha256": self.digest.hexdigest(),
                "first_nonfinite": self.first_nonfinite}


def cache_audit(runner):
    u = np.ascontiguousarray(runner.last["pre_ln"])
    COUNTS["ln_audit_requested"] += 1
    cpu, wall = time.process_time(), time.monotonic()
    with torch.inference_mode():
        result = torch.ops.aten.native_layer_norm.default(torch.from_numpy(u), [256], runner.model.ln.weight,
                                                         runner.model.ln.bias, runner.model.ln.eps)
    arrays = {name: tensor.detach().cpu().numpy().copy() for name, tensor in zip(("output", "mean", "rstd"), result)}
    COUNTS["ln_audit_returned"] += 1
    independent_var = np.var(u.astype(np.float64), axis=1)
    finite = all(np.isfinite(value).all() for value in arrays.values())
    record = {"arrays": {name: summary(value) for name, value in arrays.items()}, "all_finite": bool(finite),
              "output_words_equal_module": arrays["output"].tobytes() == runner.last["post_ln"].tobytes(),
              "independent_F64_centered_variance_nonnegative_finite": bool(np.isfinite(independent_var).all() and np.all(independent_var >= 0)),
              "kernel_internal_variance": "Not directly exposed. Nonnegative finite float variance remains a source-bound premise; actual caches are measured.",
              "CPU_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - wall}
    return arrays, record


def finish(status, **fields):
    result = {"status": status, "source_sha256": sha(Path(__file__).read_bytes()), "protocol_sha256": sha(PB),
              "counts": COUNTS, "runners": {name: runner.record() for name, runner in RUNNERS.items()},
              "cost": cost(), "new_training_steps": 0, "new_gradient_calls": 0, "new_seed_draws": 0,
              "new_independent_worlds": 0, "final1024_accessed": False, "adopted": False, **fields}
    write("RESULT.json", result)
    EVENTS.close()
    manifest = {p.name: {"bytes": p.stat().st_size, "sha256": file_sha(p)} for p in sorted(OUT.iterdir()) if p.is_file()}
    assert sum(row["bytes"] for row in manifest.values()) < P["budget"]["artifact_cap_bytes"]
    receipt = write("MANIFEST.json", {"status": "COMPLETE", "members": manifest,
                                      "not_self_listed": ["MANIFEST.json", "COMPLETE.json"]})
    final_cost = cost()
    write("COMPLETE.json", {"status": status, "manifest": receipt, "cost_through_manifest": final_cost,
                             "post_result_CPU_seconds": final_cost["process_CPU_seconds"] - result["cost"]["process_CPU_seconds"],
                             "remaining_excluded_work": "Serialize this final receipt and print summary; transport and later packaging are separate."})
    print(json.dumps({"status": status, "counts": COUNTS, "cost_through_manifest": final_cost, "summary": fields.get("summary")}, sort_keys=True), flush=True)


def restore_patch(candidate, patch, records, kind):
    restored = {name: value.copy() for name, value in candidate.items()}
    changed = 0
    for row in reversed(records):
        name = row["name"] if kind == "epsilon" else row["tensor"]
        prefix = row["prefix"] if kind == "epsilon" else row["key"]
        ix = patch[prefix + ("__index" if kind == "epsilon" else "_indices")]
        old = patch[prefix + ("__old" if kind == "epsilon" else "_before")]
        new = patch[prefix + ("__new" if kind == "epsilon" else "_after")]
        assert ix.dtype == old.dtype == new.dtype == np.uint32
        assert ix.ndim == 1 and len(ix) == len(old) == len(new)
        assert len(ix) == 0 or (int(ix.max()) < restored[name].size and np.all(ix[1:] > ix[:-1]))
        words = restored[name].view(np.uint32).ravel()
        assert words[ix].tobytes() == new.tobytes()
        words[ix] = old
        changed += len(ix)
    return restored, changed


def main():
    global OWNED, EVENTS, P, PB, np, torch
    assert sys.flags.optimize == 0 and sys.byteorder == "little"
    rounding = ctypes.CDLL(None).fegetround
    rounding.restype = ctypes.c_int
    assert rounding() == 0
    PB = (HERE / "PROTOCOL.json").read_bytes()
    P = json.loads(PB)
    assert P["execution_authorized"] is True and sha(Path(__file__).read_bytes()) == P["source_sha256"]
    freeze = json.loads((HERE / "SOURCE_FREEZE.json").read_bytes())
    for name, expected in freeze["files"].items():
        assert file_sha(HERE / name) == expected, name
    assert freeze["git_readback_all_files_equal"] is True
    OUT.mkdir(exist_ok=False)
    OWNED = True
    EVENTS = (OUT / "EVENTS.jsonl").open("x")
    write("EXECUTION_INTENT.json", {"started_unix": time.time(), "freeze": freeze, "automatic_replay": False,
                                   "posthoc_development_ablation": True, "new_selection_optimization": False})
    assert shutil.disk_usage(HERE).free >= P["budget"]["min_free_bytes"]
    resource.setrlimit(resource.RLIMIT_CPU, (220, 230))
    with phase("imports"):
        import numpy as np
        import torch
        from threadpoolctl import threadpool_info, threadpool_limits
    with phase("setup"):
        for name in P["implementation"]["thread_environment"]:
            assert os.environ.get(name) == "1", name
        assert sys.version.startswith(P["environment"]["python_prefix"])
        assert np.__version__ == P["environment"]["numpy"] and torch.__version__ == P["environment"]["torch"]
        assert torch.version.git_version == P["environment"]["torch_git"]
        limiter = threadpool_limits(limits=1)
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.backends.mkldnn.enabled = False
        torch._C._set_cpu_allow_fp16_reduced_precision_reduction(False)
        torch.use_deterministic_algorithms(True)
        assert not torch._C._get_cpu_allow_fp16_reduced_precision_reduction()
        assert torch.get_num_threads() == torch.get_num_interop_threads() == 1
        pools = threadpool_info()
        assert pools and all(row["num_threads"] == 1 for row in pools)
        epsroot = Path(P["implementation"]["epsilon_root"])
        gauge_root = epsroot.parent
        for item in P["inputs"]:
            path = Path(item["path"])
            assert path.stat().st_size == item["bytes"] and file_sha(path) == item["sha256"], item["path"]
        parent_bytes = (gauge_root / "DIAGNOSTIC_PROTOCOL.json").read_bytes()
        assert sha(parent_bytes) == P["parent_protocol_sha256"]
        parent = json.loads(parent_bytes)
        environment = json.loads((epsroot / "CPU_ENVIRONMENT_READONLY.json").read_bytes())
        assert file_sha(environment["kernel_binary"]["path"]) == P["environment"]["kernel_sha256"]
        assert file_sha(torch._C.__file__) == environment["binding_binary"]["sha256"]
        data_module, model_module, canonical = official_modules(parent)
        old_eps = float.fromhex(P["implementation"]["original_epsilon_hex"])
        assert model_module.LN_EPS.hex() == old_eps.hex()
        candidate_bytes = (epsroot / "execution_v1/CANDIDATE_F32.npz").read_bytes()
        assert sha(candidate_bytes) == P["fixed_choice"]["candidate_f32_npz_sha256"]
        params = load_npz(candidate_bytes)
        assert len(params) == 20 and all(a.dtype == np.float32 and np.isfinite(a).all() for a in params.values())
        coupled_seal = json.loads((epsroot / "execution_v1/CANDIDATE_SEAL.json").read_bytes())
        assert coupled_seal["k"] == P["fixed_choice"]["k"] == 5
        assert canonical(params) == coupled_seal["after_canonical"]
        gauge = load_npz((gauge_root / "qualify/GAUGE_ONLY_MODEL.npz").read_bytes())
        eps_patch = load_npz((epsroot / "execution_v1/PATCH_WORDS.npz").read_bytes())
        restored_gauge, current_patch_words = restore_patch(params, eps_patch, coupled_seal["records"], "epsilon")
        for name in params:
            assert restored_gauge[name].tobytes() == gauge[name].tobytes()
        gauge_manifest = json.loads((gauge_root / "qualify/PATCH_MANIFEST.json").read_bytes())
        gauge_patch = load_npz((gauge_root / "qualify/PATCH_WORDS.npz").read_bytes())
        restored_original, prior_patch_words = restore_patch(restored_gauge, gauge_patch, gauge_manifest["changes"], "gauge")
        published_path = Path(P["implementation"]["published_checkpoint_path"])
        published_bytes = published_path.read_bytes()
        published = load_npz(published_bytes)
        for name in params:
            assert restored_original[name].tobytes() == published[name].tobytes()
        assert canonical(restored_original) == parent["published_canonical_sha256"]
        changed_original = sum(int((params[n].view(np.uint32) != published[n].view(np.uint32)).sum()) for n in params)
        coupled_arrays = load_npz((epsroot / "execution_v1/QUALIFICATION_ARRAYS.npz").read_bytes())
        original_logits = load_npz((gauge_root / "qualify/PROBE_LOGITS.npz").read_bytes())["gauge_t32"]
        x = load_npz((gauge_root / "qualify/PROBE_INPUTS.npz").read_bytes())["x"]
        assert x.dtype == np.int64 and x.shape == (101, 197)
        write("ENVIRONMENT.json", {"python": sys.version, "numpy": np.__version__, "torch": torch.__version__,
                                   "torch_git": torch.version.git_version, "threadpools": pools, "rounding_mode": rounding(),
                                   "torch_threads": 1, "torch_interop_threads": 1, "mkldnn": False,
                                   "CPU_fp16_reduced_precision_reduction": False, "deterministic": True,
                                   "environment_versions": data_module.environment_versions(),
                                   "CPU_capability": torch.backends.cpu.get_cpu_capability(), "build": torch.__config__.show(),
                                   "kernel_sha256": P["environment"]["kernel_sha256"]})
    with phase("seal_and_inverse"):
        copied = write_bytes("CANDIDATE_F32_IDENTICAL_COPY.npz", candidate_bytes)
        backup = write_bytes("PUBLISHED_ORIGINAL_BACKUP.npz", published_bytes)
        restored = {"gauge": save_npz("INVERSE_TO_GAUGE.npz", restored_gauge),
                    "published": save_npz("INVERSE_TO_PUBLISHED.npz", restored_original)}
        seal = {"profile_id": P["profile_id"], "source_commit": freeze["commit"], "fixed_k": 5,
                "candidate_weights_identical_to_completed_coupled_profile": True, "candidate": copied,
                "original_backup": backup, "inverse_archives": restored,
                "epsilon_hex": old_eps.hex(), "epsilon_changed_from_original": False,
                "architecture_constants_changed_from_original": False,
                "candidate_canonical": canonical(params), "gauge_canonical": canonical(gauge),
                "published_canonical": canonical(published), "inverse_all20_tensors_to_gauge_equal": True,
                "inverse_chain_all20_tensors_to_published_equal": True, "epsilon_patch_words": current_patch_words,
                "prior_gauge_patch_words": prior_patch_words, "candidate_changed_words_vs_published": changed_original,
                "new_weight_candidates_generated": 0, "new_model_forwards_before_seal": 0,
                "selection_rule_changed": False, "posthoc_development_ablation": True}
        receipt = write("CANDIDATE_SEAL.json", seal)
        event("candidate_sealed", sha256=receipt["sha256"])
    with phase("construction"):
        RUNNERS["fc_only_t32"] = Runner("fc_only_t32", params, torch.float32, old_eps, model_module)
        RUNNERS["fc_only_t16"] = Runner("fc_only_t16", params, torch.float16, old_eps, model_module)
    qualifications, arrays = {}, {}
    with phase("qualification"):
        for name, runner in RUNNERS.items():
            COUNTS["qualification_requested"] += 1
            event("qualification_start", model=name)
            logits = runner(x)
            COUNTS["qualification_returned"] += 1
            save_npz(name + "__PROBE_STAGES.npz", runner.last)
            for stage, value in runner.last.items():
                arrays[name + "__" + stage] = value.copy()
            cache_arrays, cache = cache_audit(runner)
            arrays.update({name + "__cache_" + key: value for key, value in cache_arrays.items()})
            archive = "profile_t32" if name.endswith("t32") else "profile_t16"
            pre_fc_equal = runner.last["pre_fc"].tobytes() == coupled_arrays[archive + "__pre_fc"].tobytes()
            pre_ln_equal = runner.last["pre_ln"].tobytes() == coupled_arrays[archive + "__pre_ln"].tobytes()
            finite = all(np.isfinite(value).all() for value in runner.last.values())
            qualifies = finite and pre_fc_equal and pre_ln_equal and cache["all_finite"] and cache["output_words_equal_module"]
            vs_original = comparison(original_logits, logits)
            if name.endswith("t32"):
                qualifies = qualifies and vs_original["argmax_mismatches"] == 0
            qualifications[name] = {"qualified": bool(qualifies), "all_critical_and_logits_finite": bool(finite),
                                    "pre_fc_words_equal_coupled": pre_fc_equal, "pre_ln_words_equal_coupled": pre_ln_equal,
                                    "logits_vs_original_F32": vs_original,
                                    "logits_vs_coupled_same_dtype": comparison(coupled_arrays[archive + "__logits"], logits),
                                    "post_ln_vs_coupled_same_dtype": comparison(coupled_arrays[archive + "__post_ln"], runner.last["post_ln"]),
                                    "stages": {stage: summary(value) for stage, value in runner.last.items()}, "cache": cache}
            event("qualification_complete", model=name, qualified=bool(qualifies))
        save_npz("QUALIFICATION_ARRAYS.npz", arrays)
        eligible = all(row["qualified"] for row in qualifications.values())
        write("QUALIFICATION.json", {"both_cells_qualified_for_development": bool(eligible), "cells": qualifications})
    if not eligible:
        finish("QUALIFICATION_REJECTED_NO_DEVELOPMENT", summary={"qualifications": qualifications}, seal=seal)
        return
    outcomes, all_outcomes = {}, {}
    with phase("development"):
        reference_info = P["development"]["reference"]
        refbytes = Path(reference_info["path"]).read_bytes()
        assert sha(refbytes) == reference_info["sha256"]
        reference = load_npz(refbytes)
        coupled_outcomes = load_npz((epsroot / "execution_v1/DEVELOPMENT_PER_EPISODE.npz").read_bytes())
        seeds = np.arange(4100000, 4100128, dtype=np.int64)
        for name, runner in RUNNERS.items():
            outcomes[name] = {}
            for mission in ("old", "new"):
                budget()
                event("development_start", model=name, mission=mission, episodes=128)
                COUNTS["episode_batches_started"] += 1
                cpu, wall = time.process_time(), time.monotonic()
                rr = data_module.rollouts(runner, mission, seeds).as_arrays()
                assert np.array_equal(rr["seeds"], seeds)
                ref = {field: reference["published_native__" + mission + "__" + field] for field in rr}
                coupled = {field: coupled_outcomes[mission + "__" + field] for field in rr}
                for field in ("seeds", "article", "obj_type", "obj_color"):
                    assert np.array_equal(rr[field], ref[field]) and np.array_equal(rr[field], coupled[field])
                COUNTS["episodes_completed"] += len(seeds)
                success, old_success = rr["success"], ref["success"]
                previous = coupled["success"]
                row = {"successes": int(success.sum()), "reference_successes": int(old_success.sum()),
                       "coupled_half_successes": int(previous.sum()), "fixes": int((~old_success & success).sum()),
                       "breaks": int((old_success & ~success).sum()),
                       "fixes_vs_coupled_half": int((~previous & success).sum()), "breaks_vs_coupled_half": int((previous & ~success).sum()),
                       "total_actions": int(rr["length"].sum()),
                       "all_fields_equal_original_reference": all(np.array_equal(rr[f], ref[f]) for f in rr),
                       "all_fields_equal_coupled_half": all(np.array_equal(rr[f], coupled[f]) for f in rr),
                       "CPU_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - wall}
                outcomes[name][mission] = row
                all_outcomes.update({name + "__" + mission + "__" + field: value for field, value in rr.items()})
                save_npz(name + "__" + mission + "__PER_EPISODE.npz", rr)
                write(name + "__" + mission + "__OUTCOME.json", row)
                event("development_complete", model=name, mission=mission, **row)
        save_npz("DEVELOPMENT_PER_EPISODE.npz", all_outcomes)
    with phase("final_integrity"):
        for item in P["inputs"]:
            assert file_sha(Path(item["path"])) == item["sha256"], item["path"]
        for runner in RUNNERS.values():
            assert runner.model.ln.eps.hex() == old_eps.hex()
            for name, tensor in runner.model.state_dict().items():
                actual = tensor.detach().cpu().numpy()
                assert actual.tobytes() == params[name].astype(actual.dtype).tobytes()
        assert shutil.disk_usage(HERE).free >= P["budget"]["min_free_bytes"]
    quality = {name: row["old"]["breaks"] == 0 and row["new"]["successes"] >= 127 for name, row in outcomes.items()}
    finish("DISCLOSED_FIXED_EPSILON_ABLATION_COMPLETE", summary={"outcomes": outcomes, "fixed_quality_target_passed": quality},
           qualification=qualifications, seal=seal, original_and_coupled_artifacts_unchanged=True,
           no_new_exponent_search=True, original_architecture_constants_unchanged=True)

if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if OWNED:
            if EVENTS is not None and not EVENTS.closed:
                EVENTS.close()
            write("FAILURE.json", {"exception": type(exc).__name__, "message": str(exc), "cost": cost(),
                                   "counts": COUNTS, "runners": {n: r.record() for n, r in RUNNERS.items()},
                                   "automatic_replay": False, "new_training_steps": 0, "final1024_accessed": False})
        raise
