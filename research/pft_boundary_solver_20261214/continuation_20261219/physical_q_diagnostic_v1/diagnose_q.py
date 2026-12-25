"""Fixed TRAIN-only Q-solve diagnostic; no model or owner execution."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import types

SOURCE_FILES = ("diagnose_q.py", "PROTOCOL.json")
SCIENCE_SHA = "2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4"
TRAIN_SHA = "ce7a47f71ab6ff97e147ae10d0ed4d7c53205776b85554256b7eb366b6f37fa4"
TRAIN_BYTES = 9389444
THREAD_NAMES = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")


def require(value, reason):
    if not value:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def regular_bytes(path, limit):
    path = Path(path)
    require(path.is_absolute() and path.is_file() and
            not any(p.is_symlink() for p in (path, *path.parents)),
            "absolute regular non-symlink input required")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, "input exceeds size bound")
    return raw


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def verify_own_source(expected):
    root = Path(__file__).resolve().parent
    raw = regular_bytes(root / "SOURCE_FREEZE.json", 16384)
    require(digest(raw) == expected, "diagnostic manifest SHA mismatch")
    manifest = json.loads(raw)
    require(manifest["schema"] == "pft.physical-q-diagnostic.source-freeze.v1" and
            set(manifest["files"]) == set(SOURCE_FILES), "diagnostic source set mismatch")
    for name, pin in manifest["files"].items():
        require(digest(regular_bytes(root / name, 262144)) == pin,
                "diagnostic source changed: " + name)
    return json.loads(regular_bytes(root / "PROTOCOL.json", 32768)), manifest


def verified_science(root):
    root = Path(root)
    raw = regular_bytes(root / "SOURCE_FREEZE.json", 16384)
    require(digest(raw) == SCIENCE_SHA, "original scientific freeze mismatch")
    manifest = json.loads(raw)
    names = {"wire.py", "prepare_problem.py", "owner_worker.py", "build_colab_task.py",
             "coordinator.py", "PROTOCOL.json"}
    require(manifest["schema"] == "pft.physical-ce.source-freeze.v1" and
            set(manifest["files"]) == names, "original source set mismatch")
    bodies = {}
    for name, pin in manifest["files"].items():
        bodies[name] = regular_bytes(root / name, 262144)
        require(digest(bodies[name]) == pin, "original source changed: " + name)
    return manifest, bodies


def load_checked(name, path, raw):
    require(name not in sys.modules, "module already imported")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def numeric_study(h, p, gradient, beta, rho, refinement_steps=5):
    """All variants are predeclared; none changes the original residual gate."""
    import numpy as np
    import scipy
    import scipy.linalg as la

    start, cpu = time.perf_counter(), time.process_time()
    n, d = h.shape
    m, c = p.shape[0], gradient.shape[1]
    scale = float(np.trace(h.T @ h / n) / d)
    ridge = float(rho * scale)
    require(ridge > 0 and np.isfinite(ridge), "positive finite ridge required")
    q = beta * (p.T @ p) / m + ridge * np.eye(d)
    require(np.array_equal(q, q.T), "original Q not exactly symmetric")
    norm_g = float(np.linalg.norm(gradient))
    threshold = 1e-8 * max(1.0, norm_g)
    values, vectors = np.linalg.eigh(q)
    lu = la.lu_factor(q, check_finite=True)
    _u, singular, vt = np.linalg.svd(p, full_matrices=True)
    structured_eigenvalues = np.full(d, ridge)
    structured_eigenvalues[:len(singular)] += (beta / m) * singular**2
    ld = np.longdouble
    qld, pld, gld = q.astype(ld), p.astype(ld), gradient.astype(ld)
    ridgeld, betald, mld = ld(ridge), ld(beta), ld(m)
    qfact_ld = ridgeld * np.eye(d, dtype=ld) + betald * (pld.T @ pld) / mld
    ld_extended = bool(np.finfo(ld).eps < np.finfo(np.float64).eps)
    shared_wall, shared_cpu = time.perf_counter() - start, time.process_time() - cpu

    def norm(a):
        value = np.asarray(a, dtype=ld)
        return float(np.sqrt(np.sum(value * value, dtype=ld)))

    def residuals(direction):
        xld = direction.astype(ld)
        dense64 = q @ direction + gradient
        structured64 = ridge * direction + beta * (p.T @ (p @ direction)) / m + gradient
        dense_ld = qld @ xld + gld
        structured_ld = ridgeld * xld + betald * (pld.T @ (pld @ xld)) / mld + gld
        return dense64, structured64, dense_ld, structured_ld

    def dual_norm(residual, eig, basis_rows):
        if np.any(eig <= 0) or not np.isfinite(eig).all():
            return None
        coefficients = basis_rows @ np.asarray(residual, dtype=np.float64)
        return float(np.linalg.norm(coefficients / np.sqrt(eig)[:, None]))

    rhs_dense_dual = dual_norm(gradient, values, vectors.T)
    rhs_structured_dual = dual_norm(gradient, structured_eigenvalues, vt)

    def evaluate(direction):
        require(direction.dtype == np.dtype("float64") and direction.shape == (d, c)
                and np.all(np.isfinite(direction)), "invalid/nonfinite F64 direction")
        rd, rs, rdl, rsl = residuals(direction)
        original_residual = float(np.linalg.norm(rd))
        direction_norm = float(np.linalg.norm(direction))
        dense_dual = dual_norm(rdl, values, vectors.T)
        structured_dual = dual_norm(rsl, structured_eigenvalues, vt)
        denominator = float(np.max(np.abs(values))) * direction_norm + norm_g
        return {
            "direction_sha256": digest(direction.tobytes()),
            "direction_frobenius": direction_norm,
            "original_dense_F64_residual_frobenius": original_residual,
            "original_absolute_threshold": threshold,
            "passes_original_dense_F64_absolute_gate": original_residual <= threshold,
            "structured_F64_residual_frobenius": float(np.linalg.norm(rs)),
            "materialized_Q_longdouble_residual_frobenius": norm(rdl),
            "structured_longdouble_residual_frobenius": norm(rsl),
            "dense_vs_structured_longdouble_residual_difference": norm(rdl - rsl),
            "dense_normwise_backward_error": original_residual / denominator if denominator else None,
            "dense_Q_inverse_residual_norm_using_F64_eigenbasis": dense_dual,
            "structured_Q_inverse_residual_norm_using_F64_SVD": structured_dual,
            "dense_relative_Q_inverse_residual_norm": dense_dual / rhs_dense_dual if rhs_dense_dual else None,
            "structured_relative_Q_inverse_residual_norm": structured_dual / rhs_structured_dual if rhs_structured_dual else None,
            "Q_metric_is_numerical_diagnostic_not_rigorous_bound": True,
        }

    records, directions, failures = {}, {}, []

    def candidate(name, function):
        wall0, cpu0 = time.perf_counter(), time.process_time()
        try:
            direction = np.asarray(function(), dtype=np.float64)
            observed = evaluate(direction)
            records[name] = {"status": "evaluated", **observed}
            directions[name] = direction
        except Exception as error:
            records[name] = {"status": "failed", "error_type": type(error).__name__, "error": str(error)}
            failures.append({"method": name, **records[name]})
        records[name]["wall_seconds"] = time.perf_counter() - wall0
        records[name]["cpu_seconds"] = time.process_time() - cpu0

    candidate("original_direct_numpy_solve", lambda: -np.linalg.solve(q, gradient))
    candidate("dense_cholesky", lambda: -la.cho_solve(
        la.cho_factor(q, lower=True, check_finite=True), gradient, check_finite=True))

    def equilibrated():
        scaling = 1.0 / np.sqrt(np.diag(q))
        balanced = scaling[:, None] * q * scaling[None, :]
        factor = la.cho_factor(balanced, lower=True, check_finite=True)
        return -scaling[:, None] * la.cho_solve(factor, scaling[:, None] * gradient)

    candidate("dense_diagonal_equilibrated_cholesky", equilibrated)

    def eig_solve():
        require(np.all(values > 0), "materialized eig is not positive")
        return -vectors @ ((vectors.T @ gradient) / values[:, None])

    candidate("dense_eigh", eig_solve)
    candidate("structured_full_SVD_basis",
              lambda: -vt.T @ ((vt @ gradient) / structured_eigenvalues[:, None]))

    def augmented_qr():
        a = np.vstack((np.sqrt(beta / m) * p, np.sqrt(ridge) * np.eye(d)))
        _qa, triangular = np.linalg.qr(a, mode="reduced")
        first = la.solve_triangular(triangular.T, -gradient, lower=True, check_finite=True)
        return la.solve_triangular(triangular, first, lower=False, check_finite=True)

    candidate("structured_augmented_QR", augmented_qr)

    def woodbury():
        small = ridge * np.eye(m) + beta * (p @ p.T) / m
        return -gradient / ridge + (beta / (m * ridge)) * (
            p.T @ np.linalg.solve(small, p @ gradient))

    candidate("structured_Woodbury_comparison", woodbury)
    refinements = {}
    for name, initial, form in (
        ("dense_longdouble_refinement_from_direct", "original_direct_numpy_solve", "dense"),
        ("structured_longdouble_refinement_from_direct", "original_direct_numpy_solve", "structured"),
        ("structured_longdouble_refinement_from_SVD", "structured_full_SVD_basis", "structured"),
    ):
        if not ld_extended or initial not in directions:
            refinements[name] = {"status": "unavailable", "reason": "extended longdouble or initial direction unavailable"}
            continue
        wall0, cpu0 = time.perf_counter(), time.process_time()
        x = directions[initial].copy()
        trace = [{"iteration": 0, **evaluate(x)}]
        status = "evaluated"
        try:
            for step in range(1, refinement_steps + 1):
                residual = residuals(x)[2 if form == "dense" else 3]
                correction = la.lu_solve(lu, -np.asarray(residual, dtype=np.float64), check_finite=True)
                x = np.asarray(x + correction, dtype=np.float64)
                trace.append({"iteration": step, "correction_frobenius": float(np.linalg.norm(correction)), **evaluate(x)})
        except Exception as error:
            status = "failed"
            failures.append({"method": name, "error_type": type(error).__name__, "error": str(error)})
        refinements[name] = {"status": status, "initial_method": initial,
            "refinement_residual_operator": form, "preconditioner": "same materialized Q LU",
            "fixed_steps": refinement_steps, "trace": trace,
            "wall_seconds": time.perf_counter() - wall0, "cpu_seconds": time.process_time() - cpu0}

    rank_tolerance = float(max(p.shape) * np.finfo(np.float64).eps * singular[0])
    spectrum = {
        "registered_rho": rho, "registered_beta": beta, "variance_scale": scale, "ridge": ridge,
        "materialized_Q_eigenvalues": values.tolist(),
        "materialized_Q_minimum_eigenvalue": float(values[0]),
        "materialized_Q_condition_2_from_eigh": float(values[-1] / values[0]) if values[0] > 0 else None,
        "P_singular_values": singular.tolist(),
        "P_numerical_rank_tolerance": rank_tolerance,
        "P_numerical_rank": int(np.count_nonzero(singular > rank_tolerance)),
        "mathematical_nullspace_dimension_at_least": max(0, d - m),
        "structured_condition_2_from_SVD": float(structured_eigenvalues.max() / ridge),
        "materialized_Q_minus_factored_Q_longdouble_frobenius": norm(qld - qfact_ld),
        "Q_formation_frobenius_difference_over_ridge": norm(qld - qfact_ld) / ridge,
        "Q_sha256": digest(q.tobytes()), "gradient_sha256": digest(gradient.tobytes()),
        "gradient_frobenius": norm_g, "original_threshold": threshold,
    }
    return {"dimensions": {"training_rows": n, "protection_rows": m, "features": d, "classes": c},
        "spectrum": spectrum, "methods": records, "refinement_traces": refinements, "all_method_failures": failures,
        "shared_factorization_cost": {"wall_seconds": shared_wall, "cpu_seconds": shared_cpu,
            "scope": "Q construction, eig, LU, full P SVD, longdouble matrices; excluded from individual method timers"},
        "numeric_study_wall_seconds": time.perf_counter() - start,
        "numeric_study_cpu_seconds": time.process_time() - cpu,
        "longdouble": {"dtype": str(np.dtype(ld)), "bits": np.finfo(ld).bits,
            "epsilon": float(np.finfo(ld).eps), "extended_beyond_F64": ld_extended},
        "numpy": np.__version__, "scipy": scipy.__version__,
        "winner_selected": False, "absolute_gate_changed": False,
        "alpha_solution_computed": False, "direction_artifact_written": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("training", "science-root", "source-freeze-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    os.umask(0o077)
    require(all(os.environ.get(name) == "1" for name in THREAD_NAMES), "set all BLAS thread variables to 1")
    registered, own_manifest = verify_own_source(args.source_freeze_sha256)
    science, bodies = verified_science(args.science_root)
    require(args.training == registered["training_path"], "only fixed TRAIN cache allowed")
    raw = regular_bytes(args.training, TRAIN_BYTES)
    require(len(raw) == TRAIN_BYTES and digest(raw) == TRAIN_SHA, "TRAIN bytes/SHA mismatch")
    output = Path(args.out)
    require(output.is_absolute() and not any(p.is_symlink() for p in (output, *output.parents)), "unsafe output")
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    report = {"schema": "pft.physical-q-diagnostic-result.v1", "complete": False,
              "science_freeze_sha256": SCIENCE_SHA, "diagnostic_freeze_sha256": args.source_freeze_sha256,
              "training_sha256": TRAIN_SHA, "training_file_bytes": len(raw),
              "calibration_loaded": False, "final_data_loaded": False, "model_loaded": False,
              "cloud_or_owner_execution_performed": False, "production_files_modified": False}
    write_new(output / "STARTED.json", report)
    try:
        import numpy as np
        load_checked("wire", Path(args.science_root) / "wire.py", bodies["wire.py"])
        prepare = load_checked("_pft_original_prepare_q_diagnostic",
            Path(args.science_root) / "prepare_problem.py", bodies["prepare_problem.py"])
        protocol = json.loads(bodies["PROTOCOL.json"])
        profile = protocol["problems"]["colab_bounded"]
        require([profile[k] for k in ("training_rows", "protection_rows", "classes")] == [64, 32, 16]
                and protocol["rho"] == 1e-6 and protocol["beta"] == 16, "original problem changed")
        with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
            training = prepare.validate_training({key: archive[key].copy() for key in archive.files},
                                                  protocol["training"]["dimensions"])
        n, m, c = 64, 32, 16
        h, p = training["hidden"][:n], training["protected_hidden"][:m]
        selected = training["class_logits"][:n, :c].copy()
        tail = np.logaddexp(training["rest_logsumexp"][:n].copy(),
                            prepare.lse(training["class_logits"][:n, c:]))
        classes, labels = training["classes"][:c], training["labels"][:n]
        normalizer = np.logaddexp(prepare.lse(selected), tail)
        gradient = h.T @ (np.exp(selected - normalizer[:, None]) -
                          (labels[:, None] == classes)) / n
        report["class_ids"] = classes.tolist()
        report["full_vocabulary"] = protocol["training"]["dimensions"]["vocabulary"]
        report["reduced_per_example_NLL_max_error"] = float(np.max(np.abs(
            normalizer - training["own_logits"][:n] - training["parent_nll"][:n])))
        require(report["reduced_per_example_NLL_max_error"] <= 1e-10, "reduced NLL oracle mismatch")
        report["study"] = numeric_study(h, p, gradient, protocol["beta"], protocol["rho"], 5)
        require(digest(regular_bytes(args.training, TRAIN_BYTES)) == TRAIN_SHA, "TRAIN changed during diagnostic")
        verified_science(args.science_root)
        verify_own_source(args.source_freeze_sha256)
        report["complete"] = True
        report["status"] = "fixed_diagnostic_finished_no_candidate_selected"
    except Exception as error:
        report.update(status="failed", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        report["wall_seconds"] = time.perf_counter() - wall
        report["cpu_seconds"] = time.process_time() - cpu
        report["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        report["cost_scope"] = "source/input hashing, full cache schema/NLL admission, same prefix gradient, all factorizations/methods/refinements; outer startup separately"
        report["python"] = sys.version
        write_new(output / "RESULT.json", report)
    print(json.dumps({"complete": report["complete"], "out": str(output),
                      "result_sha256": digest((output / "RESULT.json").read_bytes())}, sort_keys=True))


if __name__ == "__main__":
    main()

