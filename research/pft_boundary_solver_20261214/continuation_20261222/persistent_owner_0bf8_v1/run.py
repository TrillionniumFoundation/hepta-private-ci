"""Three-arm, single-host process experiment for one shared softmax objective."""
import argparse
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path

# Fixed worker BLAS counts; the parent is launched with the same values below.
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
import numpy as np
from owner_core import KEYS, evaluate, log_probs, pack, receive, sha, transfer, validate_data


def fixture():
    rng = np.random.default_rng(20261222)
    n, a, d, m = 256, 128, 12, 8
    phi, anchor = rng.normal(size=(n, d)), rng.normal(size=(a, d))
    phi /= np.maximum(1, np.linalg.norm(phi, axis=1, keepdims=True))
    anchor /= np.maximum(1, np.linalg.norm(anchor, axis=1, keepdims=True))
    base, anchor_base = rng.normal(scale=.2, size=(n, m)), rng.normal(scale=.2, size=(a, m))
    teacher = rng.normal(scale=.7, size=(m, d))
    labels = np.argmax(base + phi @ teacher.T, axis=1)
    return {"phi": phi, "base": base, "labels": labels, "weights": np.full(n, 1 / n),
            "anchor_phi": anchor, "anchor_base": anchor_base,
            "anchor_probs": np.exp(log_probs(anchor_base)), "anchor_weights": np.full(a, .25 / a)}


class Client:
    def __init__(self, path, owner, model, session, first, log):
        self.context = {"owner": owner, "model_id": model, "session": session}
        self.sent, self.received = 0, 0
        command = [sys.executable, str(Path(__file__).with_name("owner_core.py")),
                   "--shard", str(path), "--shard-sha", sha(path.read_bytes()),
                   "--owner", str(owner), "--model-id", model, "--session", session,
                   "--first-round", str(first)]
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log)
        os.set_blocking(self.process.stdin.fileno(), False)
        os.set_blocking(self.process.stdout.fileno(), False)

    def ready(self):
        meta, array = self.read()
        if array is not None or meta.get("status") != "ready" or any(meta.get(k) != v for k, v in self.context.items()):
            raise ValueError("BAD_OWNER_READY")
        return meta

    def send(self, fields, array=None):
        raw = pack({**self.context, **fields}, array)
        transfer(self.process.stdin.fileno(), raw)
        self.sent += len(raw)

    def read(self):
        meta, array, count = receive(self.process.stdout.fileno())
        self.received += count
        return meta, array

    def stop(self):
        try:
            if self.process.poll() is None:
                self.send({"command": "stop"})
            code = self.process.wait(timeout=10)
            if code:
                raise RuntimeError("OWNER_EXIT_" + str(code))
        finally:
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait(timeout=10)
            self.process.stdin.close()
            self.process.stdout.close()


def aggregate(replies, b, iteration, model, session, mu, owner_count):
    owners = [meta.get("owner") for meta, _ in replies]
    if sorted(owners) != list(range(owner_count)):
        raise ValueError("DUPLICATE_OR_MISSING_OWNER")
    digest = sha(np.ascontiguousarray(b, dtype="<f8").tobytes())
    loss, grad = mu * float(np.sum(b * b)) / 2, mu * b.copy()
    for meta, local in sorted(replies, key=lambda item: item[0]["owner"]):
        expected = {"status": "ok", "round": iteration, "model_id": model, "session": session, "input_sha": digest}
        if any(meta.get(k) != v for k, v in expected.items()):
            raise ValueError("STALE_OR_INCOMPATIBLE_RESULT")
        if local.shape != b.shape or not np.isfinite(local).all() or not np.isfinite(meta["loss"]):
            raise ValueError("BAD_LOCAL_RESULT")
        loss += meta["loss"]
        grad += local
    return loss, grad


