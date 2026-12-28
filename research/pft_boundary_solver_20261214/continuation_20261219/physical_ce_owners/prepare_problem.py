"""Prepare declared disjoint packets from the pinned TRAIN cache; never solve alpha."""

import argparse
import io
import json
from pathlib import Path
import time
import warnings

import numpy as np

from wire import HERE, canonical, digest, freeze, regular_bytes, require, write_new


class QProposalError(ValueError):
    """Retain every attempted iterate when the unchanged proposal gate fails."""

    def __init__(self, message, record, arrays):
        super().__init__(message)
        self.record, self.arrays = record, arrays


def array_record(array):
    return {"sha256": digest(np.ascontiguousarray(array).tobytes()),
            "dtype": str(array.dtype), "shape": list(array.shape), "bytes": array.nbytes}


def finite_float(value):
    value = float(value)
    return value if np.isfinite(value) else None


def solve_q_proposal(q, gradient):
    """Original solve, then at most five fixed same-Q mixed-precision corrections."""
    started, cpu = time.perf_counter(), time.process_time()
    arrays = {"Q": q.copy(), "gradient": gradient.copy()}
    norm_g = float(np.linalg.norm(gradient))
    threshold = 1e-8 * max(1.0, norm_g)
    extended = np.finfo(np.longdouble).eps < np.finfo(np.float64).eps
    record = {"schema": "pft.physical-ce.q-proposal.v2", "status": "started",
        "inputs": {name: array_record(value) for name, value in arrays.items()},
        "gradient_frobenius": finite_float(norm_g), "original_absolute_threshold": finite_float(threshold),
        "original_gate": "norm(Q @ direction + gradient) <= 1e-8 * max(1, norm(gradient)) in F64",
        "gate_matrix": "the original materialized F64 Q, unchanged",
        "maximum_refinement_steps": 5, "selection": "first iterate passing original gate",
        "longdouble_has_extra_precision": bool(extended),
        "longdouble_epsilon": float(np.finfo(np.longdouble).eps),
        "numpy": np.__version__, "scipy": None, "trace": [],
        "factorization": None, "accepted_iteration": None, "refinement_steps_started": 0,
        "refinement_steps_completed": 0, "alpha_solution_computed": False,
        "quality_based_selection": False, "rigorous_error_bound": False}

    def retain(direction, iteration, step_started, step_cpu, correction=None, residual_ld=None):
        # This is deliberately the exact old F64 acceptance expression.
        residual = float(np.linalg.norm(q @ direction + gradient))
        finite = bool(np.isfinite(direction).all() and np.isfinite(residual))
        key = "direction_%03d" % iteration
        arrays[key] = direction.copy()
        item = {"iteration": iteration, "direction_array": key,
            "direction": array_record(arrays[key]), "finite": finite,
            "original_dense_F64_residual_frobenius": residual if np.isfinite(residual) else None,
            "passes_original_dense_F64_absolute_gate": finite and residual <= threshold}
        if correction is not None:
            key = "correction_%03d" % iteration
            arrays[key] = correction.copy()
            item.update(correction_array=key, correction=array_record(arrays[key]),
                        correction_frobenius=finite_float(np.linalg.norm(correction)))
        if residual_ld is not None:
            item["previous_materialized_Q_longdouble_residual_frobenius"] = finite_float(
                np.sqrt(np.sum(residual_ld * residual_ld, dtype=np.longdouble)))
        item["wall_seconds"] = time.perf_counter() - step_started
        item["cpu_seconds"] = time.process_time() - step_cpu
        record["trace"].append(item)
        return item["passes_original_dense_F64_absolute_gate"]

    active_stage, active_started, active_cpu = "validation", started, cpu
    try:
        require(q.dtype == gradient.dtype == np.float64 and q.ndim == gradient.ndim == 2
                and q.shape[0] == q.shape[1] == gradient.shape[0]
                and np.isfinite(q).all() and np.isfinite(gradient).all()
                and np.isfinite(norm_g) and np.isfinite(threshold), "invalid Q proposal arrays")
        step_started, step_cpu = time.perf_counter(), time.process_time()
        active_stage, active_started, active_cpu = "original_direct_solve", step_started, step_cpu
        direction = -np.linalg.solve(q, gradient)
        if retain(direction, 0, step_started, step_cpu):
            record.update(status="accepted_direct", accepted_iteration=0)
            return direction, record, arrays
        require(record["trace"][0]["finite"], "nonfinite original Q proposal")
        require(extended, "Q refinement requires longdouble precision beyond F64")

        factor_started, factor_cpu = time.perf_counter(), time.process_time()
        active_stage, active_started, active_cpu = "scipy_import_and_same_Q_LU", factor_started, factor_cpu
        import scipy
        from scipy import linalg

        record["scipy"] = scipy.__version__
        # The same materialized matrix is factored once; no changed ridge, basis,
        # subset, preconditioned objective, tolerance or method search is allowed.
        with warnings.catch_warnings():
            warnings.simplefilter("error", linalg.LinAlgWarning)
            lu = linalg.lu_factor(q, check_finite=True)
        record["factorization"] = {"method": "scipy.linalg.lu_factor on original materialized Q",
            "includes_scipy_import": True, "wall_seconds": time.perf_counter() - factor_started,
            "cpu_seconds": time.process_time() - factor_cpu}
        q_ld, g_ld = q.astype(np.longdouble), gradient.astype(np.longdouble)
        for iteration in range(1, 6):
            step_started, step_cpu = time.perf_counter(), time.process_time()
            active_stage, active_started, active_cpu = "refinement_%d" % iteration, step_started, step_cpu
            record["refinement_steps_started"] = iteration
            residual_ld = q_ld @ direction.astype(np.longdouble) + g_ld
            require(np.isfinite(residual_ld).all(), "nonfinite longdouble Q residual")
            correction = linalg.lu_solve(lu, -np.asarray(residual_ld, dtype=np.float64), check_finite=True)
            require(np.isfinite(correction).all(), "nonfinite Q correction")
            direction = np.asarray(direction + correction, dtype=np.float64)
            accepted = retain(direction, iteration, step_started, step_cpu, correction, residual_ld)
            record["refinement_steps_completed"] = iteration
            if accepted:
                record.update(status="accepted_refinement", accepted_iteration=iteration)
                return direction, record, arrays
            require(record["trace"][-1]["finite"], "nonfinite refined Q proposal")
        raise ValueError("Q proposal residual: original gate failed after five refinements")
    except Exception as exc:
        record.update(status="rejected", error_type=type(exc).__name__, reason=str(exc),
                      failed_stage=active_stage, failed_stage_wall_seconds=time.perf_counter() - active_started,
                      failed_stage_cpu_seconds=time.process_time() - active_cpu)
        raise QProposalError(str(exc), record, arrays) from exc
    finally:
        record["wall_seconds"] = time.perf_counter() - started
        record["cpu_seconds"] = time.process_time() - cpu
        record["cost_scope"] = "original solve, gate evaluations, conditional SciPy import/LU, all attempted corrections and trace copying; input formation and artifact serialization counted in preparation"


