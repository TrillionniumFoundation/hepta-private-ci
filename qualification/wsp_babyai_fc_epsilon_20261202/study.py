"""One frozen fc/epsilon numerical profile; no training or outcome-driven retries."""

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


def select_exponent(params, z):
    assert z.dtype == np.float16 and z.shape == (101, 4096) and np.isfinite(z).all()
    u64, u32, m = Fraction(1, 2**53), Fraction(1, 2**24), 8194
    g64, g32 = m * u64 / (1 - m * u64), m * u32 / (1 - m * u32)
    assert g64 < Fraction(1, 2**39) and 1 / (1 - g64) < 1 + Fraction(1, 2**38)
    assert g32 < Fraction(1, 2**10)
    arrays, rows = {}, []
    for k in P["selection"]["candidate_exponents"]:
        budget()
        weight = np.ldexp(params["fc.weight"], -k).astype(np.float16)
        bias = np.ldexp(params["fc.bias"], -k).astype(np.float16)
        assert weight.shape == (256, 4096) and bias.shape == (256,)
        assert np.isfinite(weight).all() and np.isfinite(bias).all()
        COUNTS["positive_bounds"] += 1
        shat = np.abs(z.astype(np.float64)) @ np.abs(weight.astype(np.float64)).T + np.abs(bias.astype(np.float64))
        upper = np.nextafter(np.nextafter(shat * (1 + 2**-38), np.inf) * (1 + 2**-10), np.inf)
        assert np.isfinite(shat).all() and np.isfinite(upper).all() and np.all(shat >= 0)
        r, c = np.unravel_index(int(shat.argmax()), shat.shape)
        exact = sum((Fraction(float(a)) * abs(Fraction(float(b)))
                     for a, b in zip(np.abs(z[r]), weight[c])), Fraction(0)) + abs(Fraction(float(bias[c])))
        COUNTS["exact_dot_checks"] += 1
        assert exact <= Fraction(float(np.nextafter(shat[r, c] * (1 + 2**-38), np.inf)))
        assert exact * (1 + g32) <= Fraction(float(upper[r, c]))
        passed = bool(np.all(upper <= 32752))
        rows.append({"k": k, "passed": passed, "max_shat": float(shat.max()), "max_upper": float(upper.max()),
                     "maximizer_row_output": [int(r), int(c)], "exact_max_sum_numerator": str(exact.numerator),
                     "exact_max_sum_denominator": str(exact.denominator), "max_sum_float64": float(exact),
                     "finite_half_weights": True, "half_weight_sha256": sha(weight.tobytes()),
                     "half_bias_sha256": sha(bias.tobytes())})
        arrays[f"k{k}__shat"] = shat
        arrays[f"k{k}__upper"] = upper
        event("bound_complete", **rows[-1])
        if passed:
            return k, rows, arrays
    return None, rows, arrays


def materialize(params, k, canonical, original_bytes):
    candidate = {name: a.copy() for name, a in params.items()}
    patch, records = {}, []
    for name in ("fc.weight", "fc.bias"):
        candidate[name] = np.ldexp(params[name], -k)
        assert candidate[name].dtype == np.float32 and np.isfinite(candidate[name]).all()
        assert np.ldexp(candidate[name], k).tobytes() == params[name].tobytes(), (name, "power-two inverse")
    inverse = {name: a.copy() for name, a in candidate.items()}
    for i, name in enumerate(sorted(params)):
        a, b = params[name], candidate[name]
        index = np.flatnonzero(a.view(np.uint32).ravel() != b.view(np.uint32).ravel()).astype(np.uint32)
        if len(index):
            assert name in ("fc.weight", "fc.bias")
            prefix = f"p{i:02d}"
            old = a.view(np.uint32).ravel()[index].copy()
            new = b.view(np.uint32).ravel()[index].copy()
            patch.update({prefix + "__index": index, prefix + "__old": old, prefix + "__new": new})
            inverse[name].view(np.uint32).ravel()[index] = old
            records.append({"name": name, "prefix": prefix, "shape": list(a.shape), "words": int(len(index)),
                            "before_sha256": sha(a.tobytes()), "after_sha256": sha(b.tobytes())})
        assert inverse[name].tobytes() == a.tobytes()
    old_eps = float.fromhex(P["implementation"]["original_epsilon_hex"])
    new_eps = math.ldexp(old_eps, -2 * k)
    assert np.float32(new_eps) > 2**-31 and math.ldexp(new_eps, 2 * k).hex() == old_eps.hex()
    artifacts = {"backup": write_bytes("ORIGINAL_BACKUP.npz", original_bytes),
                 "candidate": save_npz("CANDIDATE_F32.npz", candidate),
                 "inverse": save_npz("INVERSE_WORDS.npz", inverse),
                 "patch": save_npz("PATCH_WORDS.npz", patch)}
    seal = {"k": k, "profile_id": P["profile_id"], "old_epsilon_hex": old_eps.hex(),
            "new_epsilon_hex": new_eps.hex(), "new_epsilon_f32": float(np.float32(new_eps)),
            "before_canonical": canonical(params), "after_canonical": canonical(candidate),
            "inverse_canonical": canonical(inverse), "inverse_all_20_tensors_equal": True,
            "records": records, "changed_words": sum(row["words"] for row in records), "artifacts": artifacts,
            "new_forward_calls_before_seal": 0, "selection_uses_task_labels_or_outcomes": False}
    assert len(params) == 20 and seal["inverse_canonical"] == seal["before_canonical"]
    receipt = write("CANDIDATE_SEAL.json", seal)
    event("candidate_sealed", sha256=receipt["sha256"], k=k)
    return candidate, new_eps, seal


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