def run_arm(mode, repeat, input_path, shards, model, shape, mu, steps, step, log):
    started, parent_cpu = time.perf_counter(), time.process_time()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with np.load(input_path, allow_pickle=False) as z:
        data = {key: z[key] for key in KEYS}
    session = mode + "-" + str(repeat)
    b = np.zeros(shape)
    trajectory = [b.copy()]
    record = {"mode": mode, "repeat": repeat, "session": session, "process_starts": 0,
              "startup_wall": 0., "shutdown_wall": 0., "iteration_wall": 0.,
              "worker_compute_wall_sum": 0., "worker_compute_cpu_sum": 0.,
              "request_bytes": 0, "response_bytes": 0, "owner_pids": []}
    workers = []

    def start(iteration):
        tick = time.perf_counter()
        for owner, path in enumerate(shards):
            workers.append(Client(path, owner, model, session, iteration, log))
        for worker in workers:
            record["owner_pids"].append(worker.ready()["pid"])
        record["process_starts"] += len(workers)
        record["startup_wall"] += time.perf_counter() - tick

    def stop():
        tick, errors = time.perf_counter(), []
        for worker in workers:
            try:
                worker.stop()
            except Exception as exc:
                errors.append(type(exc).__name__)
            record["request_bytes"] += worker.sent
            record["response_bytes"] += worker.received
        workers.clear()
        record["shutdown_wall"] += time.perf_counter() - tick
        if errors:
            raise RuntimeError("OWNER_CLEANUP_FAILED:" + ",".join(errors))

    try:
        if mode == "persistent":
            start(0)
        for iteration in range(steps):
            if mode == "restart":
                start(iteration)
            tick = time.perf_counter()
            if mode == "central":
                _, grad = evaluate(b, data)
                grad += mu * b
            else:
                for worker in workers:
                    worker.send({"command": "evaluate", "round": iteration}, b)
                replies = [worker.read() for worker in workers]
                _, grad = aggregate(replies, b, iteration, model, session, mu, len(shards))
                record["worker_compute_wall_sum"] += sum(r[0]["wall"] for r in replies)
                record["worker_compute_cpu_sum"] += sum(r[0]["cpu"] for r in replies)
            if not np.isfinite(grad).all():
                raise ValueError("NONFINITE_GLOBAL_GRADIENT")
            b = b - step * grad
            trajectory.append(b.copy())
            record["iteration_wall"] += time.perf_counter() - tick
            if mode == "restart":
                stop()
    finally:
        if workers:
            stop()
    validation_start = time.perf_counter()
    loss, grad = evaluate(b, data)
    grad += mu * b
    record.update(final_objective=loss + mu * float(np.sum(b * b)) / 2,
                  gradient_norm=float(np.linalg.norm(grad)),
                  stationarity_gap_diagnostic=float(np.sum(grad * grad) / (2 * mu)),
                  validation_wall=time.perf_counter() - validation_start)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record["controller_cpu"] = time.process_time() - parent_cpu
    record["child_cpu_full"] = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    record["total_cpu"] = record["controller_cpu"] + record["child_cpu_full"]
    record["full_wall"] = time.perf_counter() - started
    return record, np.stack(trajectory)


