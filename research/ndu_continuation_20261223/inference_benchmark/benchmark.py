"""Five-arm frozen-policy CPU benchmark; no fitting or output selection."""
import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "2"
import argparse
import gc
import hashlib
import importlib.util
import io
import json
import platform
import time
import zipfile
from pathlib import Path
import numpy as np
import prepared
import records

ARMS = ("raw_json_frozen", "prepared_arrays_frozen", "prepared_numpy", "prepared_hia", "static_t")
SEEDS, N, ROUNDS, MASTER = (1103, 2207, 3301), 3823, 3, 2026122303
MODEL_SHA = "fa688d20e359122d236275f44f74b67e4ad4d9846a65c66287c9fcda5ce4c921"


def digest(value):
    return hashlib.sha256(value).hexdigest()


def write_json(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, indent=2, allow_nan=False, default=records.serial)
        handle.write("\n")


def save_npz(path, **values):
    with path.open("xb") as handle:
        np.savez_compressed(handle, **values)


def load_confirmation(path, protocol):
    raw = path.read_bytes()
    if len(raw) != protocol["inputs"]["confirmation_zip_bytes"] or digest(raw) != protocol["inputs"]["confirmation_zip_sha256"]:
        raise ValueError("Confirmation archive identity differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.testzip() is not None or len(set(archive.namelist())) != len(archive.namelist()):
            raise ValueError("Invalid confirmation ZIP")
        files = {name: archive.read(name) for name in archive.namelist()}
    manifest = json.loads(files["FILE_MANIFEST.json"])["files"]
    if set(files) != set(manifest) | {"FILE_MANIFEST.json"}:
        raise ValueError("Confirmation member set differs")
    for name, value in manifest.items():
        if len(files[name]) != value["bytes"] or digest(files[name]) != value["sha256"]:
            raise ValueError("Confirmation internal identity differs")
    if digest(files["source/numpy_model.py"]) != MODEL_SHA:
        raise ValueError("Frozen model source differs")
    seal = json.loads(files["v2_selection/SELECTION_FIXED_BEFORE_TEST.json"])
    for name, key in (("policies.json", "policies_sha256"), ("training_split.json", "training_split_sha256")):
        if digest(files["v2_selection/"+name]) != seal[key]:
            raise ValueError("Original V2 selection seal differs")
    if not seal["selection_complete"] or seal["test_data_read"]:
        raise ValueError("Invalid original selection declaration")
    with np.load(io.BytesIO(files["confirmation_inputs.npz"]), allow_pickle=False) as data:
        x, ids = data["x"].copy(), data["official_tra_row_id"].copy()
    if x.shape != (N, 128) or x.dtype != np.float32 or not np.isfinite(x).all():
        raise ValueError("Unexpected fixed observations")
    np.testing.assert_array_equal(ids, np.arange(N))
    return files, x, json.loads(files["v2_selection/policies.json"])


def timed_call(function, observed, seed, row, arm):
    start = time.perf_counter_ns()
    rng = np.random.default_rng(np.random.SeedSequence([MASTER, seed, row, 1 if arm == 4 else 0]))
    began = time.perf_counter_ns()
    result = function(observed, rng)
    ended = time.perf_counter_ns()
    return result, ended-began, ended-start


def functions_for(model, weights, raw, immutable, gate):
    return (
        lambda x, rng: model.rollout(weights, x, raw, rng),
        lambda x, rng: model.rollout(weights, x, immutable, rng),
        lambda x, rng: prepared.rollout(model, weights, x, immutable, rng),
        lambda x, rng: prepared.rollout(model, weights, x, immutable, rng, gate),
        lambda x, rng: model.rollout(weights, x, raw, rng, static_route="T"))


def package(output):
    paths = sorted(path for path in output.rglob("*") if path.is_file())
    manifest = {str(path.relative_to(output)): dict(bytes=path.stat().st_size, sha256=digest(path.read_bytes()))
                for path in paths}
    write_json(output/"FILE_MANIFEST.json", dict(files=manifest, self_and_archive_excluded=True))
    destination = output/"benchmark_results.zip"
    with zipfile.ZipFile(destination, "x", zipfile.ZIP_DEFLATED) as archive:
        for path in paths+[output/"FILE_MANIFEST.json"]:
            archive.write(path, str(path.relative_to(output)))
    if destination.stat().st_size > 33554432:
        raise RuntimeError("Complete artifact exceeds 32 MiB; no pruning allowed")
    return dict(bytes=destination.stat().st_size, sha256=digest(destination.read_bytes()), name=destination.name)


def bank_identity(policy):
    return {name+"/"+key: dict(sha256=digest(policy[name][key].tobytes()),
                               bytes=policy[name][key].nbytes,
                               writeable=bool(policy[name][key].flags.writeable))
            for name in ("root", "after_t", "after_i") for key in ("weight", "bias")}


def environment_probe():
    result = dict(logical_cpu_count=os.cpu_count(), machine=platform.machine())
    try:
        result["available_cpu_affinity"] = sorted(os.sched_getaffinity(0))
        result["available_cpu_count"] = len(result["available_cpu_affinity"])
    except (AttributeError, OSError) as error:
        result["cpu_affinity_unavailable"] = type(error).__name__
    try:
        models = {line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                  if line.lower().startswith("model name")}
        result["cpu_models"] = sorted(models)
    except OSError as error:
        result["cpu_model_unavailable"] = type(error).__name__
    try:
        import threadpoolctl
        keys = ("user_api", "internal_api", "prefix", "version", "num_threads", "threading_layer", "architecture")
        result["threadpoolctl_version"] = threadpoolctl.__version__
        result["observed_threadpools"] = [{**{key: item.get(key) for key in keys},
            "library_filename": Path(item["filepath"]).name} for item in threadpoolctl.threadpool_info()]
    except (ImportError, OSError, AttributeError) as error:
        result["threadpoolctl_unavailable"] = type(error).__name__
    return result


def run(confirmation_zip, hia_dir, output):
    began_run = time.perf_counter()
    source = Path(__file__).resolve().parent
    protocol_raw = (source/"PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    if (protocol["arms"] != list(ARMS) or protocol["execution"]["rounds"] != ROUNDS
            or protocol["execution"]["warmup_first_rows_per_seed_arm"] != 32
            or protocol["inputs"]["all_rows"] != N or protocol["inputs"]["seeds"] != list(SEEDS)):
        raise ValueError("Benchmark protocol parameters differ")
    output.mkdir(parents=True, exist_ok=False)
    start_sources = {name: digest((source/name).read_bytes())
                     for name in ("benchmark.py", "prepared.py", "records.py", "PROTOCOL.json")}
    files, x, choices = load_confirmation(confirmation_zip, protocol)
    src = output/"source"
    src.mkdir()
    for name in start_sources:
        (src/name).write_bytes((source/name).read_bytes())
    (src/"numpy_model.py").write_bytes(files["source/numpy_model.py"])
    spec = importlib.util.spec_from_file_location("benchmark_frozen_model", src/"numpy_model.py")
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    setup = dict(common_input_and_source_seconds=time.perf_counter()-began_run, seeds={})
    setup["gc_enabled"] = gc.isenabled()
    setup["gc_thresholds"] = gc.get_threshold()
    setup["observed_environment_before"] = environment_probe()
    if not gc.isenabled():
        raise RuntimeError("All arms require the common enabled GC setting")
    native_started = time.perf_counter()
    gate = prepared.FastNativeGate(hia_dir, protocol["inputs"]["hia_file_sha256"])
    setup["native_validation_and_load_seconds"] = time.perf_counter()-native_started
    try:
        return evaluate(output, source, protocol, files, x, choices, model, gate,
                        setup, start_sources, began_run, hia_dir)
    finally:
        gate.close()


def evaluate(output, source, protocol, files, x, choices, model, gate,
             setup, start_sources, began_run, hia_dir):
    raw_policy_identity = digest(json.dumps(choices, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())
    x.flags.writeable = False
    input_identity = digest(x.tobytes())
    immutable, banks, weights, callables = [], [], [], []
    weight_dir = output/"frozen_weights"
    weight_dir.mkdir()
    for seed in SEEDS:
        selected = choices[str(seed)]
        if selected["static_route"] != "T" or selected["head_family"] != "token-conditioned":
            raise ValueError("Unexpected fixed V2 policy/baseline")
        started = time.perf_counter()
        raw = files[f"old_bundle/run/training/seed_{seed}/joint.npz"]
        if digest(raw) != selected["checkpoint_sha256"]:
            raise ValueError("Frozen checkpoint identity differs")
        path = weight_dir/f"seed_{seed}.npz"
        path.write_bytes(raw)
        weight = model.load_weights(path)
        weight_seconds = time.perf_counter()-started
        started = time.perf_counter()
        policy = prepared.prepare_policy(selected["policies"]["100"])
        policy_seconds = time.perf_counter()-started
        identity = bank_identity(policy)
        if any(value["writeable"] for value in identity.values()):
            raise AssertionError("Mutable prepared bank")
        immutable.append(policy)
        banks.append(identity)
        weights.append(weight)
        callables.append(functions_for(model, weight, selected["policies"]["100"], policy, gate))
        setup["seeds"][str(seed)] = dict(weight_materialization_validation_seconds=weight_seconds,
                                        policy_preparation_seconds=policy_seconds, prepared_banks=identity)
    weight_hashes = [{key: digest(value.tobytes()) for key, value in item.items()} for item in weights]
    warm_rollout = np.zeros((3, 5, 32), np.int64)
    warm_request = np.zeros_like(warm_rollout)
    warm_differences = np.zeros((3, 5, 32, 8), np.bool_)
    warm_native_integer_mismatches = 0
    warm_native_float_changes, maximum_quantization_error = 0, 0.0
    for si, seed in enumerate(SEEDS):
        for row in range(32):
            shift = (si+row-1)%5
            order = tuple(range(5))[shift:]+tuple(range(5))[:shift]
            returned = {}
            for arm in order:
                record, elapsed, total = timed_call(callables[si][arm], x[row], seed, row, arm)
                returned[arm] = record
                warm_rollout[si, arm, row], warm_request[si, arm, row] = elapsed, total
            for arm in range(5):
                warm_differences[si, arm, row], _ = records.difference(returned[arm], returned[0])
            warm_audit = gate.audit(returned[3], immutable[si])
            warm_native_integer_mismatches += warm_audit["integer_mismatches"]
            warm_native_float_changes += warm_audit["quantized_float_action_changes"]
            maximum_quantization_error = max(maximum_quantization_error, warm_audit["max_quantization_error"])
    canonical = records.allocate((3, 5, N))
    rollout_ns = np.zeros((ROUNDS, 3, 5, N), np.int64)
    request_ns = np.zeros_like(rollout_ns)
    output_digests = np.zeros((3, N, ROUNDS, 5, 32), np.uint8)
    differences = np.zeros((ROUNDS, 3, 5, N, 8), np.bool_)
    errors = np.zeros((ROUNDS, 3, 5, N, 2), np.float64)
    repeat_changed = np.zeros((ROUNDS, 3, 5, N), np.bool_)
    native_integer_mismatches = np.zeros((ROUNDS, 3, N), np.uint8)
    native_float_changes = np.zeros_like(native_integer_mismatches)
    native_arguments = np.zeros((3, N, 2, 6), np.uint32)
    native_actions = np.full((3, N, 2), -1, np.int8)
    order_positions = np.zeros((ROUNDS, 3, 5, 5), np.int64)
    timed_phase_started = time.perf_counter()
    with (output/"repeat_changes.jsonl").open("x") as changed:
        for repeat in range(ROUNDS):
            for si, seed in enumerate(SEEDS):
                for row in range(N):
                    shift = (repeat+si+row)%5
                    order = tuple(range(5))[shift:]+tuple(range(5))[:shift]
                    returned = {}
                    for position, arm in enumerate(order):
                        record, elapsed, total = timed_call(callables[si][arm], x[row], seed, row, arm)
                        returned[arm] = record
                        rollout_ns[repeat, si, arm, row] = elapsed
                        request_ns[repeat, si, arm, row] = total
                        order_positions[repeat, si, arm, position] += 1
                    # All five timers have ended before audits, hashes or storage.
                    for arm, record in returned.items():
                        identity = records.canonical_digest(record)
                        output_digests[si, row, repeat, arm] = np.frombuffer(identity, np.uint8)
                        differences[repeat, si, arm, row], errors[repeat, si, arm, row] = records.difference(record, returned[0])
                        if repeat == 0:
                            records.put(canonical, (si, arm, row), record)
                        elif not np.array_equal(output_digests[si, row, 0, arm], output_digests[si, row, repeat, arm]):
                            repeat_changed[repeat, si, arm, row] = True
                            changed.write(json.dumps(dict(round=repeat, seed=seed, arm=ARMS[arm], row=row,
                                                          record=record), default=records.serial, allow_nan=False)+"\n")
                    audit = gate.audit(returned[3], immutable[si])
                    native_integer_mismatches[repeat, si, row] = audit["integer_mismatches"]
                    native_float_changes[repeat, si, row] = audit["quantized_float_action_changes"]
                    maximum_quantization_error = max(maximum_quantization_error, audit["max_quantization_error"])
                    if repeat == 0:
                        for step, args in enumerate(audit["arguments"]):
                            native_arguments[si, row, step] = args
                            native_actions[si, row, step] = records.ACTIONS.index(returned[3]["trace"][step]["action"])
                print(json.dumps(dict(stage="benchmark_seed_round", round=repeat, seed=seed,
                                      elapsed_seconds=time.perf_counter()-began_run)), flush=True)
    timed_phase_wall = time.perf_counter()-timed_phase_started
    if x.flags.writeable or digest(x.tobytes()) != input_identity:
        raise RuntimeError("Shared observed inputs changed during the benchmark")
    if digest(json.dumps(choices, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()) != raw_policy_identity:
        raise RuntimeError("Original in-memory JSON policies changed")
    if any(bank_identity(policy) != identity for policy, identity in zip(immutable, banks)):
        raise RuntimeError("Prepared policy changed during the benchmark")
    if any({key: digest(value.tobytes()) for key, value in item.items()} != expected
           for item, expected in zip(weights, weight_hashes)):
        raise RuntimeError("Shared generator weights changed during the benchmark")
    if any(digest((source/name).read_bytes()) != identity for name, identity in start_sources.items()):
        raise RuntimeError("Benchmark source changed during execution")
    if (rollout_ns <= 0).any() or (request_ns < rollout_ns).any():
        raise ArithmeticError("Incomplete or invalid timer records")
    save_npz(output/"canonical_outputs.npz", **canonical,
             generator_seed=np.asarray(SEEDS), official_tra_row_id=np.arange(N), arm_name=np.asarray(ARMS))
    save_npz(output/"all_timed_paths.npz", rollout_ns=rollout_ns, request_ns=request_ns,
             output_digests=output_digests, differences=differences, maximum_errors=errors,
             repeat_changed=repeat_changed, order_positions=order_positions,
             native_integer_mismatches=native_integer_mismatches, native_float_action_changes=native_float_changes,
             canonical_native_arguments=native_arguments, canonical_native_actions=native_actions)
    save_npz(output/"warmup.npz", rollout_ns=warm_rollout, request_ns=warm_request, differences=warm_differences)
    write_json(output/"GENERATION_SEALED_BEFORE_SCORING.json", dict(
        generation_complete=True, targets_decoded=False, timed_path_count=int(rollout_ns.size),
        source_sha256=start_sources, shared_weights_sha256=weight_hashes,
        prepared_banks_before_and_after_identical=True, files={
            name: digest((output/name).read_bytes()) for name in
            ("canonical_outputs.npz", "all_timed_paths.npz", "warmup.npz", "repeat_changes.jsonl")}))
    # The following is the first decoding of target/label arrays by this benchmark.
    with np.load(io.BytesIO(files["confirmation_inputs.npz"]), allow_pickle=False) as data:
        target, label = data["clean_target"].astype(np.float64), data["label"].copy()
    pixel_weight = 1+3*target
    mse = (((canonical["image"].astype(np.float64)-target[None, None])**2)
           * pixel_weight[None, None]).sum(-1)/pixel_weight.sum(-1)[None, None]
    accuracy = (canonical["token"] == label[None, None]).astype(np.float64)
    quality = accuracy*(1-mse)
    utility = quality-0.000005*canonical["macs"]
    save_npz(output/"canonical_scoring.npz", utility=utility, quality=quality,
             accuracy=accuracy, pixel_error=mse, macs=canonical["macs"])
    scored = dict(utility=utility, quality=quality, accuracy=accuracy, pixel_error=mse, macs=canonical["macs"])
    timings, scores = {}, {}
    for arm, name in enumerate(ARMS):
        values = rollout_ns[:, :, arm].astype(np.float64)/1e9
        timings[name] = dict(path_count=values.size, total_rollout_seconds=float(values.sum()),
            mean_rollout_seconds=float(values.mean()), median_rollout_seconds=float(np.median(values)),
            p05_p95_rollout_seconds=np.quantile(values, [0.05, 0.95]).tolist(),
            total_rng_and_rollout_seconds=float(request_ns[:, :, arm].sum()/1e9),
            per_round_seed_mean_rollout_seconds=values.mean(-1).tolist(),
            per_round_seed_total_rollout_seconds=values.sum(-1).tolist(),
            warmup_rollout_seconds=float(warm_rollout[:, arm].sum()/1e9),
            warmup_rng_and_rollout_seconds=float(warm_request[:, arm].sum()/1e9))
        scores[name] = {metric: float(value[:, arm].mean()) for metric, value in scored.items()}
    ratios = {}
    for base, candidate in ((0, 1), (1, 2), (2, 3), (4, 2), (4, 3)):
        left, right = rollout_ns[:, :, base].astype(float), rollout_ns[:, :, candidate].astype(float)
        ratios[ARMS[base]+"/"+ARMS[candidate]] = dict(
            ratio_of_total_rollout_times=float(left.sum()/right.sum()),
            median_paired_path_time_ratio=float(np.median(left/right)),
            per_round_seed_ratio_of_totals=(left.sum(-1)/right.sum(-1)).tolist(),
            interpretation="Ratio > 1 means denominator arm was faster in this run.")
    comparison = {name: dict(
        difference_counts={field: int(differences[:, :, arm, :, j].sum())
                           for j, field in enumerate(records.DIFFERENCE_FIELDS)},
        maximum_score_absolute_error=float(errors[:, :, arm, :, 0].max()),
        maximum_image_absolute_error=float(errors[:, :, arm, :, 1].max()),
        later_round_changes=int(repeat_changed[:, :, arm].sum()))
        for arm, name in enumerate(ARMS)}
    summary = dict(schema="hepta.ndu.inference-preparation-benchmark.results.v1",
        completed=True, input_count=N, seeds=list(SEEDS), arms=list(ARMS), rounds=ROUNDS,
        timed_paths=int(rollout_ns.size), warmup_paths=int(warm_rollout.size),
        setup=setup, timings=timings, timing_ratios=ratios, canonical_first_round_scores=scores,
        comparisons_to_fresh_raw=comparison,
        numpy_arms_bitwise_equal_to_fresh_raw=not bool(differences[:, :, 1:3].any()),
        hia_bitwise_equal_to_fresh_float_raw=not bool(differences[:, :, 3].any()),
        every_arm_repeats_deterministically=not bool(repeat_changed.any()),
        native_integer_mismatches=int(native_integer_mismatches.sum()),
        warmup_native_integer_mismatches=int(warm_native_integer_mismatches),
        warmup_native_quantized_float_action_changes=int(warm_native_float_changes),
        native_quantized_float_action_changes=int(native_float_changes.sum()),
        maximum_quantization_error=maximum_quantization_error,
        integer_oracle_and_comparisons_outside_timers=True,
        raw_json_identity_before_and_after=raw_policy_identity,
        input_bytes_identity_before_and_after=input_identity,
        shared_weights_and_immutable_policies_unchanged=True,
        timed_phase_including_audits_storage_wall_seconds=timed_phase_wall,
        total_wall_seconds_before_packaging=time.perf_counter()-began_run,
        python=platform.python_version(), numpy=np.__version__, platform=platform.platform(),
        requested_thread_environment={name: os.environ.get(name) for name in
                            ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
        observed_environment_after=environment_probe(),
        gc_enabled_after=gc.isenabled(), gc_counts_after=gc.get_count(),
        policy_width=100, prepared_coefficient_bytes_per_seed=32320,
        static_comparison_scope="Original generic frozen static-T loop, not a separately optimized static implementation. Separate static stream and workload; static differences are not optimization-equivalence failures.",
        scoring_scope="Full canonical first-round outputs; later-round changes are retained in repeat_changes.jsonl.",
        interpretation="Fresh same-environment differences and all slowdowns are retained. No HIA same-policy speedup claim if quantization changes paths.")
    summary["semantic_gates"] = dict(
        numpy_arms_all_timed_and_warmup_bytes_equal=not bool(differences[:, :, 1:3].any() or warm_differences[:, 1:3].any()),
        native_integer_oracle_all_equal=not bool(native_integer_mismatches.any() or warm_native_integer_mismatches),
        quantization_error_within_declared_bound=maximum_quantization_error <= 2**-25,
        hia_all_timed_and_warmup_bytes_equal=not bool(differences[:, :, 3].any() or warm_differences[:, 3].any()),
        all_repeated_paths_identical=not bool(repeat_changed.any()))
    summary["hia_same_policy_speed_comparison_valid"] = all(summary["semantic_gates"].values())
    write_json(output/"results.json", summary)
    write_json(output/"ARRAY_LAYOUTS.json", dict(
        seed_order=list(SEEDS), arm_order=list(ARMS), route_code_order=list(records.ROUTES),
        difference_fields=list(records.DIFFERENCE_FIELDS), maximum_error_fields=["score", "image"],
        canonical_axes=["seed", "arm", "row"], timed_axes=["round", "seed", "arm", "row"],
        digest_axes=["seed", "row", "round", "arm", "sha256_byte"],
        native_check_axes=["round", "seed", "row"], native_arguments_axes=["seed", "row", "step", "argument"],
        native_argument_order=["score_t", "score_i", "threshold", "remaining", "state", "width"],
        native_absent_action=-1, timings_unit="nanoseconds", float_score_padding="zero with explicit count"))
    write_json(output/"INPUT_IDENTITIES.json", dict(
        protocol_sha256=digest((source/"PROTOCOL.json").read_bytes()), source_sha256=start_sources,
        frozen_model_sha256=MODEL_SHA, confirmation_input=protocol["inputs"],
        policy_sha256=digest(files["v2_selection/policies.json"]),
        corrupted_input_npz_sha256=digest(files["confirmation_inputs.npz"])))
    native_source = output/"source/hia_gate"
    native_source.mkdir()
    for name in protocol["inputs"]["hia_file_sha256"]:
        (native_source/name).write_bytes((hia_dir/name).read_bytes())
    return dict(results=summary, archive=package(output))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirmation-zip", type=Path, required=True)
    parser.add_argument("--hia-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = run(args.confirmation_zip, args.hia_dir, args.output)
        print(json.dumps(result, allow_nan=False, default=records.serial))
    except Exception as error:
        args.output.mkdir(parents=True, exist_ok=True)
        write_json(args.output/"FAILURE.json", dict(completed=False, exception=type(error).__name__, message=str(error)))
        raise
