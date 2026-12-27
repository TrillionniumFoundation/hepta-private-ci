"""Prepare declared disjoint packets from the pinned TRAIN cache; never solve alpha."""

import argparse
import io
import json
from pathlib import Path
import time

import numpy as np

from wire import HERE, canonical, digest, freeze, regular_bytes, require, write_new


def lse(values):
    maximum = values.max(axis=1)
    return maximum + np.log(np.exp(values - maximum[:, None]).sum(axis=1))


def validate_training(data, shape):
    require(set(data) == {"hidden", "protected_hidden", "class_logits", "rest_logsumexp", "maximum_logits",
                         "own_logits", "parent_nll", "parent_gradient", "classes", "labels"}, "TRAIN schema")
    n, m, d, c, v = (shape[key] for key in ("training_rows", "protection_rows", "features", "classes", "vocabulary"))
    expected = {"hidden": (n, d), "protected_hidden": (m, d), "class_logits": (n, c), "rest_logsumexp": (n,),
                "maximum_logits": (n,), "own_logits": (n,), "parent_nll": (n,), "parent_gradient": (d, c)}
    result = {}
    for name, dimensions in expected.items():
        value = data[name]
        require(value.shape == dimensions and value.dtype.kind in "fiu" and np.isfinite(value).all(),
                "TRAIN array " + name)
        result[name] = value.astype(np.float64)
    require(data["labels"].dtype.kind in "iu" and data["labels"].shape == (n,), "TRAIN labels")
    require(data["classes"].dtype.kind in "iu" and data["classes"].shape == (c,)
            and np.array_equal(data["classes"], np.unique(data["labels"])), "TRAIN coordinates")
    require(np.all((data["labels"] >= 0) & (data["labels"] < v)), "TRAIN vocabulary")
    result.update(labels=data["labels"].astype(np.int64), classes=data["classes"].astype(np.int64))
    normalizer = np.logaddexp(lse(result["class_logits"]), result["rest_logsumexp"])
    require(np.max(np.abs(normalizer - result["own_logits"] - result["parent_nll"])) <= 1e-10,
            "original per-example NLL oracle")
    return result


