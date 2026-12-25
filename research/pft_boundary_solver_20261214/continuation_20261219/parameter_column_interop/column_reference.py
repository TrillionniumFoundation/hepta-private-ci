"""Small numerical reference only; no provider, files, model or historical oracle."""
import hashlib
import time

import numpy as np


def checked(value, shape, dtype, name):
    array = np.asarray(value)
    if array.shape != shape or array.dtype != np.dtype(dtype) or not np.isfinite(array).all():
        raise ValueError("Invalid " + name)
    if array.dtype.str.startswith(">"):
        raise ValueError("Little-endian input required")
    return np.ascontiguousarray(array)


def identity(array):
    return {"shape": list(array.shape), "dtype": array.dtype.str,
            "bytes": array.nbytes, "sha256": hashlib.sha256(array.tobytes(order="C")).hexdigest()}


def allowed_inputs(construction, installation):
    """Exactly four field reads. The integrator pins archives before this call."""
    h = checked(construction["H"], (2, 128), "<f8", "H")
    p = checked(construction["P"], (16, 128), "<f8", "P")
    c = checked(construction["C"], (2, 2), "<f8", "C")
    parent = checked(installation["parent_two_rows"], (2, 128), "<f4", "parent")
    return np.concatenate([h, p]), np.concatenate([c, np.zeros((16, 2), dtype="<f8")]), parent


def owner_gram(a_block):
    a = checked(a_block, (18, 64), "<f8", "A block")
    wall, cpu = time.perf_counter(), time.process_time()
    gram = checked(a @ a.T, (18, 18), "<f8", "owner Gram")
    return gram, {"input": identity(a), "output": identity(gram),
                  "wall_seconds": time.perf_counter() - wall,
                  "cpu_seconds": time.process_time() - cpu,
                  "scope": "This function only; imports and transport must be separately billed"}


def global_dual(gram_0, gram_1, b):
    left = checked(gram_0, (18, 18), "<f8", "owner 0 Gram")
    right = checked(gram_1, (18, 18), "<f8", "owner 1 Gram")
    b = checked(b, (18, 2), "<f8", "B")
    wall, cpu = time.perf_counter(), time.process_time()
    k = checked(left + right, (18, 18), "<f8", "fixed-order sum")
    eigenvalues = np.linalg.eigvalsh(k)
    record = {"accepted": False, "linear_solves_started": 0, "linear_solves_completed": 0,
              "skew_max_abs": float(np.max(np.abs(k - k.T))), "gram": identity(k),
              "gram_eigenvalues": eigenvalues.tolist(), "condition": None}
    dual = None
    if not np.isfinite(eigenvalues).all() or eigenvalues[0] <= 0:
        record["reason"] = "nonpositive_or_nonfinite_Gram"
    else:
        condition = float(eigenvalues[-1] / eigenvalues[0])
        record["condition"] = condition
        if not np.isfinite(condition) or condition > 1e8:
            record["reason"] = "registered_condition_gate"
        else:
            record["linear_solves_started"] = 1
            try:
                dual = checked(np.linalg.solve(k, b), (18, 2), "<f8", "new dual")
                record.update(accepted=True, reason="solved", linear_solves_completed=1,
                              dual=identity(dual), linear_residual=float(np.linalg.norm(k @ dual - b)))
            except (np.linalg.LinAlgError, ValueError) as error:
                record.update(reason="single_solve_failed", error=str(error))
    record.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu,
                  scope="Gram merge, diagnostics and at most one solve; no transport/import time")
    return dual, k, record


def owner_pullback(a_block, dual, parent_block):
    a = checked(a_block, (18, 64), "<f8", "A block")
    dual = checked(dual, (18, 2), "<f8", "new dual")
    parent = checked(parent_block, (2, 64), "<f4", "parent block")
    wall, cpu = time.perf_counter(), time.process_time()
    with np.errstate(over="raise", invalid="raise"):
        u = checked(a.T @ dual, (64, 2), "<f8", "new U block")
        installed = checked((parent.astype("<f8") + u.T).astype("<f4"), (2, 64), "<f4", "new installed block")
    return u, installed, {"A": identity(a), "parent": identity(parent), "dual": identity(dual),
        "U": identity(u), "installed": identity(installed), "wall_seconds": time.perf_counter() - wall,
        "cpu_seconds": time.process_time() - cpu, "arithmetic": "RN64 addition then RN32 storage"}


def assemble(a, b, parent, partials):
    a = checked(a, (18, 128), "<f8", "A")
    b = checked(b, (18, 2), "<f8", "B")
    parent = checked(parent, (2, 128), "<f4", "parent")
    if len(partials) != 2:
        raise ValueError("Exactly two ordered owner responses required")
    u = np.concatenate([checked(value[0], (64, 2), "<f8", "U block") for value in partials], axis=0)
    installed = np.concatenate([checked(value[1], (2, 64), "<f4", "installed block") for value in partials], axis=1)
    expected = (parent.astype("<f8") + u.T).astype("<f4")
    if not np.array_equal(installed.view("<u4"), expected.view("<u4")):
        raise ValueError("Owner words disagree with registered installation arithmetic")
    effective = (installed.astype("<f8") - parent.astype("<f8")).T
    proposal_residual, installed_residual = a @ u - b, a @ effective - b
    limit = 1e-8 * max(1.0, float(np.linalg.norm(b)))
    record = {"U": identity(u), "installed": identity(installed), "proposal_residual": identity(proposal_residual),
        "installed_residual": identity(installed_residual), "proposal_residual_norm": float(np.linalg.norm(proposal_residual)),
        "proposal_residual_limit": limit, "installed_residual_norm": float(np.linalg.norm(installed_residual)),
        "proposal_gate_passed": bool(np.isfinite(proposal_residual).all() and np.linalg.norm(proposal_residual) <= limit),
        "durable_seal_written_by_reference": False, "old_installed_reference_read": False}
    return {"U": u, "installed_rows": installed, "proposal_residual": proposal_residual,
            "installed_residual": installed_residual}, record


def compare_words_after_durable_seal(candidate, reference):
    """Caller must have persisted the complete new candidate before supplying reference."""
    candidate = checked(candidate, (2, 128), "<f4", "candidate words")
    reference = checked(reference, (2, 128), "<f4", "late reference words")
    mismatch = candidate.view("<u4") != reference.view("<u4")
    indices = np.argwhere(mismatch)
    return {"compared_words": 256, "unequal_words": int(mismatch.sum()), "word_identical": not bool(mismatch.any()),
            "mismatch_indices": indices.tolist(), "candidate": identity(candidate), "reference": identity(reference),
            "numerical_max_abs_difference": float(np.max(np.abs(candidate.astype("<f8") - reference.astype("<f8"))))}