def save_proposal(output, record, arrays, source_sha, training_sha):
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    raw = buffer.getvalue()
    name = "Q_PROPOSAL_INPUTS_AND_ITERATES.npz"
    write_new(output / name, raw)
    receipt = {**record, "source_freeze_sha256": source_sha, "source_training_sha256": training_sha,
               "arrays_artifact": {"filename": name, "sha256": digest(raw), "bytes": len(raw)},
               "retained_arrays": {name: array_record(value) for name, value in arrays.items()}}
    body = canonical(receipt)
    write_new(output / "Q_PROPOSAL.json", body)
    return {"filename": "Q_PROPOSAL.json", "sha256": digest(body), "bytes": len(body)}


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


def make_problem(training, profile, protocol, freeze_sha, sources, proposal_out=None):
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
    direction, proposal, proposal_arrays = solve_q_proposal(q, gradient)
    residual = proposal["trace"][-1]["original_dense_F64_residual_frobenius"]
    if proposal_out is not None:
        proposal_out.update(record=proposal, arrays=proposal_arrays)
    core = {"protocol_id": protocol["id"], "profile": profile["id"],
            "source_training_sha256": protocol["training"]["sha256"], "source_freeze_sha256": freeze_sha,
            "executed_source_sha256": {name: sources[name] for name in ("wire.py", "owner_worker.py")},
            "training_rows": n, "protection_rows": m, "features": h.shape[1], "classes": c,
            "vocabulary": protocol["training"]["dimensions"]["vocabulary"], "class_ids": classes.tolist(),
            "beta": protocol["beta"], "rho": protocol["rho"], "ridge": ridge,
            "direction_sha256": digest(direction.tobytes()), "direction_squared": float(np.sum(direction * direction)),
            "proposal": "fresh D=-solve(Q,g0); conditional same-Q LU/longdouble refinement, first original F64 gate pass, at most five steps",
            "proposal_residual_norm": residual, "original_full_parent_gradient_error": gradient_error,
            "proposal_original_residual_norm": proposal["trace"][0]["original_dense_F64_residual_frobenius"],
            "proposal_refinement_steps": proposal["accepted_iteration"],
            "proposal_original_absolute_threshold": proposal["original_absolute_threshold"],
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
    output = Path(args.out)
    require(output.is_absolute(), "absolute output path required")
    output.mkdir(parents=True, exist_ok=False)
    proposal_out = {}
    try:
        manifest, packets = make_problem(training, protocol["problems"][args.problem], protocol,
                                         args.source_freeze_sha256, source["files"], proposal_out)
    except QProposalError as exc:
        record = save_proposal(output, exc.record, exc.arrays, args.source_freeze_sha256, digest(raw))
        write_new(output / "PREPARATION_FAILED.json", canonical({"status": "failed_Q_proposal",
            "training_sha256": digest(raw), "Q_proposal_artifact": record,
            "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu,
            "alpha_solution_computed": False, "owner_packets_written": False,
            "automatic_retry": False, "reason": str(exc)}))
        raise
    proposal_receipt = save_proposal(output, proposal_out["record"], proposal_out["arrays"],
                                     args.source_freeze_sha256, digest(raw))
    for owner, packet in enumerate(packets):
        require(len(packet) <= 16777216, "packet size limit")
        write_new(output / ("owner_" + str(owner) + ".npz"), packet)
    write_new(output / "PROBLEM.json", canonical(manifest))
    write_new(output / "PREPARATION.json", canonical({"problem_sha256": digest(canonical(manifest)),
        "training_sha256": digest(raw), "packet_bytes": sum(map(len, packets)),
        "Q_proposal_artifact": proposal_receipt,
        "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu,
        "scope": "central hashing, deterministic subset/recompression and Q direction; no scalar solve",
        "alpha_solution_computed": False, "central_preparation_cost_must_be_included": True}))
    require(digest(regular_bytes(args.training, len(raw))) == digest(raw), "TRAIN input changed")
    freeze(args.source_freeze_sha256)
    print(json.dumps({"problem_sha256": digest(canonical(manifest)), "out": str(output),
                      "alpha_solution_computed": False}, sort_keys=True))


if __name__ == "__main__":
    main()
