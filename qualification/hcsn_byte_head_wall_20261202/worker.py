"""One original byte-head fit, retained scoring, or independent cold replay."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

ENTRY = time.perf_counter()
HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "hcsn_boundary_telemetry_20261201" / "byte_lm"
PARENTS = {
    25013: "8d0ee56537d952d5af56a3964c10bca3f47734048af6835c781d8c4dc209a400",
    25031: "c96c8996fc8050b592a11226b8512722c28445a7b24aa8dc08043fb1762d1bbf",
    25057: "83fac36875f64808bf7b4733f5a3a0bd310a92082887d1da02277ccc532f4c86",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def memory():
    available = next(int(r.split()[1]) for r in Path("/proc/meminfo").read_text().splitlines()
                     if r.startswith("MemAvailable:"))
    swapped = next(int(r.split()[1]) for r in Path("/proc/self/status").read_text().splitlines()
                   if r.startswith("VmSwap:"))
    return {"available_kib": available, "self_swap_kib": swapped}


def restore(adapter, seed):
    net, parent, history = adapter.restore(SOURCE, seed)
    if parent["sha256"] != PARENTS[seed]:
        raise ValueError("original parent identity mismatch")
    return net, parent, history


def dependencies(args):
    os.sched_setaffinity(0, {args.cpu})
    sys.path.insert(0, str(SOURCE))
    import numpy as np
    import scipy
    import torch
    import adapter

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    adapter.load_fused(args.library)
    versions = {"numpy": np.__version__, "scipy": scipy.__version__,
                "torch": str(torch.__version__), "python": sys.version}
    return np, torch, adapter, versions


def warm_backends(np, torch, adapter):
    """Charge this identical synthetic bootstrap before each resident window."""
    x = np.random.default_rng(451903).normal(size=(16, 9))
    base = np.zeros((16, 256))
    y = np.arange(16)
    obj = adapter.Objective(x, base, y)
    obj.major(np.zeros(obj.shape))
    adapter.fit(obj, "adam40")
    adapter.fit(obj, "lbfgs")


class Deadline(Exception):
    pass


def fit(np, torch, adapter, obj, args, update_start):
    from scipy.optimize import minimize

    fit_start = time.perf_counter()
    fit_cpu = time.process_time()
    deadline = update_start + args.budget
    trace = []
    best = None
    reason = "deadline"
    details = {}
    steps = 0

    def observe(w, value, gradient):
        nonlocal best
        elapsed = time.perf_counter() - update_start
        bound = float(np.square(gradient).sum() / (2 * adapter.LAM))
        if not (np.isfinite(value) and np.isfinite(gradient).all()):
            raise ValueError("nonfinite objective or gradient")
        row = {"evaluation": len(trace), "updates": steps, "elapsed": elapsed,
               "objective": float(value), "gradient_linf": float(abs(gradient).max()),
               "gap_upper_bound": bound, "before_deadline": elapsed <= args.budget}
        trace.append(row)
        if row["before_deadline"] and (best is None or value < best[1]["objective"]):
            best = (w.copy(), row.copy())
        return row

    w = np.zeros(obj.shape)
    if time.perf_counter() < deadline and args.method == "adam":
        tx, tb, ty = map(torch.from_numpy, (obj.x, obj.base, obj.y))
        tw = torch.zeros(obj.shape, dtype=torch.float64, requires_grad=True)
        opt = torch.optim.Adam([tw], lr=.03)
        while time.perf_counter() < deadline:
            opt.zero_grad(set_to_none=True)
            value = torch.nn.functional.cross_entropy(tb + tx @ tw, ty)
            value = value + .5 * adapter.LAM * tw.square().sum()
            value.backward()
            row = observe(tw.detach().numpy(), float(value.detach()), tw.grad.numpy())
            if not row["before_deadline"]:
                break
            if args.case == "quality" and row["gap_upper_bound"] <= .0005:
                reason = "training_certificate"
                break
            opt.step()
            steps += 1
    elif time.perf_counter() < deadline and args.method == "mm":
        while time.perf_counter() < deadline:
            value, gradient = obj.value_grad(w)
            row = observe(w, value, gradient)
            if not row["before_deadline"]:
                break
            if args.case == "quality" and row["gap_upper_bound"] <= .0005:
                reason = "training_certificate"
                break
            # Exactly Objective.major's original direction; keep its solve.
            w -= np.linalg.solve(obj.metric, gradient)
            steps += 1
    elif time.perf_counter() < deadline and args.method == "lbfgs":
        def objective(flat):
            if time.perf_counter() >= deadline:
                raise Deadline()
            value, gradient = obj.value_grad(flat.reshape(obj.shape))
            row = observe(flat.reshape(obj.shape), value, gradient)
            if not row["before_deadline"]:
                raise Deadline()
            return value, gradient.ravel()

        def accepted(_):
            nonlocal steps
            steps += 1

        try:
            result = minimize(objective, w.ravel(), jac=True, method="L-BFGS-B",
                              callback=accepted, options={"maxiter": 80, "gtol": 1e-8,
                              "ftol": 1e-13, "maxcor": 10})
            reason = "optimizer_exit"
            details = {"optimizer_success": bool(result.success),
                       "optimizer_message": str(result.message), "nit": result.nit,
                       "nfev": result.nfev}
        except Deadline:
            reason = "deadline"
    else:
        reason = "preparation_exhausted_budget"

    stopped = time.perf_counter()
    stopped_cpu = time.process_time()
    final_start = stopped
    if best is None:
        value, gradient = obj.value_grad(np.zeros(obj.shape))
        w = np.zeros(obj.shape)
        selected = {"objective": value, "gradient_linf": float(abs(gradient).max()),
                    "gap_upper_bound": float(np.square(gradient).sum() / (2 * adapter.LAM)),
                    "elapsed": None, "before_deadline": False, "updates": 0}
    else:
        w, selected = best
    value, gradient = obj.value_grad(w)
    check_error = abs(value - selected["objective"])
    if check_error > 1e-10:
        raise ValueError("independent selected-objective check failed")
    result = {"stop_reason": reason, "updates_attempted": steps, "trace": trace,
              "selected": selected, "candidate_available": best is not None,
              "fit_seconds": stopped - fit_start,
              "fit_cpu_seconds": stopped_cpu - fit_cpu,
              "candidate_phase_seconds": stopped - update_start,
              "deadline_overrun_seconds": max(0., stopped - deadline),
              "final_check_seconds": time.perf_counter() - final_start,
              "final_objective_error": check_error,
              "training_label_visits": len(trace) * len(obj.y), **details}
    return w, result


def producer(args):
    entry_memory = memory()
    np, torch, adapter, versions = dependencies(args)
    imports_end = time.perf_counter()
    corpus_start = time.perf_counter()
    train, dev, test = adapter.split(args.corpus.read_bytes())
    corpus_seconds = time.perf_counter() - corpus_start
    load_start = time.perf_counter()
    net, parent, history = restore(adapter, args.seed)
    load_seconds = time.perf_counter() - load_start
    warm_start = time.perf_counter()
    if args.mode == "resident":
        warm_backends(np, torch, adapter)
    bootstrap_seconds = time.perf_counter() - warm_start
    update_start = args.started if args.mode == "cold" else time.perf_counter()
    prep_start = time.perf_counter()
    x, base, y, mean, project, blocks = adapter.sample_fit(net, train)
    obj = adapter.Objective(x, base, y)
    prep_seconds = time.perf_counter() - prep_start
    arrays = {"x": x, "base": base, "y": y, "mean": mean, "project": project}
    identities = {k: hashlib.sha256(v.tobytes()).hexdigest() for k, v in arrays.items()}
    weights, result = fit(np, torch, adapter, obj, args, update_start)
    serialization_start = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=True)
    probe = np.frombuffer(train[:32], dtype=np.uint8).astype("int64")[None, :]
    hidden, logits = adapter.encoded(net, probe)
    design = np.column_stack(((hidden.reshape(-1, 32).astype("float64") - mean) @ project,
                              np.ones(32)))
    expected = logits.reshape(-1, 256).astype("float64") + design @ weights
    candidate = args.output / "candidate.npz"
    np.savez_compressed(candidate, weights=weights, mean=mean, project=project,
                        probe=probe, expected=expected)
    serialization_seconds = time.perf_counter() - serialization_start
    ready = time.perf_counter()
    record = {"seed": args.seed, "mode": args.mode, "method": args.method,
              "case": args.case, "budget": args.budget, "versions": versions,
              "parent_sha256": parent["sha256"], "arrays_sha256": identities,
              "blocks_sha256": blocks, "training_labels": len(y),
              "parameters": int(weights.size), "candidate_sha256": digest(candidate),
              "imports_seconds": imports_end - ENTRY,
              "corpus_seconds": corpus_seconds, "parent_load_seconds": load_seconds,
              "resident_bootstrap_seconds": bootstrap_seconds, "feature_seconds": prep_seconds,
              "serialization_and_probe_seconds": serialization_seconds,
              "resident_preparation_before_update_seconds": update_start - args.started,
              "service_candidate_ready_seconds": ready - update_start,
              "cold_candidate_ready_seconds": ready - args.started,
              "original_parent_pretraining_seconds": next(r["fit_seconds"] for r in
                    history["fit_records"] if r["step"] == 512),
              "current_machine_parent_pretraining_seconds": None,
              "cpu_affinity": sorted(os.sched_getaffinity(0)), "load_average": os.getloadavg(),
              "entry_memory": entry_memory, "ready_memory": memory(),
              "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, **result}
    write_json(args.output / "fit.json", record)
    print(json.dumps({"phase": "fit", "path": str(args.output),
                      "candidate_sha256": record["candidate_sha256"]}), flush=True)
    wait_start = time.perf_counter()
    if sys.stdin.readline().strip() != "score":
        raise RuntimeError("scoring requires controller seal acknowledgement")
    seal_path = args.output.parent / "seal.json"
    seal = json.loads(seal_path.read_text())
    if seal["candidates"].get(args.output.name) != digest(candidate):
        raise RuntimeError("candidate absent from or changed after seal")
    waited = time.perf_counter() - wait_start
    score_start = time.perf_counter()
    all_weights = {"candidate": weights, "unchanged": np.zeros_like(weights)}
    dev_bpc = adapter.eval_all(net, dev, mean, project, all_weights)
    dev_end = time.perf_counter()
    test_bpc = adapter.eval_all(net, test, mean, project, all_weights)
    score_end = time.perf_counter()
    scores = {"dev_bpc": dev_bpc, "test_bpc": test_bpc,
              "dev_seconds": dev_end - score_start, "test_seconds": score_end - dev_end,
              "held_scoring_seconds": score_end - score_start,
              "seal_wait_seconds": waited, "seal_sha256": digest(seal_path),
              "service_with_scoring_seconds": ready - update_start + score_end - score_start,
              "cold_with_scoring_seconds": ready - args.started + score_end - score_start,
              "score_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write_json(args.output / "scores.json", scores)
    print(json.dumps({"phase": "scored", "path": str(args.output)}), flush=True)


def replay(args):
    np, torch, adapter, versions = dependencies(args)
    imported = time.perf_counter()
    net, parent, _ = restore(adapter, args.seed)
    loaded = time.perf_counter()
    candidate = args.output / "candidate.npz"
    fit_record = json.loads((args.output / "fit.json").read_text())
    if digest(candidate) != fit_record["candidate_sha256"]:
        raise ValueError("adapter digest mismatch")
    with np.load(candidate, allow_pickle=False) as data:
        hidden, logits = adapter.encoded(net, data["probe"])
        h = hidden.reshape(-1, 32).astype("float64")
        design = np.column_stack(((h - data["mean"]) @ data["project"], np.ones(len(h))))
        actual = logits.reshape(-1, 256).astype("float64") + design @ data["weights"]
        error = float(abs(actual - data["expected"]).max())
        decisions = bool(np.array_equal(actual.argmax(1), data["expected"].argmax(1)))
    result = {"versions": versions, "parent_sha256": parent["sha256"],
              "max_logit_error": error, "decisions_equal": decisions,
              "pass": error <= 1e-6 and decisions,
              "imports_seconds": imported - ENTRY, "parent_load_seconds": loaded - imported,
              "adapter_and_next_use_seconds": time.perf_counter() - loaded}
    print(json.dumps(result, allow_nan=False), flush=True)


def preflight(args):
    np, torch, adapter, versions = dependencies(args)
    warm_backends(np, torch, adapter)
    train, _, _ = adapter.split(args.corpus.read_bytes())
    net, parent, _ = restore(adapter, args.seed)
    x, base, y, mean, project, _ = adapter.sample_fit(net, train)
    obj = adapter.Objective(x, base, y)
    analytic_value, analytic_gradient = obj.value_grad(np.zeros(obj.shape))
    weights = torch.zeros(obj.shape, dtype=torch.float64, requires_grad=True)
    value = torch.nn.functional.cross_entropy(torch.from_numpy(base) + torch.from_numpy(x) @ weights,
                                              torch.from_numpy(y)) + .005 * weights.square().sum()
    value.backward()
    error = float(abs(analytic_gradient - weights.grad.numpy()).max())
    archive_start = time.perf_counter()
    archive = args.output / f"training_arrays-{args.seed}.npz"
    np.savez_compressed(archive, x=x, base=base, y=y, mean=mean, project=project)
    archive_seconds = time.perf_counter() - archive_start
    report = {"versions": versions, "parent_sha256": parent["sha256"],
              "zero_objective_error": abs(analytic_value - float(value.detach())),
              "zero_gradient_error": error, "shape": list(obj.shape), "labels": len(y),
              "gram_identity_error": float(abs(x.T @ x / len(x) - np.eye(9)).max()),
              "array_archive_seconds": archive_seconds, "array_archive_sha256": digest(archive),
              "memory": memory(), "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "pass": error <= 1e-10 and abs(analytic_value - float(value.detach())) <= 1e-10}
    print(json.dumps(report, allow_nan=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("fit", "replay", "preflight"))
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--mode", choices=("cold", "resident"))
    parser.add_argument("--method", choices=("mm", "adam", "lbfgs"))
    parser.add_argument("--case", choices=("budget", "quality"))
    parser.add_argument("--budget", type=float)
    parser.add_argument("--started", type=float)
    arguments = parser.parse_args()
    {"fit": producer, "replay": replay, "preflight": preflight}[arguments.action](arguments)
