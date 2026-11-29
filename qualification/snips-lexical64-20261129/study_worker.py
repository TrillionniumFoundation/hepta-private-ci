"""One fresh-process development search or final-fit trial."""
import argparse
import json
import os
import platform
import resource
import sys
from pathlib import Path

THREAD_KEYS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")
if any(os.environ.get(key) != "1" for key in THREAD_KEYS):
    raise RuntimeError("run through run_experiment.py with the frozen single-thread environment")

import numpy as np

from study_common import ROOT, clock, elapsed, features, json_bytes, load_rows, metrics, protocol, sha
from study_models import fit, sgd


def write_synced(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    returned = path.read_bytes()
    if returned != raw:
        raise ValueError("persistence byte mismatch: " + str(path))
    return {"path": path.name, "bytes": len(raw), "sha256": sha(raw)}


def persist(out, weights, state, scores, packets):
    result = []
    path = out / "state.npz"
    arrays = {"weights": weights, **state}
    with path.open("xb") as stream:
        np.savez(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())
    with np.load(path, allow_pickle=False) as restored:
        if set(restored.files) != set(arrays):
            raise ValueError("state member mismatch")
        for name, array in arrays.items():
            if restored[name].dtype != array.dtype or restored[name].shape != array.shape or restored[name].tobytes() != array.tobytes():
                raise ValueError("state readback mismatch: " + name)
    raw = path.read_bytes()
    result.append({"path": path.name, "bytes": len(raw), "sha256": sha(raw)})
    path = out / "holdout_scores.npy"
    with path.open("xb") as stream:
        np.save(stream, scores, allow_pickle=False)
        stream.flush()
        os.fsync(stream.fileno())
    restored = np.load(path, allow_pickle=False)
    if restored.dtype != scores.dtype or restored.tobytes() != scores.tobytes():
        raise ValueError("score readback mismatch")
    raw = path.read_bytes()
    result.append({"path": path.name, "bytes": len(raw), "sha256": sha(raw)})
    for index, payload in enumerate(packets):
        result.append(write_synced(out / f"cell-{index}.bin", payload))
    descriptor = os.open(out, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return result


def environment():
    optional = {}
    for path in ("/proc/self/cgroup", "/sys/fs/cgroup/cpu.max", "/sys/fs/cgroup/memory.max"):
        try:
            optional[path] = Path(path).read_text()
        except OSError as error:
            optional[path] = {"unavailable": str(error)}
    mounts = []
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        left, right = line.split(" - ", 1)
        mount = left.split()[4]
        if str(ROOT) == mount or str(ROOT).startswith(mount.rstrip("/") + "/"):
            mounts.append((len(mount), mount, right.split()[0]))
    _, mount, filesystem = max(mounts) if mounts else (0, "unknown", "unknown")
    return {
        "python": sys.version, "python_executable": sys.executable, "platform": platform.platform(),
        "numpy": np.__version__, "numpy_build": np.__config__.CONFIG,
        "threads": {key: os.environ.get(key) for key in THREAD_KEYS},
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "filesystem": {"mount": mount, "type": filesystem},
        "cgroup": optional,
        "scope": "cold Python process; ordinary OS cache; source acquisition separate; no production owner checks",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("select", "trial"))
    parser.add_argument("--method", choices=("ridge", "rls", "sgd", "delta_reference", "prototype"))
    parser.add_argument("--cells", type=int, default=1, choices=(1, 2, 4))
    parser.add_argument("--selected", type=Path)
    parser.add_argument("--selected-sha256")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    started = clock()
    config, harness_sha = protocol()
    args.out.mkdir(parents=True, exist_ok=False)
    phases = {}
    begin = clock()
    rows = load_rows(config)
    phases["load_verify_derive"] = elapsed(begin)
    begin = clock()
    x, y, labels, roles, identities = features(rows, config)
    phases["encode"] = elapsed(begin)
    common = {
        "protocol_sha256": sha((ROOT / "PROTOCOL.json").read_bytes()),
        "harness_manifest_sha256": harness_sha, "data_manifest_sha256": config["data_manifest_sha256"],
        "derived_rows_sha256": config["derived_rows_sha256"],
        "feature_matrix_sha256": sha(x.astype("<f8", copy=False).tobytes()),
        "feature_shape": list(x.shape), "target_matrix_sha256": sha(y.tobytes()),
        "role_counts": {role: int(np.count_nonzero(roles == role)) for role in ("fit", "dev", "holdout")},
        "phases": phases,
    }
    if args.mode == "select":
        begin = clock()
        fit_mask, dev_mask = roles == "fit", roles == "dev"
        grid, best = [], None
        for rate in config["sgd"]["learning_rate_grid"]:
            _, checkpoints, updates = sgd(x[fit_mask], y[fit_mask], rate, 20, config["seed"], capture_epochs=(1, 5, 20))
            for epochs in config["sgd"]["epoch_grid"]:
                scores = x[dev_mask] @ checkpoints[epochs].T
                observation = {"learning_rate": rate, "epochs": epochs, "development": metrics(scores, y[dev_mask])}
                grid.append(observation)
                if best is None or observation["development"]["mse"] < best["development"]["mse"] - 1e-12 or (
                    abs(observation["development"]["mse"] - best["development"]["mse"]) <= 1e-12
                    and (epochs, rate) < (best["epochs"], best["learning_rate"])
                ):
                    best = observation
        phases["development_search"] = elapsed(begin)
        result = {
            **common, "schema": "snips.lexical64.selection.v1", "mode": "select",
            "selected": best, "grid": grid, "holdout_evaluated": False,
            "environment": environment(), "worker_elapsed": elapsed(started),
        }
    else:
        selected_raw = args.selected.read_bytes()
        if sha(selected_raw) != args.selected_sha256:
            raise ValueError("development selection changed")
        selection = json.loads(selected_raw)
        if selection["harness_manifest_sha256"] != harness_sha or selection["holdout_evaluated"] is not False:
            raise ValueError("selection provenance mismatch")
        selected = selection["selected"]
        train_mask, test_mask = roles != "holdout", roles == "holdout"
        train_ids = [identity for identity, include in zip(identities, train_mask, strict=True) if include]
        begin = clock()
        weights, state, packets, extra = fit(
            args.method, x[train_mask], y[train_mask], labels[train_mask], train_ids,
            args.cells, selected, config,
        )
        phases["fit_transport_reduce"] = elapsed(begin)
        begin = clock()
        heldout_scores = x[test_mask] @ weights.T
        training_metrics = metrics(x[train_mask] @ weights.T, y[train_mask])
        heldout_metrics = metrics(heldout_scores, y[test_mask])
        objective = 0.5 * training_metrics["mse"] + 0.005 * float(np.sum(weights * weights))
        phases["evaluation"] = elapsed(begin)
        begin = clock()
        artifacts = persist(args.out, weights, state, heldout_scores, packets)
        phases["persist_readback"] = elapsed(begin)
        result = {
            **common, "schema": "snips.lexical64.trial.v1", "mode": "trial", "method": args.method,
            "cells": args.cells, "selection_sha256": args.selected_sha256,
            "training": training_metrics, "holdout": heldout_metrics, "training_objective": objective,
            "method_observation": extra, "artifacts": artifacts,
            "weight_sha256": sha(weights.astype("<f8", copy=False).tobytes()),
            "heldout_score_sha256": sha(heldout_scores.astype("<f8", copy=False).tobytes()),
            "max_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "worker_elapsed": elapsed(started),
        }
    write_synced(args.out / "observation.json", json_bytes(result))
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
