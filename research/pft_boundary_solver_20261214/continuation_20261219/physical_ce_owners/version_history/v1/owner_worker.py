"""Compute fresh local unnormalized CE ray sums; no solver or old result input."""

import argparse
import io
import json
import os
from pathlib import Path
import platform
import time
import zipfile

import numpy as np

from wire import canonical, digest, freeze, regular_bytes, request_value, require, write_new


def packet_arrays(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(len(archive.infolist()) == 10 and sum(i.file_size for i in archive.infolist()) <= 41943040,
                "packet expanded size limit")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        require(set(archive.files) == {"metadata", "hidden", "protected_hidden", "class_logits",
                "rest_logsumexp", "own_logits", "parent_nll", "labels", "classes", "direction"},
                "unexpected owner packet arrays")
        arrays = {name: archive[name].copy() for name in archive.files}
    require(arrays["metadata"].dtype == np.uint8 and arrays["metadata"].ndim == 1, "metadata encoding")
    meta = json.loads(arrays.pop("metadata").tobytes())
    core = meta["context"]
    require(meta["schema"] == "pft.physical-ce.packet.v1" and meta["owner"] in (0, 1),
            "owner packet identity")
    require(digest(canonical(core)) == meta["context_sha256"], "context digest mismatch")
    n, m, d, c = len(meta["training_indices"]), len(meta["protection_indices"]), core["features"], core["classes"]
    require(meta["training_indices"] == list(range(meta["owner"], core["training_rows"], 2))
            and meta["protection_indices"] == list(range(meta["owner"], core["protection_rows"], 2)),
            "owner row coverage mismatch")
    for name, shape in {"hidden": (n, d), "protected_hidden": (m, d), "class_logits": (n, c),
                        "rest_logsumexp": (n,), "own_logits": (n,), "parent_nll": (n,),
                        "direction": (d, c)}.items():
        array = arrays[name]
        require(array.dtype == np.float64 and array.shape == shape and np.isfinite(array).all(),
                "invalid packet array: " + name)
    require(arrays["classes"].dtype == np.int64 and arrays["classes"].tolist() == core["class_ids"],
            "writable coordinates mismatch")
    require(arrays["labels"].dtype == np.int64 and arrays["labels"].shape == (n,)
            and np.all((arrays["labels"] >= 0) & (arrays["labels"] < core["vocabulary"])), "label schema")
    require(digest(arrays["direction"].tobytes()) == core["direction_sha256"], "direction bytes mismatch")
    return arrays, meta


def scalar_sums(arrays, alpha):
    h, p, direction = arrays["hidden"], arrays["protected_hidden"], arrays["direction"]
    n, m = len(h), len(p)
    projection, protected = h @ direction, p @ direction
    protected_norm = float(np.sum(protected * protected))
    ce = derivative = curvature = ce_upper = oracle_error = 0.0
    if n:
        selected, tail, own = arrays["class_logits"], arrays["rest_logsumexp"], arrays["own_logits"]
        mask = arrays["labels"][:, None] == arrays["classes"][None, :]
        inside = mask.any(axis=1)
        require(np.array_equal(selected[inside, mask[inside].argmax(axis=1)], own[inside]),
                "selected targets disagree with original cache")
        shift = np.maximum(selected.max(axis=1), tail)
        base, tail, target = selected - shift[:, None], tail - shift, own - shift
        parent_peak = np.maximum(base.max(axis=1), tail)
        parent_lse = parent_peak + np.log(np.exp(base - parent_peak[:, None]).sum(axis=1)
                                         + np.exp(tail - parent_peak))
        oracle_error = float(np.max(np.abs(parent_lse - target - arrays["parent_nll"])))
        require(oracle_error <= 1e-10, "per-example parent NLL oracle failed")
        changed = base + alpha * projection
        peak = np.maximum(changed.max(axis=1), tail)
        mass, outside = np.exp(changed - peak[:, None]), np.exp(tail - peak)
        normalizer = mass.sum(axis=1) + outside
        probs, outside = mass / normalizer[:, None], outside / normalizer
        target_direction = np.sum(projection * mask, axis=1)
        ce = float(np.sum(peak + np.log(normalizer) - target - alpha * target_direction))
        mean = np.sum(probs * projection, axis=1)
        derivative = float(np.sum(mean - target_direction))
        curvature = float(np.sum(np.sum(probs * (projection - mean[:, None]) ** 2, axis=1)
                                 + outside * mean ** 2))
        ranges = np.maximum(projection.max(axis=1), 0) - np.minimum(projection.min(axis=1), 0)
        ce_upper = float(np.sum(ranges * ranges) / 4)
    values = [ce, derivative, curvature, 0.5 * alpha * alpha * protected_norm,
              alpha * protected_norm, protected_norm]
    require(np.isfinite(values).all(), "nonfinite scalar response")
    names = ("ce_value_sum", "ce_derivative_sum", "ce_curvature_sum",
             "protection_half_squared_sum", "protection_derivative_sum", "protection_curvature_sum")
    return dict(training_rows=n, protection_rows=m, **dict(zip(names, values))), {
        "ce_curvature_upper_sum": ce_upper, "protection_direction_squared": protected_norm,
        "direction_squared": float(np.sum(direction * direction)), "parent_nll_max_error": oracle_error}


def evaluate(packet, request_raw, executed_sources):
    wall, cpu = time.perf_counter(), time.process_time()
    request = request_value(request_raw)
    arrays, meta = packet_arrays(packet)
    owner, core = meta["owner"], meta["context"]
    require(request["packets"][str(owner)] == {"sha256": digest(packet), "bytes": len(packet)},
            "request is for another owner packet")
    require(request["context_sha256"] == meta["context_sha256"]
            and request["source_freeze_sha256"] == core["source_freeze_sha256"], "request context mismatch")
    require(executed_sources == core["executed_source_sha256"], "executed owner source mismatch")
    require(all(os.environ.get(name) == "1" for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")),
            "owner thread limits must precede Python import")
    values, invariants = scalar_sums(arrays, float.fromhex(request["alpha_hex"]))
    try:
        machine = Path("/etc/machine-id").read_bytes().strip()
    except OSError:
        machine = b""
    node = digest(machine + b"\n" + platform.node().encode()) if machine else None
    return {"schema": "pft.physical-ce.response.v1", "run_id": request["run_id"],
            "round": request["round"], "alpha_hex": request["alpha_hex"], "owner": owner,
            "request_sha256": digest(request_raw), "problem_sha256": request["problem_sha256"],
            "context_sha256": meta["context_sha256"], "packet_sha256": digest(packet),
            "executed_source_sha256": executed_sources, "launch_source_sha256": executed_sources["owner_worker.py"],
            "sums": values, "invariants": invariants,
            "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                        "machine": platform.machine(), "node_identity_sha256": node,
                        "identity_scope": "observed OS identity; not hardware attestation"},
            "cost": {"wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
                     "packet_bytes": len(packet), "request_bytes": len(request_raw),
                     "scope": "byte admission, loading, projection and sums; excludes process/import/transport"},
            "final_data_loaded": False, "scientific_scope": "fixed-cache ray evaluation only"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("packet", "request", "request-sha256", "source-freeze-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    require(Path(args.out).is_absolute(), "absolute response output required")
    source = freeze(args.source_freeze_sha256)
    request = regular_bytes(args.request, 32768)
    require(digest(request) == args.request_sha256, "request bytes mismatch")
    packet = regular_bytes(args.packet, 16777216)
    sources = {name: source["files"][name] for name in ("wire.py", "owner_worker.py")}
    result = evaluate(packet, request, sources)
    result["launch_source_bytes"] = len(regular_bytes(Path(__file__).resolve(), 262144))
    write_new(args.out, canonical(result))
    print(json.dumps({"response_sha256": digest(canonical(result)), "owner": result["owner"],
                      "round": result["round"], "complete": True}, sort_keys=True))


if __name__ == "__main__":
    main()