def make_problem(training, profile, protocol, freeze_sha, sources):
    n, m, c = (profile[key] for key in ("training_rows", "protection_rows", "classes"))
    h, p = training["hidden"][:n], training["protected_hidden"][:m]
    selected = training["class_logits"][:n, :c].copy()
    tail = training["rest_logsumexp"][:n].copy()
    if c < len(training["classes"]):
        tail = np.logaddexp(tail, lse(training["class_logits"][:n, c:]))
    classes, labels = training["classes"][:c], training["labels"][:n]
    normalizer = np.logaddexp(lse(selected), tail)
    gradient = h.T @ (np.exp(selected - normalizer[:, None]) - (labels[:, None] == classes)) / n
    full = n == len(training["hidden"]) and c == len(training["classes"])
    gradient_error = float(np.linalg.norm(gradient - training["parent_gradient"])) if full else None
    if full:
        require(gradient_error <= 1e-10 * max(1.0, float(np.linalg.norm(training["parent_gradient"]))),
                "original parent gradient Frobenius oracle")
    scale = float(np.trace(h.T @ h / n) / h.shape[1])
    ridge = float(protocol["rho"] * scale)
    require(ridge > 0 and np.isfinite(ridge), "positive finite trace-scaled ridge required")
    q = protocol["beta"] * (p.T @ p) / m + ridge * np.eye(h.shape[1])
    require(np.array_equal(q, q.T), "Q must be exactly symmetric")
    np.linalg.cholesky(q)
    direction = -np.linalg.solve(q, gradient)
    residual = float(np.linalg.norm(q @ direction + gradient))
    require(np.isfinite(direction).all() and residual <= 1e-8 * max(1.0, float(np.linalg.norm(gradient))),
            "Q proposal residual")
    core = {"protocol_id": protocol["id"], "profile": profile["id"],
            "source_training_sha256": protocol["training"]["sha256"], "source_freeze_sha256": freeze_sha,
            "executed_source_sha256": {name: sources[name] for name in ("wire.py", "owner_worker.py")},
            "training_rows": n, "protection_rows": m, "features": h.shape[1], "classes": c,
            "vocabulary": protocol["training"]["dimensions"]["vocabulary"], "class_ids": classes.tolist(),
            "beta": protocol["beta"], "rho": protocol["rho"], "ridge": ridge,
            "direction_sha256": digest(direction.tobytes()), "direction_squared": float(np.sum(direction * direction)),
            "proposal": "fresh D=-solve(lambda I+beta P.T P/M, this problem's parent CE gradient)",
            "proposal_residual_norm": residual, "original_full_parent_gradient_error": gradient_error,
            "alpha_domain": [0.0, 1.0], "gap_tolerance": protocol["gap_tolerance"],
            "max_iterations": protocol["max_iterations"], "calibration_loaded": False, "final_data_loaded": False,
            "subset_is_distinct_objective": n != len(training["hidden"]) or c != len(training["classes"])}
    context_sha = digest(canonical(core))
    packets = []
    for owner in (0, 1):
        ii, jj = np.arange(owner, n, 2), np.arange(owner, m, 2)
        meta = {"schema": "pft.physical-ce.packet.v1", "owner": owner, "context": core,
                "context_sha256": context_sha, "training_indices": ii.tolist(), "protection_indices": jj.tolist()}
        buffer = io.BytesIO()
        np.savez_compressed(buffer, metadata=np.frombuffer(canonical(meta), dtype=np.uint8),
            hidden=h[ii], protected_hidden=p[jj], class_logits=selected[ii], rest_logsumexp=tail[ii],
            own_logits=training["own_logits"][:n][ii], parent_nll=training["parent_nll"][:n][ii],
            labels=labels[ii], classes=classes, direction=direction)
        packets.append(buffer.getvalue())
    manifest = {"schema": "pft.physical-ce.problem.v1", "context": core, "context_sha256": context_sha,
                "packets": {str(i): {"sha256": digest(raw), "bytes": len(raw)} for i, raw in enumerate(packets)}}
    return manifest, packets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--problem", choices=("full_cache", "colab_bounded"), required=True)
    for name in ("training", "source-freeze-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    source = freeze(args.source_freeze_sha256)
    protocol = json.loads(regular_bytes(HERE / "PROTOCOL.json", 32768))
    require(Path(args.training).name == "TRAINING_OBSERVATIONS.npz", "only the declared TRAIN cache is allowed")
    raw = regular_bytes(args.training, protocol["training"]["bytes"])
    require(len(raw) == protocol["training"]["bytes"] and digest(raw) == protocol["training"]["sha256"],
            "TRAIN file identity mismatch")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        training = validate_training({key: archive[key].copy() for key in archive.files},
                                     protocol["training"]["dimensions"])
    manifest, packets = make_problem(training, protocol["problems"][args.problem], protocol,
                                     args.source_freeze_sha256, source["files"])
    output = Path(args.out)
    require(output.is_absolute(), "absolute output path required")
    output.mkdir(parents=True, exist_ok=False)
    for owner, packet in enumerate(packets):
        require(len(packet) <= 16777216, "packet size limit")
        write_new(output / ("owner_" + str(owner) + ".npz"), packet)
    write_new(output / "PROBLEM.json", canonical(manifest))
    write_new(output / "PREPARATION.json", canonical({"problem_sha256": digest(canonical(manifest)),
        "training_sha256": digest(raw), "packet_bytes": sum(map(len, packets)),
        "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu,
        "scope": "central hashing, deterministic subset/recompression and Q direction; no scalar solve",
        "alpha_solution_computed": False, "central_preparation_cost_must_be_included": True}))
    require(digest(regular_bytes(args.training, len(raw))) == digest(raw), "TRAIN input changed")
    freeze(args.source_freeze_sha256)
    print(json.dumps({"problem_sha256": digest(canonical(manifest)), "out": str(output),
                      "alpha_solution_computed": False}, sort_keys=True))


if __name__ == "__main__":
    main()
