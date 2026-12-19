#!/usr/bin/env python3
"""One fixed natural36 artifact read; no Torch, generator, training, or RNG."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import types
import zipfile

START = time.monotonic()
DEADLINE = START + 30
MIB = 1024 * 1024
MANIFEST = (1650, "abd0bedbe4b74e8459e9e819ae36164f9084e159d000694eb56e76f570eee153")
RESULT = (83278, "86facfde1fb698b71768d0862239fb775e2279f433b0d3295bfa5c72d60b9819")
METRIC = (3780, "0b2b849311a8accebd3f52ac694d6d48ed96b15275364563f18217bf39e4e67e")
SEEDS, POSTS, STEPS = (1011101, 1011102, 1011103), ("mean", "sampled"), (1, 7, 25)
CONTEXTS = ("matched", "cyclic_shift_1")
FIELDS = ("generated_standardized", "reconstructed_raw_float64", "standardized_mse",
          "raw_target_cosine", "gallery_cosine", "gallery_defined", "gallery_order",
          "target_defined", "target_rank", "shifted_context_rank", "recall_at_1",
          "recall_at_3", "reciprocal_rank", "standardized_norm", "raw_norm")
EFFECTS = ("mse_reduction", "raw_target_cosine_gain", "recall_at_1_gain",
           "recall_at_3_gain", "reciprocal_rank_gain")
EXPECTED_FILES = {"inputs.npz", "outputs.npz", "noises.npz", "paired_effects.npz",
                  "clip_weight_bindings.json", "muni_weight_bindings.json", "image_metadata.json",
                  "executed_ledger.json", "result.json", "progress.json"}
SEEN = {}
np = None
PHASE = (5614, "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def guard():
    if time.monotonic() > DEADLINE:
        raise TimeoutError("Read-only analysis deadline exceeded")

def digest(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()

def read(path, expected=None):
    guard()
    path = Path(path)
    require(not path.is_symlink(), "No symlink input")
    with path.open("rb") as f:
        a = os.fstat(f.fileno())
        require(stat.S_ISREG(a.st_mode) and a.st_size <= 8 * MIB, "Regular bounded input")
        raw = f.read(8 * MIB + 1)
        b = os.fstat(f.fileno())
    sig = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    require(sig(a) == sig(b) and len(raw) == a.st_size, "Input stable during read")
    if expected is not None:
        require(digest(raw) == tuple(expected), "Bytes/SHA mismatch: " + str(path))
    SEEN[str(path.resolve())] = digest(raw)
    require(sum(x[0] for x in SEEN.values()) <= 16 * MIB, "All read inputs <= 16 MiB")
    guard()
    return raw

def decode(raw):
    def pairs(items):
        value = {}
        for k, v in items:
            require(k not in value, "Duplicate JSON key")
            value[k] = v
        return value
    def real(s):
        v = float(s)
        require(math.isfinite(v), "Nonfinite JSON")
        return v
    def reject(s):
        raise ValueError("Nonfinite JSON: " + s)
    return json.loads(raw, object_pairs_hook=pairs, parse_float=real, parse_constant=reject)

def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [clean(v) for v in x]
    if np is not None and isinstance(x, (np.ndarray, np.generic)):
        return clean(x.tolist())
    return None if isinstance(x, float) and not math.isfinite(x) else x

def arrays(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        es = z.infolist()
        require(len(es) <= 1024 and len({e.filename for e in es}) == len(es), "NPZ member names/count")
        require(sum(e.file_size for e in es) <= 16 * MIB, "NPZ uncompressed cap")
        for e in es:
            mode = (e.external_attr >> 16) & 0xffff
            require(e.filename.endswith(".npy") and "/" not in e.filename and "\\" not in e.filename
                    and not e.filename.startswith(".") and not e.flag_bits & 1
                    and e.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and stat.S_IFMT(mode) in (0, stat.S_IFREG) and e.file_size <= 8 * MIB,
                    "Ordinary bounded NPY member")
        with np.load(io.BytesIO(raw), allow_pickle=False) as a:
            result = {k: a[k] for k in a.files}
    for k, v in result.items():
        require(v.dtype in (np.dtype("float32"), np.dtype("float64"), np.dtype("int64"),
                            np.dtype("bool"), np.dtype("uint8")) and v.size <= 2_000_000,
                "Numeric array domain: " + k)
    guard()
    return result

def same(a, b, label):
    a, b = np.asarray(a), np.asarray(b)
    require(a.shape == b.shape and a.dtype == b.dtype, "Shape/dtype " + label)
    ok = (np.allclose(a, b, rtol=1e-12, atol=1e-12, equal_nan=True)
          if a.dtype.kind == "f" else np.array_equal(a, b))
    require(bool(ok), "Original metric mismatch " + label)

def summary(got, expected, label):
    for k, v in expected.items():
        if isinstance(v, float):
            require(isinstance(got[k], (int, float)) and math.isfinite(got[k])
                    and math.isclose(got[k], v, rel_tol=1e-12, abs_tol=1e-12), label + "/" + k)
        else:
            require(got[k] == v and type(got[k]) is type(v), label + "/" + k)

def tensor_hash(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()

def analysis(a, report):
    global np
    require(sys.flags.isolated == 1 and sys.flags.optimize == 0, "Use -I -B without optimization")
    require(sys.platform.startswith("linux"), "Frozen ordinary Linux CPU profile")
    require(all(os.environ.get(k) == "1" for k in
                ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")),
            "One-thread environment before NumPy import")
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.nice(15 - os.getpriority(os.PRIO_PROCESS, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("Analysis alarm")))
    signal.alarm(max(1, math.ceil(DEADLINE - time.monotonic())))
    import numpy
    np = numpy
    require(np.__version__ == "2.4.6" and "torch" not in sys.modules, "Fixed NumPy; no Torch")
    m = decode(read(a.input / "artifact-manifest.json", MANIFEST))
    require(m["schema"] == "muni-natural-feature-science-manifest-v1" and m["complete"] is True
            and m["weights_bundled"] is False, "Fixed original manifest")
    files = {r["path"]: r for r in m["files"]}
    require(len(files) == 10 and set(files) == EXPECTED_FILES
            and set(p.name for p in a.input.iterdir()) == EXPECTED_FILES | {"artifact-manifest.json"},
            "Exactly the original ten files plus manifest")
    raw = {n: read(a.input / n, (r["bytes"], r["sha256"])) for n, r in files.items()}
    require(digest(raw["result.json"]) == RESULT, "Separately pinned original result")
    r = decode(raw["result.json"])
    report["original_result_complete"] = r["complete"]
    report["original_failures"] = r["failures"]
    report["original_manifest"] = m
    require(r["schema"] == "muni-natural-image-feature-quality-v1" and r["complete"] is True
            and r["training_steps"] == 0 and r["heldout_population_claim"] is False
            and r["model_selection"] is False and r["failures"] == [], "Original declared scope")
    metric_raw = read(a.metrics, METRIC)
    metric = types.ModuleType("frozen_natural36_metric")
    exec(compile(metric_raw, str(a.metrics), "exec"), metric.__dict__)
    report["array_read_attempted"] = True
    x, y, noise, paired = [arrays(raw[n]) for n in
                          ("inputs.npz", "outputs.npz", "noises.npz", "paired_effects.npz")]
    report["all_four_npz_loaded"] = True
    require((len(x), len(y), len(noise), len(paired)) == (14, 615, 12, 138), "Fixed NPZ counts")
    require(set(x) == {"preprocessed_images", "original_mean", "original_std", "raw_clip_features",
            "standardized_target", "posterior_encoded", "posterior_mean", "posterior_logvar"} |
            {f"seed{s}__{p}__context" for s in SEEDS for p in POSTS}, "Fourteen original inputs")
    require(set(noise) == {f"seed{s}__{n}" for s in SEEDS for n in ("flow_noise",
            "flow_generator_final_state", "posterior_epsilon", "posterior_generator_final_state")},
            "Twelve original noise/state records")
    grid = [(f"seed{s}_{p}_{c}_steps{n}", s, p, c, n)
            for s in SEEDS for p in POSTS for c in CONTEXTS for n in STEPS]
    require([z["key"] for z in r["rows"]] == [z[0] for z in grid], "All 36 ordered plans")
    base_names = ["identity_copy", "standardized_zero"] + [f"initial_noise_seed{s}" for s in SEEDS]
    require([z["name"] for z in r["baseline_rows"]] == base_names, "All five baselines")
    image_order = [z["name"] for z in decode(raw["image_metadata.json"])]
    require(image_order == ["astronaut.png", "camera.png", "chelsea.png", "clock_motion.png",
                            "coffee.png", "grass.png", "hubble_deep_field.jpg", "rocket.jpg"], "Fixed image order")
    for seed in SEEDS:
        same(x[f"seed{seed}__mean__context"], x["posterior_mean"], "Same posterior mean")
        require(noise[f"seed{seed}__flow_noise"].shape == (8, 1, 768)
                and noise[f"seed{seed}__posterior_epsilon"].shape == (8, 1, 768), "Saved noise geometry")
    allrows = r["rows"] + [dict(z, key="baseline_" + z["name"]) for z in r["baseline_rows"]]
    require(set(y) == {z["key"] + "__" + f for z in allrows for f in FIELDS}, "All 615 output keys")
    result, summaries = {}, []
    for z in allrows:
        key = z["key"]
        v = metric.evaluate(y[key + "__generated_standardized"], x["standardized_target"],
                            x["raw_clip_features"], x["original_mean"], x["original_std"])
        for name in FIELDS:
            same(y[key + "__" + name], v[name], key + "/" + name)
        s = metric.summarize(v)
        summary(z, s, key)
        result[key] = v
        summaries.append(dict(key=key, **s))
        guard()

    cursor, flow_mac = 0, 0
    require(len(r["input_integrity_checks"]) == 36, "All original before/after checks")
    ledger = decode(raw["executed_ledger.json"])
    trace = ledger["image_flow"]["trace"]
    for z, frozen, old in zip(r["rows"], grid, r["input_integrity_checks"]):
        key, seed, post, context, steps = frozen
        require((z["seed"], z["posterior"], z["context"], z["steps"]) == frozen[1:], "Grid fields")
        ctx = x[f"seed{seed}__{post}__context"]
        if context == "cyclic_shift_1":
            ctx = ctx[(np.arange(8) + 1) % 8]
        nh, ch = tensor_hash(noise[f"seed{seed}__flow_noise"]), tensor_hash(ctx)
        require(z["initial_noise_sha256"] == nh and z["context_sha256"] == ch
                and old["key"] == key and old["initial_noise_sha256_before"] == nh
                and old["initial_noise_sha256_after"] == nh and old["context_sha256_before"] == ch
                and old["context_sha256_after"] == ch and old["inputs_unchanged"] is True, "Paired input identity")
        expected_mac = steps * 8 * (69206016 + 68026368)
        require(z["batch_nfe"] == 2 * steps and z["dense_mac"] == expected_mac
                and z["flow_trace_start"] == cursor and z["flow_trace_stop"] == cursor + 2 * steps,
                "Per-plan NFE/MAC/trace")
        part = trace[cursor:cursor + 2 * steps]
        require(len(part) == 2 * steps
                and sum(t["context"] == "conditional" for t in part) == steps
                and sum(t["context"] == "unconditional_context_none" for t in part) == steps
                and all(t["context_sha256"] == (ch if t["context"] == "conditional" else None) for t in part),
                "Each recorded CFG call uses the declared context")
        cursor += 2 * steps
        flow_mac += expected_mac
    for z in r["baseline_rows"]:
        name = z["name"]
        expected = (x["standardized_target"] if name == "identity_copy" else
                    np.zeros_like(x["standardized_target"]) if name == "standardized_zero" else
                    noise["seed" + name.rsplit("seed", 1)[1] + "__flow_noise"][:, 0])
        same(y["baseline_" + name + "__generated_standardized"], expected, "Baseline " + name)
    rebuilt_pairs, rebuilt_summaries = {}, []
    for post in POSTS:
        for steps in STEPS:
            by_seed = []
            for seed in SEEDS:
                e = metric.paired(result[f"seed{seed}_{post}_matched_steps{steps}"],
                                  result[f"seed{seed}_{post}_cyclic_shift_1_steps{steps}"])
                by_seed.append(e)
                rebuilt_pairs.update({f"seed{seed}_{post}_steps{steps}__{k}": v for k, v in e.items()})
            for effect in EFFECTS:
                v = np.stack([e[effect] for e in by_seed]).mean(0)
                rebuilt_pairs[f"{post}_steps{steps}__{effect}__image_mean"] = v
                rebuilt_summaries.append({
                    "posterior": post, "steps": steps, "effect": effect,
                    "positive_means_matched_better": True, "image_order": image_order,
                    "image_means_across_three_noise_draws": clean(v),
                    "mean_over_images": float(v.mean()) if np.isfinite(v).all() else None,
                    "defined_images": int(np.isfinite(v).sum())})
    require(set(paired) == set(rebuilt_pairs), "Every frozen pair array present")
    for k, v in rebuilt_pairs.items():
        same(paired[k], v, k)
    require(len(r["paired_image_summaries"]) == 30, "Thirty paired image summaries")
    for got, expected in zip(r["paired_image_summaries"], rebuilt_summaries):
        require(all(got[k] == expected[k] for k in ("posterior", "steps", "effect", "image_order",
                    "positive_means_matched_better", "defined_images")), "Paired summary identity")
        same(np.asarray(got["image_means_across_three_noise_draws"], dtype=np.float64),
             np.asarray(expected["image_means_across_three_noise_draws"], dtype=np.float64), "Paired image values")
        summary(got, {"mean_over_images": expected["mean_over_images"]}, "Paired aggregate")
    clip, enc, flow = (ledger[k] for k in ("clip", "image_encoder", "image_flow"))
    require(clip["dense_mac"] == sum(t["mac"] for t in clip["events"]) == 648102150144
            and clip["calls"] == {"patch_conv": 1, "mlp_linear": 48, "attention": 24, "final_projection": 1},
            "Actual recorded CLIP MAC")
    require(enc["batch_calls"] == 1 and enc["linear_mac"] == 239075328
            and sum(t["mac"] for t in enc["layers"].values()) == enc["linear_mac"], "Encoder cost")
    require(cursor == len(trace) == flow["batch_calls"] == 792 and flow_mac == flow["linear_mac"] == 434752192512
            and sum(t["mac"] for t in flow["layers"].values()) == flow_mac, "All flow cost")
    for name, per in (("conditional", 69206016), ("unconditional_context_none", 68026368)):
        z = flow["contexts"][name]
        require(z["batch_calls"] == 396 and z["sample_calls"] == 3168 and z["mac"] == 3168 * per, "CFG cost")
    require(all(t["call"] == i + 1 and t["class_labels"] == [0] * 8 for i, t in enumerate(trace)), "Trace numbering/classes")
    expected_cost = {"neural_dense_mac": 1083093417984, "gallery_dense_mac": 2015232,
                     "total_counted_dense_mac": 1083095433216, "flow_batch_nfe": 792, "flow_sample_nfe": 6336}
    require(all(r["actual_cost"][k] == v == r["fixed_cost"][k] for k, v in expected_cost.items()),
            "Original actual and prospective whole cost")
    require(r["all_weights_unchanged"] is True and all(decode(raw[n])["weights_unchanged"] is True
            for n in ("clip_weight_bindings.json", "muni_weight_bindings.json")), "Bound producer weight flags")
    report.update(rows_and_baselines=summaries, paired_image_summaries=rebuilt_summaries,
                  per_seed_pairs={k: clean(v) for k, v in rebuilt_pairs.items()},
                  original_scope={k: r[k] for k in ("self_reconstruction", "pixel_output",
                      "heldout_population_claim", "model_selection", "replication_scope")},
                  actual_recorded_cost=expected_cost, artifact_integrity=True,
                  frozen_metric_reproduction=True, independent_metric_implementation=False,
                  metric_groups=41, paired_groups=18, paired_summaries=30,
                  actual_new_model_calls=0, actual_new_rng_calls=0, original_job_id="1a286f5a904-774e-3f92",
                  terminal_status_independently_parsed=False,
                  terminal_exit0_external_evidence="Root retains the original authoritative job status",
                  original_runtime=r["runtime"])

def save(path, value, cap, replace=False):
    data = (json.dumps(clean(value), ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()
    require(len(data) <= cap, "Own JSON byte cap")
    require(not path.is_symlink(), "Own output cannot be a symlink")
    with path.open("wb" if replace else "xb") as f:
        f.write(data)
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def child_main(a):
    report = {"schema": "natural36-readonly-array-review-v1", "complete": False,
              "array_read_attempted": False, "all_four_npz_loaded": False,
              "training_steps": 0, "new_model_calls": 0, "new_rng_calls": 0,
              "float_rtol": 1e-12, "float_atol": 1e-12,
              "tolerance_scope": "Posthoc engineering reproduction, not a new scientific threshold",
              "iid_population_claim": False, "originals_modified": False}
    target, cpu = a.output / "analysis.json", time.process_time()
    try:
        require(digest(read(Path(__file__)))[1] == a.source_sha256, "Reader source identity")
        analysis(a, report)
        report["complete"] = True
    except BaseException as error:
        report.update(complete=False, error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc(limit=12))
    finally:
        signal.alarm(0)
        before = dict(SEEN)
        try:
            for path, identity in before.items():
                read(path, identity)
            report["all_read_inputs_unchanged"] = True
            require("torch" not in sys.modules, "No Torch import")
            report["source_and_inputs"] = {k: {"bytes": v[0], "sha256": v[1]} for k, v in before.items()}
            report["numpy_version"] = None if np is None else np.__version__
            report["actual_limits"] = {"affinity": sorted(os.sched_getaffinity(0)),
                "nice": os.getpriority(os.PRIO_PROCESS, 0), "rlimit_cpu": resource.getrlimit(resource.RLIMIT_CPU),
                "rlimit_core": resource.getrlimit(resource.RLIMIT_CORE),
                "rlimit_as_observed_only": resource.getrlimit(resource.RLIMIT_AS)}
            report["cpu_seconds"] = time.process_time() - cpu
            report["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
            require(report["peak_rss_bytes"] <= 512 * MIB, "Observed worker RSS cap")
            guard()
        except BaseException as error:
            report.update(complete=False, finalization_error=type(error).__name__ + ": " + str(error))
        report["pre_publication_elapsed_seconds"] = time.monotonic() - START
        save(target, report, MIB)
        print(json.dumps({"complete": report["complete"], "analysis": str(target)}), flush=True)
        if time.monotonic() > DEADLINE:
            report.update(complete=False, late_publication=True)
            save(target, report, MIB, replace=True)
    return 0 if report["complete"] else 4

LAUNCHER = """import hashlib,sys
from pathlib import Path
p=Path(sys.argv[1]); expected=sys.argv[2]; raw=p.read_bytes()
if hashlib.sha256(raw).hexdigest()!=expected: raise RuntimeError("Reader snapshot identity")
sys.argv=[str(p)]+sys.argv[3:]
exec(compile(raw,str(p),"exec"),{"__name__":"__main__","__file__":str(p)})
"""

def parent_main(a):
    global DEADLINE
    DEADLINE = START + 45
    require(sys.flags.isolated == 1 and sys.flags.optimize == 0 and sys.platform.startswith("linux"),
            "Parent requires ordinary Linux Python -I -B")
    require(sys.version_info[:2] == (3, 12), "Frozen Python 3.12 profile")
    require(len(a.source_sha256) == 64 and set(a.source_sha256) <= set("0123456789abcdef"), "Source SHA")
    a.input, a.output = a.input.resolve(strict=True), a.output.absolute()
    out = a.output.resolve(strict=False)
    protected = [a.input, Path(__file__).resolve(), a.metrics.resolve(), a.phase_source.resolve()]
    require(not out.exists() and all(out != p and out not in p.parents and p not in out.parents for p in protected),
            "Create-only disjoint output")
    a.output.mkdir(mode=0o700)
    report = {"schema": "natural36-array-review-supervisor-v1", "complete": False,
              "worker_launches": 0, "automatic_retries": 0, "model_calls": 0, "rng_calls": 0,
              "training_steps": 0, "original_job_id": "1a286f5a904-774e-3f92",
              "whole_wall_seconds": 45, "child_wall_seconds": 30, "phase_deadline_from_parent_start": 40,
              "cleanup_seconds": 2, "observed_rss_sum_limit_bytes": 512 * MIB,
              "hard_rss_or_address_space_cap_claimed": False}
    target, snapshots = a.output / "reader_receipt.json", {}
    cpu_before, child_before = time.process_time(), resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        source, metric, phase_raw = read(Path(__file__)), read(a.metrics, METRIC), read(a.phase_source, PHASE)
        require(digest(source)[1] == a.source_sha256, "Parent source identity")
        source_dir, results_dir = a.output / "source", a.output / "results"
        source_dir.mkdir(); results_dir.mkdir()
        for name, raw in (("review_natural36_arrays.py", source), ("quality_metrics.py", metric),
                          ("frozen_phase.py", phase_raw)):
            path = source_dir / name
            with path.open("xb") as f:
                f.write(raw)
            snapshots[str(path)] = digest(raw)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.nice(15 - os.getpriority(os.PRIO_PROCESS, 0))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        env = dict(os.environ)
        for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[k] = "1"
        phase = types.ModuleType("frozen_read_phase")
        exec(compile(phase_raw, str(a.phase_source), "exec"), phase.__dict__)
        argv = [sys.executable, "-I", "-B", "-u", "-c", LAUNCHER,
                str(source_dir / "review_natural36_arrays.py"), a.source_sha256, "--child",
                "--input", str(a.input), "--metrics", str(source_dir / "quality_metrics.py"),
                "--phase-source", str(source_dir / "frozen_phase.py"),
                "--source-sha256", a.source_sha256, "--output", str(results_dir)]
        p = phase.run_phase(argv, environment=env,
                            logs={k: a.output / ("child." + k + ".txt") for k in ("stdout", "stderr")},
                            deadline=START + 40, cap=128 * 1024)
        report.update(phase=p, worker_launches=int("pid" in p))
        require(p["complete"] is True and report["worker_launches"] == 1, "Single successful bounded worker")
        result = decode(read(results_dir / "analysis.json"))
        require(result["complete"] is True and result["all_read_inputs_unchanged"] is True
                and result["frozen_metric_reproduction"] is True and result["artifact_integrity"] is True
                and result["numpy_version"] == "2.4.6"
                and (result["metric_groups"], result["paired_groups"], result["paired_summaries"]) == (41, 18, 30),
                "Complete original array review")
        report["complete"] = True
    except BaseException as error:
        report.update(complete=False, error_type=type(error).__name__, error=str(error),
                      traceback=traceback.format_exc(limit=12))
    finally:
        try:
            for path, identity in snapshots.items():
                read(path, identity)
            for path, identity in list(SEEN.items()):
                read(path, identity)
            usage = resource.getrusage(resource.RUSAGE_CHILDREN)
            report["cpu_seconds"] = time.process_time() - cpu_before
            report["child_cpu_seconds"] = usage.ru_utime + usage.ru_stime - child_before.ru_utime - child_before.ru_stime
            report["parent_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
            report["child_peak_rss_bytes"] = usage.ru_maxrss * 1024
            require(report["parent_peak_rss_bytes"] + report["child_peak_rss_bytes"] <= 512 * MIB,
                    "Observed sum of process RSS peaks")
            report["source_unchanged"] = True
            report["files"] = {}
            for path in sorted(a.output.rglob("*")):
                if path.is_file():
                    raw = read(path)
                    report["files"][str(path.relative_to(a.output))] = {"bytes": len(raw), "sha256": digest(raw)[1]}
            require(sum(v["bytes"] for v in report["files"].values()) <= 2 * MIB - 512 * 1024,
                    "Own output <= 2 MiB including reserved final receipt")
            guard()
        except BaseException as error:
            report.update(complete=False, finalization_error=type(error).__name__ + ": " + str(error))
        report["pre_publication_elapsed_seconds"] = time.monotonic() - START
        save(target, report, 512 * 1024)
        print(json.dumps({"complete": report["complete"], "receipt": str(target),
                          "whole_elapsed_seconds": time.monotonic() - START}), flush=True)
        if time.monotonic() > DEADLINE:
            report.update(complete=False, late_publication=True)
            save(target, report, 512 * 1024, replace=True)
    return 0 if report["complete"] else 4

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--metrics", type=Path, required=True)
    p.add_argument("--phase-source", type=Path, required=True)
    p.add_argument("--source-sha256", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--child", action="store_true")
    a = p.parse_args()
    return child_main(a) if a.child else parent_main(a)

if __name__ == "__main__":
    raise SystemExit(main())