def main():
    global OWNED, EVENTS, P, PB, np, torch
    assert sys.flags.optimize == 0 and sys.byteorder == "little"
    rounding = ctypes.CDLL(None).fegetround
    rounding.restype = ctypes.c_int
    assert rounding() == 0, "round-to-nearest runtime prerequisite"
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
    write("EXECUTION_INTENT.json", {"started_unix": time.time(), "freeze": freeze, "automatic_replay": False})
    assert shutil.disk_usage(HERE).free >= P["budget"]["min_free_bytes"]
    resource.setrlimit(resource.RLIMIT_CPU, (210, 220))
    with phase("environment_and_inputs"):
        import numpy as np
        import torch
        from threadpoolctl import threadpool_info, threadpool_limits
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
        assert pools and all(p["num_threads"] == 1 for p in pools)
        root = Path(P["implementation"]["parent_root"])
        parent_bytes = (root / "DIAGNOSTIC_PROTOCOL.json").read_bytes()
        assert sha(parent_bytes) == P["parent_protocol_sha256"]
        parent = json.loads(parent_bytes)
        for item in P["inputs"]:
            data = (root / item["file"]).read_bytes()
            assert len(data) == item["bytes"] and sha(data) == item["sha256"], item["file"]
        old_env = json.loads((root / "epsilon_profile_v1/CPU_ENVIRONMENT_READONLY.json").read_bytes())
        assert file_sha(old_env["kernel_binary"]["path"]) == P["environment"]["kernel_sha256"]
        assert file_sha(torch._C.__file__) == old_env["binding_binary"]["sha256"]
        data_module, model_module, canonical = official_modules(parent)
        original_bytes = (root / "qualify/GAUGE_ONLY_MODEL.npz").read_bytes()
        params = load_npz(original_bytes)
        assert canonical(params) == P["implementation"]["gauge_canonical_sha256"]
        assert all(a.dtype == np.float32 and np.isfinite(a).all() for a in params.values())
        saved_acts = load_npz((root / "qualify/PROBE_CRITICAL_ACTIVATIONS.npz").read_bytes())
        saved_logits = load_npz((root / "qualify/PROBE_LOGITS.npz").read_bytes())
        x = load_npz((root / "qualify/PROBE_INPUTS.npz").read_bytes())["x"]
        assert x.dtype == np.int64 and x.shape == (101, 197)
        write("ENVIRONMENT.json", {"python": sys.version, "numpy": np.__version__, "torch": torch.__version__,
                                   "torch_git": torch.version.git_version, "kernel_sha256": P["environment"]["kernel_sha256"],
                                   "threadpools": pools, "torch_threads": torch.get_num_threads(),
                                   "torch_interop_threads": torch.get_num_interop_threads(), "mkldnn": False,
                                   "CPU_fp16_reduced_precision_reduction": False, "deterministic": True,
                                   "environment_versions": data_module.environment_versions(),
                                   "CPU_capability": torch.backends.cpu.get_cpu_capability(), "rounding_mode": rounding(), "build": torch.__config__.show()})
    with phase("selection"):
        k, selection, bounds = select_exponent(params, saved_acts["gauge_t16__pre_fc"])
        save_npz("ABSOLUTE_BOUNDS.npz", bounds)
        write("SELECTION.json", {"selected_k": k, "rule": P["selection"]["rule"], "candidates": selection,
                                  "model_forward_calls": 0, "labels_or_outcomes_used": False})
    if k is None:
        finish("ABSTAIN_NO_EXPONENT_WITHIN_FIXED_BOUND", summary={"selection": selection})
        return
    with phase("materialization"):
        candidate, eps, seal = materialize(params, k, canonical, original_bytes)
    qualifications, arrays = {}, {}
    with phase("qualification"):
        for name, dtype in (("profile_t32", torch.float32), ("profile_t16", torch.float16)):
            runner = Runner(name, candidate, dtype, eps, model_module)
            RUNNERS[name] = runner
            COUNTS["qualification_requested"] += 1
            event("qualification_forward_start", model=name)
            logits = runner(x)
            COUNTS["qualification_returned"] += 1
            save_npz(name + "__PROBE_STAGES.npz", runner.last)
            for stage, value in runner.last.items():
                arrays[name + "__" + stage] = value.copy()
            cache_arrays, cache = cache_audit(runner)
            arrays.update({name + "__cache_" + s: v for s, v in cache_arrays.items()})
            baseline_name = "gauge_t32" if dtype == torch.float32 else "gauge_t16"
            pre_equal = runner.last["pre_fc"].tobytes() == saved_acts[baseline_name + "__pre_fc"].tobytes()
            finite = all(np.isfinite(v).all() for v in runner.last.values())
            qualifications[name] = {"all_critical_and_logits_finite": bool(finite), "pre_fc_words_equal_archive": pre_equal,
                                    "logits_vs_archived_F32": comparison(saved_logits["gauge_t32"], logits),
                                    "stages_vs_archived_F32": {s: comparison(saved_acts["gauge_t32__" + s], runner.last[s])
                                                                for s in ("pre_fc", "pre_ln", "post_ln")},
                                    "stages": {s: summary(v) for s, v in runner.last.items()}, "cache": cache}
            if dtype == torch.float16:
                qualifications[name]["fc_output_within_frozen_32752_bound"] = bool(np.all(np.abs(runner.last["pre_ln"].astype(np.float64)) <= 32752))
            event("qualification_forward_end", model=name, finite=bool(finite), pre_fc_equal=pre_equal)
        save_npz("QUALIFICATION_ARRAYS.npz", arrays)
        half, single = qualifications["profile_t16"], qualifications["profile_t32"]
        eligible = (half["all_critical_and_logits_finite"] and half["pre_fc_words_equal_archive"]
                    and half["fc_output_within_frozen_32752_bound"] and half["cache"]["all_finite"]
                    and half["cache"]["output_words_equal_module"] and single["all_critical_and_logits_finite"]
                    and single["pre_fc_words_equal_archive"] and single["cache"]["all_finite"]
                    and single["cache"]["output_words_equal_module"]
                    and single["logits_vs_archived_F32"]["argmax_mismatches"] == 0)
        write("QUALIFICATION.json", {"eligible_development": bool(eligible), "cells": qualifications})
    if not eligible:
        finish("QUALIFICATION_REJECTED_NO_DEVELOPMENT", summary={"selected_k": k, "qualification": qualifications}, seal=seal)
        return
    outcomes, all_outcomes = {}, {}
    with phase("development"):
        reference_info = P["development"]["reference"]
        reference_bytes = Path(reference_info["path"]).read_bytes()
        assert sha(reference_bytes) == reference_info["sha256"]
        reference = load_npz(reference_bytes)
        seeds = np.arange(4100000, 4100128, dtype=np.int64)
        for mission in P["development"]["missions"]:
            budget()
            event("development_start", mission=mission, episodes=128)
            COUNTS["episode_batches_started"] += 1
            cpu, wall = time.process_time(), time.monotonic()
            rr = data_module.rollouts(RUNNERS["profile_t16"], mission, seeds).as_arrays()
            assert np.array_equal(rr["seeds"], seeds)
            ref = {field: reference["published_native__" + mission + "__" + field] for field in rr}
            for field in ("seeds", "article", "obj_type", "obj_color"):
                assert np.array_equal(rr[field], ref[field]), (mission, field)
            COUNTS["episodes_completed"] += len(seeds)
            success, old = rr["success"], ref["success"]
            outcomes[mission] = {"successes": int(success.sum()), "reference_successes": int(old.sum()),
                                 "fixes": int((~old & success).sum()), "breaks": int((old & ~success).sum()),
                                 "total_actions": int(rr["length"].sum()),
                                 "all_fields_equal_reference": all(np.array_equal(rr[f], ref[f]) for f in rr),
                                 "CPU_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - wall}
            all_outcomes.update({mission + "__" + name: value for name, value in rr.items()})
            save_npz(mission + "__PER_EPISODE.npz", rr)
            write(mission + "__OUTCOME.json", outcomes[mission])
            event("development_end", mission=mission, **outcomes[mission])
        save_npz("DEVELOPMENT_PER_EPISODE.npz", all_outcomes)
    with phase("final_integrity"):
        assert file_sha(root / "qualify/GAUGE_ONLY_MODEL.npz") == sha(original_bytes)
        for runner in RUNNERS.values():
            assert runner.model.ln.eps.hex() == eps.hex()
            for name, tensor in runner.model.state_dict().items():
                actual = tensor.detach().cpu().numpy()
                assert actual.tobytes() == candidate[name].astype(actual.dtype).tobytes()
        assert shutil.disk_usage(HERE).free >= P["budget"]["min_free_bytes"]
    quality = outcomes["old"]["breaks"] == 0 and outcomes["new"]["successes"] >= outcomes["new"]["reference_successes"]
    finish("DISCLOSED_DEVELOPMENT_COMPLETE", summary={"selected_k": k, "outcomes": outcomes,
                                                      "fixed_quality_target_passed": quality},
           qualification=qualifications, seal=seal, original_weights_unchanged=True)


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
