"""Frozen owner-gradient/HIA-integer feedback, with an independent F64 loop."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

ENTRY_WALL, ENTRY_CPU = time.perf_counter(), time.process_time()
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def dump(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def checked_sources(root, freeze_path, go_commit):
    freeze = json.loads(Path(freeze_path).read_text())
    if freeze.get("schema") != "pft.hia.closed-loop-q32.freeze.v1":
        raise ValueError("BAD_FREEZE_SCHEMA")
    if freeze.get("git_commit") != go_commit or len(go_commit) != 40:
        raise ValueError("EXPLICIT_GO_COMMIT_MISMATCH")
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    if set(freeze.get("files", {})) != set(protocol["source_files"]):
        raise ValueError("FREEZE_SOURCE_SET")
    for name in protocol["source_files"]:
        if sha((root / name).read_bytes()) != freeze["files"][name]:
            raise ValueError("FROZEN_SOURCE_MISMATCH:" + name)
    return freeze, protocol, json.loads((root / "REFERENCES.json").read_text())


def checked_inputs(args, refs):
    identities = {}
    for directory, items, label in ((Path(args.inputs), refs["inputs"], "input"),
                                    (Path(args.owner_source), refs["owner_sources"], "owner_source")):
        for item in items:
            path = directory / item["name"]
            raw = path.read_bytes()
            if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
                raise ValueError("INPUT_IDENTITY:" + label + "/" + item["name"])
            identities[label + "/" + item["name"]] = {
                "path": str(path.resolve()), "bytes": len(raw), "sha256": sha(raw)}
    raw = Path(args.native).read_bytes()
    if len(raw) != refs["native"]["bytes"] or sha(raw) != refs["native"]["sha256"]:
        raise ValueError("NATIVE_ARTIFACT_IDENTITY")
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        raise ValueError("UNSUPPORTED_NATIVE_ABI")
    if raw[:4] != b"\x7fELF":
        raise ValueError("NATIVE_NOT_ELF")
    identities["native"] = {"path": str(Path(args.native).resolve()),
                            "bytes": len(raw), "sha256": sha(raw)}
    return identities


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "owner-source", "native", "freeze", "go-commit", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    freeze, protocol, refs = checked_sources(root, args.freeze, args.go_commit)
    phase = {}
    tick, cpu = time.perf_counter(), time.process_time()
    identities = checked_inputs(args, refs)
    phase.update(identity_wall=time.perf_counter() - tick, identity_cpu=time.process_time() - cpu)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    for name in THREADS:
        os.environ[name] = "1"
    tick, cpu = time.perf_counter(), time.process_time()
    import numpy as np
    sys.path.insert(0, str(Path(args.owner_source).resolve()))
    import owner_core
    import run as original_owner_run
    import independent_math as audit
    phase.update(imports_wall=time.perf_counter() - tick, imports_cpu=time.process_time() - cpu)
    if Path(owner_core.__file__).resolve() != Path(args.owner_source).resolve() / "owner_core.py":
        raise ValueError("OWNER_IMPORT_PATH")
    if Path(original_owner_run.__file__).resolve() != Path(args.owner_source).resolve() / "run.py":
        raise ValueError("CLIENT_IMPORT_PATH")
    data = {}
    for name in ("DATA.npz", "shard_0.npz", "shard_1.npz"):
        with np.load(Path(args.inputs) / name, allow_pickle=False) as archive:
            data[name] = {key: archive[key] for key in owner_core.KEYS}
    full = data["DATA.npz"]
    if owner_core.validate_data(full, True) != (8, 12):
        raise ValueError("FIXTURE_SHAPE")
    for owner in range(2):
        shard = data["shard_" + str(owner) + ".npz"]
        owner_core.validate_data(shard, False)
        if not all(np.array_equal(shard[key], full[key][owner::2]) for key in owner_core.KEYS):
            raise ValueError("ORIGINAL_PARTITION")
    bound = json.loads((Path(args.inputs) / "BOUND_PROTOCOL.json").read_text())
    expected_bound = {"mu": 1.0, "owners": 2, "steps": 24, "shape": [8, 12],
                      "rows": 256, "anchor_rows": 128, "lipschitz_upper": 1.625,
                      "step": float(audit.ALPHA)}
    if any(bound.get(key) != value for key, value in expected_bound.items()):
        raise ValueError("ORIGINAL_BOUND_PROTOCOL")
    tick, cpu = time.perf_counter(), time.process_time()
    library = ctypes.CDLL(str(Path(args.native).resolve()))
    merge = library.merge_q32
    merge.argtypes = [ctypes.c_int64, ctypes.c_int64, ctypes.c_int64]
    merge.restype = ctypes.c_int64
    phase.update(native_load_wall=time.perf_counter() - tick, native_load_cpu=time.process_time() - cpu)
    model = sha(json.dumps({"schema": protocol["schema"], "freeze": freeze["git_commit"],
                            "input": identities["input/DATA.npz"]["sha256"],
                            "native": identities["native"]["sha256"]},
                           sort_keys=True, separators=(",", ":")).encode())
    session = "closed-loop-q32-v1-" + model[:16]
    counters = {"owner_process_starts": 0, "owner_accepted_gradient_calls": 0,
                "owner_training_rows": 0, "owner_anchor_rows": 0,
                "native_calls": 0, "bigint_checks": 0,
                "f64_reference_gradient_calls": 0, "f64_reference_rows": 0,
                "terminal_gradient_calls": 0, "terminal_gradient_rows": 0,
                "model_forward_calls": 0, "model_backward_calls": 0, "torch_module_calls": 0,
                "automatic_retries": 0, "completed_native_rounds": 0}
    costs = {"request_bytes": 0, "response_bytes": 0, "owner_compute_wall_sum": 0.0,
             "owner_compute_cpu_sum": 0.0, "request_send_wall": 0.0,
             "response_wait_wall": 0.0, "quantization_wall": 0.0, "quantization_cpu": 0.0,
             "bigint_check_wall": 0.0, "bigint_check_cpu": 0.0,
             "native_ffi_wall_ns": [], "native_ffi_cpu_ns": []}
    states = [np.zeros((8, 12), dtype="<i8")]
    local_gradients, quantized_gradients, owner_losses = [], [], []
    f64_states, f64_gradients, f64_losses = [], [], []
    receipts, ready, workers = [], [], []
    failure, cleanup_errors = None, []
    children_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    native_started, native_cpu = time.perf_counter(), time.process_time()
    with (out / "worker_stderr.log").open("xb") as worker_log, \
            (out / "NATIVE_CALLS.jsonl").open("x") as call_log, \
            (out / "OWNER_ROUNDS.jsonl").open("x") as round_log:
        try:
            tick = time.perf_counter()
            for owner in range(2):
                worker = original_owner_run.Client(
                    Path(args.inputs) / ("shard_" + str(owner) + ".npz"),
                    owner, model, session, 0, worker_log)
                workers.append(worker)
                counters["owner_process_starts"] += 1
            for owner, worker in enumerate(workers):
                meta = worker.ready()
                expected_shard = identities["input/shard_" + str(owner) + ".npz"]["sha256"]
                if meta.get("shard_sha") != expected_shard or meta.get("pid") != worker.process.pid:
                    raise ValueError("READY_SHARD_OR_PID")
                ready.append(meta)
            costs["owner_startup_wall"] = time.perf_counter() - tick
            for iteration in range(24):
                bq = states[-1]
                b = np.ascontiguousarray(bq.astype(np.float64) / audit.Q, dtype="<f8")
                input_sha = owner_core.sha(b.tobytes())
                if not np.array_equal(np.rint(b * audit.Q).astype("<i8"), bq):
                    raise ValueError("Q32_F64_STATE_CONVERSION")
                tick = time.perf_counter()
                for worker in workers:
                    worker.send({"command": "evaluate", "round": iteration}, b)
                costs["request_send_wall"] += time.perf_counter() - tick
                tick = time.perf_counter()
                replies = [worker.read() for worker in workers]
                costs["response_wait_wall"] += time.perf_counter() - tick
                if [meta.get("owner") for meta, _ in replies] != [0, 1]:
                    raise ValueError("MISSING_DUPLICATE_OR_REORDERED_OWNER")
                gradients, this_losses = [], []
                for owner, (meta, gradient) in enumerate(replies):
                    expected = {"owner": owner, "model_id": model, "session": session,
                                "status": "ok", "round": iteration, "input_sha": input_sha,
                                "compute_calls": iteration + 1, "cached": False}
                    if any(meta.get(key) != value for key, value in expected.items()):
                        raise ValueError("INCOMPATIBLE_OR_REUSED_OWNER_RESULT")
                    if gradient is None or gradient.shape != (8, 12) or not np.isfinite(gradient).all():
                        raise ValueError("BAD_OWNER_GRADIENT")
                    if not np.isfinite(meta["loss"]):
                        raise ValueError("BAD_OWNER_LOSS")
                    gradients.append(np.array(gradient, dtype="<f8", copy=True))
                    this_losses.append(meta["loss"])
                    receipts.append(meta)
                    counters["owner_accepted_gradient_calls"] += 1
                    counters["owner_training_rows"] += len(data["shard_" + str(owner) + ".npz"]["phi"])
                    counters["owner_anchor_rows"] += len(data["shard_" + str(owner) + ".npz"]["anchor_phi"])
                    costs["owner_compute_wall_sum"] += meta["wall"]
                    costs["owner_compute_cpu_sum"] += meta["cpu"]
                local_gradients.append(np.stack(gradients))
                owner_losses.append(this_losses)
                tick, cpu = time.perf_counter(), time.process_time()
                rounded = [np.rint(gradient * audit.Q) for gradient in gradients]
                if any(not np.isfinite(value).all() or np.any(np.abs(value) > audit.Q) for value in rounded):
                    raise ValueError("QUANTIZED_OWNER_GUARD")
                quantized = np.stack([value.astype("<i8") for value in rounded])
                if np.any(np.abs(quantized[0] + quantized[1]) > 5 * audit.Q // 4 + 2):
                    raise ValueError("SUM_GRADIENT_GUARD")
                if np.any(np.abs(bq) > 2 * audit.Q):
                    raise ValueError("CURRENT_STATE_GUARD")
                quantized_gradients.append(quantized)
                costs["quantization_wall"] += time.perf_counter() - tick
                costs["quantization_cpu"] += time.process_time() - cpu
                next_b = np.empty((8, 12), dtype="<i8")
                for c in range(8):
                    for j in range(12):
                        call_index = counters["native_calls"]
                        args3 = (int(bq[c, j]), int(quantized[0, c, j]), int(quantized[1, c, j]))
                        call_log.write(json.dumps({"stage": "before", "call": call_index,
                                                   "round": iteration, "coefficient": [c, j],
                                                   "arguments": list(args3)}, separators=(",", ":")) + "\n")
                        call_log.flush()
                        wall_tick, cpu_tick = time.perf_counter_ns(), time.process_time_ns()
                        actual = int(merge(*args3))
                        cpu_elapsed = time.process_time_ns() - cpu_tick
                        wall_elapsed = time.perf_counter_ns() - wall_tick
                        counters["native_calls"] += 1
                        costs["native_ffi_wall_ns"].append(wall_elapsed)
                        costs["native_ffi_cpu_ns"].append(cpu_elapsed)
                        call_log.write(json.dumps({"stage": "after", "call": call_index,
                                                   "round": iteration, "coefficient": [c, j],
                                                   "return": actual, "wall_ns": wall_elapsed,
                                                   "cpu_ns": cpu_elapsed}, separators=(",", ":")) + "\n")
                        call_log.flush()
                        tick, cpu = time.perf_counter(), time.process_time()
                        expected_integer = audit.integer_oracle(*args3)
                        counters["bigint_checks"] += 1
                        costs["bigint_check_wall"] += time.perf_counter() - tick
                        costs["bigint_check_cpu"] += time.process_time() - cpu
                        if actual == audit.INVALID or expected_integer == audit.INVALID:
                            raise ValueError("UNEXPECTED_NATIVE_SENTINEL")
                        if actual != expected_integer:
                            raise ValueError("NATIVE_BIGINT_MISMATCH")
                        if abs(actual) > 2 * audit.Q:
                            raise ValueError("NEXT_STATE_GUARD")
                        next_b[c, j] = actual
                # Actual native returns, never the bigint oracle, advance state.
                states.append(next_b)
                counters["completed_native_rounds"] += 1
                round_log.write(json.dumps({
                    "round": iteration, "input_f64_sha256": input_sha,
                    "input_q32_sha256": sha(bq.tobytes()),
                    "returned_native_state_sha256": sha(next_b.tobytes()),
                    "responses": [meta for meta, _ in replies],
                    "native_calls_committed": 96}, separators=(",", ":")) + "\n")
                round_log.flush()
        except BaseException as exc:
            failure = {"type": type(exc).__name__, "message": str(exc),
                       "traceback": traceback.format_exc()}
        finally:
            tick = time.perf_counter()
            for worker in workers:
                try:
                    worker.stop()
                except BaseException as exc:
                    cleanup_errors.append(type(exc).__name__ + ":" + str(exc))
                costs["request_bytes"] += worker.sent
                costs["response_bytes"] += worker.received
            costs["owner_shutdown_wall"] = time.perf_counter() - tick
    children_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    costs["native_loop_including_start_stop_wall"] = time.perf_counter() - native_started
    costs["native_loop_controller_cpu"] = time.process_time() - native_cpu
    costs["owner_reaped_child_cpu"] = (children_after.ru_utime + children_after.ru_stime
                                      - children_before.ru_utime - children_before.ru_stime)
    if cleanup_errors and failure is None:
        failure = {"type": "OwnerCleanupFailure", "message": ";".join(cleanup_errors)}
    if failure:
        np.savez_compressed(out / "PARTIAL_ARRAYS.npz", native_states=np.stack(states),
                            owner_gradients=np.asarray(local_gradients),
                            quantized_gradients=np.asarray(quantized_gradients))
        dump(out / "FAILURE.json", {"failure": failure, "cleanup_errors": cleanup_errors,
                                   "identities": identities, "counters": counters,
                                   "costs": costs, "completed": False,
                                   "entry_wall_before_failure_write": time.perf_counter() - ENTRY_WALL,
                                   "entry_cpu_before_failure_write": time.process_time() - ENTRY_CPU})
        return 1
    tick, cpu = time.perf_counter(), time.process_time()
    np.savez_compressed(out / "NATIVE_ARRAYS.npz", native_states=np.stack(states),
                        owner_gradients=np.stack(local_gradients),
                        quantized_gradients=np.stack(quantized_gradients),
                        owner_losses=np.asarray(owner_losses, dtype="<f8"))
    costs["native_checkpoint_wall"] = time.perf_counter() - tick
    costs["native_checkpoint_cpu"] = time.process_time() - cpu
    tick, cpu = time.perf_counter(), time.process_time()
    current = [[0.0] * 12 for _ in range(8)]
    f64_states.append(np.asarray(current, dtype="<f8"))
    for iteration in range(24):
        loss, gradient, rows = audit.evaluate_rows(current, full)
        counters["f64_reference_gradient_calls"] += 1
        counters["f64_reference_rows"] += rows
        f64_gradients.append(np.asarray(gradient, dtype="<f8"))
        f64_losses.append(loss)
        current = audit.f64_update(current, gradient)
        f64_states.append(np.asarray(current, dtype="<f8"))
    costs["independent_f64_closed_loop_wall"] = time.perf_counter() - tick
    costs["independent_f64_closed_loop_cpu"] = time.process_time() - cpu
    tick, cpu = time.perf_counter(), time.process_time()
    terminal, terminal_gradients = {}, {}
    for name, state in (("native_q32", states[-1].astype(np.float64) / audit.Q),
                        ("independent_f64", f64_states[-1])):
        loss, grad, rows = audit.evaluate_rows(state, full)
        counters["terminal_gradient_calls"] += 1
        counters["terminal_gradient_rows"] += rows
        total = audit.total_gradient(state, grad)
        terminal_gradients[name] = np.asarray(total, dtype="<f8")
        terminal[name] = {"objective": loss + 0.5 * sum(float(v) ** 2 for v in audit.flat(state)),
                          "fresh_full_gradient_norm": audit.norm_float(total),
                          "stationarity_gap_diagnostic": 0.5 * audit.norm_float(total) ** 2,
                          "gradient_rows": rows,
                          "scope": "Fresh ordinary-F64 legacy p-target field norm/gap. If stored anchor mass differs from one, this is not the exact derivative of the literal saved KL. A true-gradient bound additionally requires the recorded mass defect and still-unknown exp/BLAS errors."}
    costs["terminal_checks_wall"] = time.perf_counter() - tick
    costs["terminal_checks_cpu"] = time.process_time() - cpu
    tick, cpu = time.perf_counter(), time.process_time()
    np.savez_compressed(
        out / "ARRAYS.npz", native_states=np.stack(states),
        owner_gradients=np.stack(local_gradients), quantized_gradients=np.stack(quantized_gradients),
        owner_losses=np.asarray(owner_losses, dtype="<f8"),
        f64_states=np.stack(f64_states), f64_data_gradients=np.stack(f64_gradients),
        f64_data_losses=np.asarray(f64_losses, dtype="<f8"),
        native_terminal_gradient=terminal_gradients["native_q32"],
        f64_terminal_gradient=terminal_gradients["independent_f64"])
    costs["array_archive_wall"] = time.perf_counter() - tick
    costs["array_archive_cpu"] = time.process_time() - cpu
    result = {
        "schema": "pft.hia.closed-loop-q32.run.v1", "completed": True,
        "acceptance": "pending independent saved-data verification",
        "freeze_commit": freeze["git_commit"], "source_sha256": freeze["files"],
        "protocol_sha256": freeze["files"]["PROTOCOL.json"], "identities": identities,
        "model_id": model, "session": session, "owner_ready": ready, "counters": counters,
        "costs": costs, "phases": phase, "terminal": terminal,
        "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
                        "threads_requested": {name: os.environ[name] for name in THREADS},
                        "controller_threads_observed": len(list(Path("/proc/self/task").iterdir())),
                        "pid": os.getpid(), "native_abi": refs["native"]["abi"]},
        "ffi_timing_scope": "ctypes call/return plus paired process CPU timer reads. Trace I/O and bigint checking are excluded from per-call intervals but included in full loop cost.",
        "cost_scope": "Owner CPU is reaped once; compute time is nested, not additive. Imports, verification, load, F64 comparator and terminal checks are inside entry/wrapper timing. Historical emit and external transfers are separate.",
        "entry_wall_through_arrays": time.perf_counter() - ENTRY_WALL,
        "entry_cpu_through_arrays": time.process_time() - ENTRY_CPU}
    dump(out / "RESULTS.json", result)
    manifest = {path.name: {"bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}
                for path in sorted(out.iterdir()) if path.is_file()}
    dump(out / "MANIFEST.json", manifest)
    print(json.dumps({"completed": True, "native_calls": counters["native_calls"],
                      "owner_gradient_calls": counters["owner_accepted_gradient_calls"],
                      "out": str(out)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