def protocol_probe(path, model, shape, mu, log):
    started, parent_cpu = time.perf_counter(), time.process_time()
    children_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    worker = None
    result = {}
    receipts = {"session": "protocol-probe", "process_starts": 0, "exchanges": [],
                "startup_wall": 0., "shutdown_wall": 0.}
    b = np.zeros(shape)

    def exchange(name, fields, value):
        request = {**worker.context, **fields}
        parameter = np.ascontiguousarray(value, dtype="<f8")
        sent, received = worker.sent, worker.received
        tick = time.perf_counter()
        worker.send(fields, value)
        meta, array = worker.read()
        elapsed = time.perf_counter() - tick
        response_array = None if array is None else {
            "shape": list(array.shape), "bytes": array.nbytes,
            "sha256": sha(np.ascontiguousarray(array, dtype="<f8").tobytes())}
        receipts["exchanges"].append({
            "name": name, "request_meta": request,
            "request_parameter": {"shape": list(parameter.shape), "bytes": parameter.nbytes,
                                  "sha256": sha(parameter.tobytes())},
            "response_meta": meta, "response_array": response_array,
            "round_trip_wall": elapsed, "request_frame_bytes": worker.sent - sent,
            "response_frame_bytes": worker.received - received})
        return meta, array

    try:
        tick = time.perf_counter()
        worker = Client(path, 0, model, "protocol-probe", 0, log)
        receipts["process_starts"] = 1
        receipts["ready_meta"] = worker.ready()
        receipts["ready_response_bytes"] = worker.received
        receipts["startup_wall"] = time.perf_counter() - tick
        first = exchange("first", {"command": "evaluate", "round": 0}, b)
        duplicate = exchange("exact_repeat", {"command": "evaluate", "round": 0}, b)
        result["exact_repeat_cached_once"] = (
            first[0].get("status") == duplicate[0].get("status") == "ok"
            and first[0].get("cached") is False and duplicate[0].get("cached") is True
            and first[0].get("compute_calls") == duplicate[0].get("compute_calls") == 1
            and first[0].get("input_sha") == duplicate[0].get("input_sha") == sha(b.tobytes())
            and first[0].get("loss") == duplicate[0].get("loss")
            and np.array_equal(first[1], duplicate[1]))
        attempts = (({"round": 0}, b + .01, "ROUND_CONFLICT"),
                    ({"round": 2}, b, "ROUND_ORDER"),
                    ({"round": 1, "model_id": "wrong-version"}, b, "IDENTITY_MISMATCH"),
                    ({"round": 1, "session": "old-session"}, b, "IDENTITY_MISMATCH"),
                    ({"round": 1, "command": "unknown"}, b, "BAD_COMMAND"))
        for index, (fields, value, reason) in enumerate(attempts):
            rejected, array = exchange("request_rejection_" + str(index),
                                       {"command": "evaluate", **fields}, value)
            result["request_rejection_" + str(index)] = rejected.get("status") == "rejected" and rejected.get("reason") == reason and array is None
        next_reply = exchange("next_round", {"command": "evaluate", "round": 1}, b)
        result["rejections_preserve_round_and_calls"] = (
            next_reply[0].get("status") == "ok" and next_reply[0].get("round") == 1
            and next_reply[0].get("cached") is False and next_reply[0].get("compute_calls") == 2
            and next_reply[0].get("input_sha") == sha(b.tobytes()))
        for name, replies, iteration in (("missing_owner", [first], 0), ("duplicate_owner", [first, first], 0), ("stale_result", [next_reply], 0)):
            try:
                aggregate(replies, b, iteration, model, "protocol-probe", mu, 1 if name == "stale_result" else 2)
            except ValueError:
                result[name] = True
            else:
                result[name] = False
    finally:
        if worker is not None:
            tick, sent = time.perf_counter(), worker.sent
            try:
                worker.stop()
            finally:
                receipts["shutdown_wall"] = time.perf_counter() - tick
                receipts["stop_request_bytes"] = worker.sent - sent
                receipts["request_bytes"], receipts["response_bytes"] = worker.sent, worker.received
                receipts["worker_exit_code"] = worker.process.returncode
        children_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipts["controller_cpu"] = time.process_time() - parent_cpu
        receipts["child_cpu_full"] = (children_after.ru_utime + children_after.ru_stime
                                      - children_before.ru_utime - children_before.ru_stime)
        receipts["total_cpu"] = receipts["controller_cpu"] + receipts["child_cpu_full"]
        executed = [entry["response_meta"] for entry in receipts["exchanges"]
                    if entry["response_meta"].get("status") == "ok"
                    and entry["response_meta"].get("cached") is False]
        receipts["worker_compute_wall_sum"] = sum(entry["wall"] for entry in executed)
        receipts["worker_compute_cpu_sum"] = sum(entry["cpu"] for entry in executed)
        receipts["computed_responses"] = len(executed)
        receipts["full_wall"] = time.perf_counter() - started
        receipts["scope"] = ("One extra process outside the three arm clocks; full probe includes "
                             "startup, all requests, receipt construction and shutdown. Cached "
                             "response timestamps are retained but excluded from compute sums.")
    return result, receipts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--data")
    parser.add_argument("--owners", type=int, default=2)
    parser.add_argument("--steps", type=int, default=24)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--mu", type=float, default=1.)
    args = parser.parse_args()
    if not 2 <= args.owners <= 4 or not 1 <= args.steps <= 64 or not 1 <= args.repeats <= 6 or not np.isfinite(args.mu) or args.mu <= 0:
        raise ValueError("INVALID_EXPERIMENT_BUDGET")
    task_started = time.perf_counter()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    if args.data:
        with np.load(args.data, allow_pickle=False) as z:
            data = {key: z[key] for key in KEYS}
    else:
        data = fixture()
    shape = validate_data(data, True)
    if min(len(data["phi"]), len(data["anchor_phi"])) < args.owners:
        raise ValueError("EMPTY_SHARD")
    input_path = out / "DATA.npz"
    np.savez(input_path, **data)
    source = {name: sha(Path(__file__).with_name(name).read_bytes()) for name in ("run.py", "owner_core.py")}
    binding = {"schema": "pft.shared-softmax.owner.v1", "input_sha": sha(input_path.read_bytes()),
               "mu": args.mu, "owners": args.owners, "steps": args.steps, "source": source,
               "registered_protocol_sha256": sha(Path(__file__).with_name("PROTOCOL.json").read_bytes())}
    model = sha(json.dumps(binding, sort_keys=True).encode())
    l_bound = args.mu + .5 * (np.dot(data["weights"], np.sum(data["phi"] ** 2, axis=1)) +
                              np.dot(data["anchor_weights"], np.sum(data["anchor_phi"] ** 2, axis=1)))
    shard_paths = []
    for owner in range(args.owners):
        shard = {key: array[owner::args.owners] for key, array in data.items()}
        path = out / ("shard_" + str(owner) + ".npz")
        np.savez(path, **shard)
        shard_paths.append(path)
    protocol = {**binding, "model_id": model, "fixture": not bool(args.data), "repeats": args.repeats,
                "shape": shape, "rows": len(data["phi"]), "anchor_rows": len(data["anchor_phi"]),
                "lipschitz_upper": l_bound, "step": 1 / l_bound,
                "same_host_only": True, "blas_threads_requested": 1}
    (out / "BOUND_PROTOCOL.json").write_text(json.dumps(protocol, indent=2) + "\n")
    records, trajectories = [], {}
    modes = ("central", "restart", "persistent")
    with open(out / "worker_stderr.log", "wb") as log:
        probe, probe_receipts = protocol_probe(shard_paths[0], model, shape, args.mu, log)
        if not all(probe.values()):
            raise RuntimeError("PROTOCOL_PROBE_FAILED")
        for repeat in range(args.repeats):
            for mode in modes[repeat % 3:] + modes[:repeat % 3]:
                record, values = run_arm(mode, repeat, input_path, shard_paths, model, shape,
                                         args.mu, args.steps, 1 / l_bound, log)
                records.append(record)
                trajectories[mode + "_" + str(repeat)] = values
    np.savez(out / "TRAJECTORIES.npz", **trajectories)
    reference = trajectories["central_0"]
    comparisons = {key: float(np.max(np.abs(value - reference))) for key, value in trajectories.items()}
    gates = {"all_iterates_agree": max(comparisons.values()) <= 1e-11,
             "all_gradient_norms_small": max(r["gradient_norm"] for r in records) <= 1e-6,
             "process_counts_correct": all(r["process_starts"] == (0 if r["mode"] == "central" else args.owners * (args.steps if r["mode"] == "restart" else 1)) for r in records)}
    result = {"schema": "pft.persistent-owner.benchmark.v1", "completed": True,
              "scope": "single-host CPU NumPy full-softmax optimization, not physical decentralization or LLM training",
              "python": platform.python_version(), "numpy": np.__version__, "platform": platform.system(),
              "controller_threads_observed_after_optimization": len(list(Path("/proc/self/task").iterdir())) if Path("/proc/self/task").exists() else None,
              "protocol": protocol, "records": records, "maximum_iterate_errors": comparisons,
              "protocol_probe": probe,
               "protocol_probe_receipts": probe_receipts,
              "gates": gates, "all_gates_passed": all(gates.values()),
              "numerical_note": "ordinary F64 stationarity diagnostics; no interval error enclosure",
              "timing_scope": "arm wall includes input loading, all subprocess startup/shutdown, IPC, iteration and final acceptance; task wall adds shared data staging and archive writing up to result creation",
              "task_wall_before_result_write": time.perf_counter() - task_started}
    (out / "RESULTS.json").write_text(json.dumps(result, indent=2) + "\n")
    manifest = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())} for p in sorted(out.iterdir()) if p.is_file()}
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"completed": True, "all_gates_passed": result["all_gates_passed"], "records": len(records)}))
    return 0 if result["all_gates_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
