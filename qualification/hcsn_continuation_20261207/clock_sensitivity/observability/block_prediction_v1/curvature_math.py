"""Read-only exact-Schur curvature at a frozen, approximately eliminated point."""
import time

import numpy as np

EPS = np.finfo(np.float64).eps
N, MESH_N, RIDGE, MESH = 512, 256, 1e-4, 10.0


class Arithmetic:
    def __init__(self, arrays, cost):
        self.arrays, self.cost, self.operations, self.checks = arrays, cost, [], {}

    def keep(self, name, value):
        began = time.perf_counter()
        value = np.asarray(value).copy()
        self.arrays[name] = value
        self.cost["retained_array_bytes"] += value.nbytes
        self.cost["retained_array_seconds"] += time.perf_counter() - began
        return value

    def product(self, name, left, right, residual=False):
        count = left.shape[0] * left.shape[1] * (right.shape[1] if right.ndim == 2 else 1)
        began = time.perf_counter()
        value = left @ right
        self.operations.append({"name": name, "kind": "matmul", "left": list(left.shape),
            "right": list(right.shape), "scalar_multiplies": count, "saved_residual_operand": residual,
            "seconds": time.perf_counter() - began})
        self.cost["matrix_scalar_multiplies"] += count
        if residual:
            self.cost["residual_matrix_scalar_multiplies"] += count
        return value

    def contract(self, name, expression, operands, count, residual=False):
        began = time.perf_counter()
        value = np.einsum(expression, *operands)
        self.operations.append({"name": name, "kind": "einsum", "expression": expression,
            "operands": [list(x.shape) for x in operands], "scalar_multiplies": count,
            "saved_residual_operand": residual, "seconds": time.perf_counter() - began})
        self.cost["contraction_scalar_multiplies"] += count
        if residual:
            self.cost["residual_contraction_scalar_multiplies"] += count
        return value

    def norm(self, name, value):
        began = time.perf_counter()
        answer = float(np.linalg.norm(value))
        self.operations.append({"name": name, "kind": "euclidean_or_frobenius_norm",
            "scalar_positions": value.size, "seconds": time.perf_counter() - began})
        self.cost["norm_scalar_positions"] += value.size
        return answer

    def kron(self, name, left, right):
        began = time.perf_counter()
        value = np.kron(left, right)
        count = left.size * right.size
        self.operations.append({"name": name, "kind": "kronecker_product", "left": list(left.shape),
            "right": list(right.shape), "scalar_multiplies": count, "seconds": time.perf_counter() - began})
        self.cost["kronecker_scalar_multiplies"] += count
        return value

    def check(self, name, left, right, kind="relative", tolerance=None):
        error = float(np.max(np.abs(left - right)))
        if kind == "stored":
            observed, bound = error, 2e-10 * (1 + float(np.max(np.abs(right))))
        elif kind == "orthogonal":
            observed, bound = error, 4e-12
        else:
            observed = self.norm(name + "_difference", left - right) / max(
                1.0, self.norm(name + "_left", left), self.norm(name + "_right", right))
            bound = 2e-9 if tolerance is None else tolerance
        self.checks[name] = {"linf": error, "observed": observed, "bound": bound}
        if not np.isfinite(observed) or observed > bound:
            raise ArithmeticError(name)

    def factor(self, name, kind, function, value, **kwargs):
        self.cost["attempted_" + kind] += 1
        began = time.perf_counter()
        try:
            answer = function(value, **kwargs)
        finally:
            seconds = time.perf_counter() - began
            self.operations.append({"name": name, "kind": kind, "input_shape": list(value.shape), "seconds": seconds})
            self.cost[kind + "_seconds"] += seconds
        answers = answer if isinstance(answer, tuple) else (answer,)
        kept = tuple(self.keep(name + "_return_" + str(i), x) for i, x in enumerate(answers))
        return kept if isinstance(answer, tuple) else kept[0]


def geometry(native, original):
    channel = original["frozen_units__channel"]
    scale = original["frozen_units__full_scale"]
    fast = native[..., :224].reshape(2, 256, 8, 28) / channel
    slow = native[..., -2:].reshape(2, 256, 2)
    return fast.reshape(512, 8, 28), slow.reshape(512, 2), fast[0] - fast[1], slow[0] - slow[1], scale[:224].reshape(8, 28) / channel, scale[-2:]


def designs(op, z, slow, dz, ds, lf, ls, basis, heads):
    feature = op.contract("A_fast_design", "npd,dk->npk", (z, basis), 512 * 8 * 28 * 3)
    mesh = op.contract("A_mesh_design", "mpd,dk->mpk", (dz, basis), 256 * 8 * 28 * 3)
    penalty = np.zeros((226, 26))
    for p in range(8):
        penalty[28 * p:28 * (p + 1), 3 * p:3 * (p + 1)] = lf[p, :, None] * basis
    penalty[-2:, -2:] = np.diag(ls)
    a = np.vstack((np.column_stack((feature.reshape(512, 24), slow)) / np.sqrt(512),
        np.sqrt(MESH / 256) * np.column_stack((mesh.reshape(256, 24), ds)), np.sqrt(RIDGE) * penalty))
    def fast(name, values):
        result = op.contract(name, "npd,pko->ndko", (values, heads), values.shape[0] * 28 * 3 * 4 * 8)
        return result.transpose(0, 3, 1, 2).reshape(-1, 84)
    fp = op.contract("F_penalty_design", "pd,pko,de->pdoek", (lf, heads, np.eye(28)), 2 * 8 * 28 * 4 * 28 * 3)
    f = np.vstack((fast("F_data_design", z) / np.sqrt(512),
        np.sqrt(MESH / 256) * fast("F_mesh_design", dz),
        np.sqrt(RIDGE) * np.vstack((fp.reshape(896, 84), np.zeros((8, 84))))))
    op.keep("a", a)
    op.keep("F", f)
    return a, f


def mixed_term(op, z, dz, lf, coefficient, residual, mesh):
    terms = [op.contract("M_data", "npd,no->pdo", (z, residual), 512 * 8 * 28 * 4, True) / 512,
        MESH * op.contract("M_mesh", "mpd,mo->pdo", (dz, mesh), 256 * 8 * 28 * 4, True) / 256,
        RIDGE * lf[..., None] ** 2 * coefficient]
    matrices = []
    for label, value in zip(("data", "mesh", "ridge"), terms, strict=True):
        tensor = np.zeros((28, 3, 8, 3, 4))
        for j in range(3):
            tensor[:, j, :, j, :] = value.transpose(1, 0, 2)
        matrices.append(op.keep("M_" + label, np.column_stack((tensor.reshape(84, 96), np.zeros((84, 8))))))
    return op.keep("M", sum(matrices))


def sensitivity(op, z, dz, lf, g_spectrum, f, normal_cross, residual, normal_residual):
    # Exact-arithmetic inequalities, evaluated as estimates without interval certification.
    smax, smin = float(g_spectrum[0]), float(g_spectrum[-1])
    eps_u = op.norm("normal_residual", normal_residual) / smin ** 2
    l2 = 12 * (float(np.sum(z ** 2)) / 512 + MESH * float(np.sum(dz ** 2)) / 256 + RIDGE * float(np.sum(lf ** 2)))
    eps_f, eps_r = np.sqrt(l2) * eps_u, smax * eps_u
    eps_m = np.sqrt(l2) * eps_r
    eps_n = eps_f * smax + eps_m
    fnorm, nnorm, rnorm = op.norm("F_bound", f), op.norm("cross_bound", normal_cross), op.norm("r_bound", residual)
    eps_h = 2 * (2 * fnorm * eps_f + eps_f ** 2) + 2 * (2 * nnorm * eps_n + eps_n ** 2) / smin ** 2
    eps_gradient = 2 * (fnorm * eps_r + eps_f * rnorm + eps_f * eps_r)
    return {"eps_u": eps_u, "L_squared": l2, "eps_F": eps_f, "eps_r": eps_r, "eps_M": eps_m,
        "eps_cross": eps_n, "eps_H": eps_h, "eps_gradient": eps_gradient, "interval_certified": False}


def diagnose(native, original, endpoint, arrays, cost, partial):
    began = time.perf_counter()
    op = Arithmetic(arrays, cost)
    partial.update({"operations": op.operations, "checks": op.checks})
    z, slow, dz, ds, lf, ls = geometry(native, original)
    basis, heads = original["final__basis"], original["final__heads"]
    coefficient = op.contract("same_coefficients", "dk,pko->pdo", (basis, heads), 28 * 3 * 8 * 4)
    op.check("same_original_coefficients", coefficient, original["final__coefficients"], "stored")
    penalty = np.concatenate(((lf[..., None] * coefficient).ravel(), (ls[:, None] * original["final__slow"]).ravel()))
    op.check("same_original_penalty", penalty, original["final__penalty_parameters"], "stored")
    op.check("original_B_orthogonality", op.product("BtB", basis.T, basis), np.eye(3), "orthogonal")
    a, f = designs(op, z, slow, dz, ds, lf, ls, basis, heads)
    g = op.kron("G_from_a", a, np.eye(4))
    residual = op.keep("r", np.concatenate((original["final__data_residual_q"].ravel() / np.sqrt(512),
        np.sqrt(MESH / 256) * original["final__mesh_prediction_q"].ravel(), np.sqrt(RIDGE) * penalty)))
    gb = op.keep("GB", 2 * op.product("Ft_r", f.T, residual, True)).reshape(28, 3)
    gu = op.keep("Gu", 2 * op.product("Gt_r", g.T, residual, True))
    op.check("same_original_GB", gb, original["gradient__basis__total"], "stored")
    op.check("same_original_Gu", gu.reshape(26, 4), np.vstack((original["gradient__heads__total"].reshape(24, 4), original["gradient__slow__total"])), "stored")
    mixed = mixed_term(op, z, dz, lf, coefficient, original["final__data_residual_q"], original["final__mesh_prediction_q"])
    qa, ra = op.factor("a_QR", "thin_qr", np.linalg.qr, a, mode="reduced")
    op.check("QR_reconstruction", op.product("Qa_Ra", qa, ra), a, tolerance=2e-11)
    op.check("Qa_orthogonality", op.product("QaT_Qa", qa.T, qa), np.eye(26), "orthogonal")
    spectrum = op.factor("Ra_singular_values", "svd", np.linalg.svd, ra, compute_uv=False)
    cutoff = 994 * EPS * spectrum[0]
    partial["a_spectrum"] = {"values": spectrum.tolist(), "cutoff": float(cutoff), "rank": int(np.sum(spectrum > cutoff)), "condition": float(spectrum[0] / spectrum[-1])}
    if not np.isfinite(spectrum).all() or np.any(spectrum <= cutoff):
        raise ArithmeticError("unchanged_full_A_numeric_rank")
    op.check("original_A_spectrum", spectrum, np.asarray(endpoint["final_A_singular_values"]), "stored")
    qbig, rbig = op.kron("Qbig", qa, np.eye(4)), op.kron("Rbig", ra, np.eye(4))
    cf = op.keep("CF", op.product("QbigT_F", qbig.T, f))
    cost["attempted_diagnostic_solve"] += 1
    started = time.perf_counter()
    try:
        raw_dm = np.linalg.solve(rbig.T, mixed.T)
    finally:
        elapsed = time.perf_counter() - started
        cost["diagnostic_solve_seconds"] += elapsed
        op.operations.append({"name": "DM_system", "kind": "diagnostic_linear_system", "matrix_shape": [104, 104], "rhs_shape": [104, 84], "saved_residual_rhs": True, "seconds": elapsed})
    dm = op.keep("DM_raw_return", raw_dm.T)
    backward = op.product("DM_system_residual", rbig.T, dm.T, True) - mixed.T
    denominator = op.norm("Rbig", rbig) * op.norm("DM", dm) + op.norm("M", mixed)
    relative = op.norm("solve_backward", backward) / denominator if denominator else op.norm("solve_zero_backward", backward)
    op.checks["diagnostic_system_backward"] = {"observed": relative, "bound": 2e-12}
    if not np.isfinite(relative) or relative > 2e-12:
        raise ArithmeticError("diagnostic_system_backward")
    fp = f - op.product("Qbig_CF", qbig, cf)
    joint = op.keep("H_jointGN", 2 * op.product("FpT_Fp", fp.T, fp))
    ddt = op.product("DM_DMt", dm, dm.T, True)
    reduced = op.keep("H_reducedGN", joint + 2 * ddt)
    cross = op.product("DM_CF", dm, cf, True)
    true = op.keep("H_true", joint - 2 * (cross.T + cross + ddt))
    schur = op.keep("H_QR_Schur_crosscheck", 2 * op.product("Ft_F", f.T, f) - 2 * op.product("Schur_product", cf.T + dm, cf + dm.T, True))
    op.check("true_Schur_identity", true, schur)
    jr = fp - op.product("Qbig_DMt", qbig, dm.T, True)
    op.check("reduced_GN_identity", reduced, 2 * op.product("JrT_Jr", jr.T, jr, True))
    normal_cross = op.product("Ft_G_QR", cf.T, rbig) + mixed
    uncertainty = sensitivity(op, z, dz, lf, spectrum, f, normal_cross, residual, gu / 2)
    partial["linear_elimination_sensitivity"] = uncertainty
    if not all(np.isfinite(value) for value in uncertainty.values()):
        raise ArithmeticError("finite_elimination_sensitivity")
    qfull, _ = op.factor("B_complete_QR", "complete_qr", np.linalg.qr, basis, mode="complete")
    qperp = qfull[:, 3:].copy()
    signs = np.sign(qperp[np.argmax(np.abs(qperp), axis=0), np.arange(25)])
    qperp *= signs
    op.keep("Qperp", qperp)
    op.check("perpendicular", op.product("Bt_Qperp", basis.T, qperp), np.zeros((3, 25)), "orthogonal")
    op.check("perpendicular_orthogonality", op.product("QperpT_Qperp", qperp.T, qperp), np.eye(25), "orthogonal")
    tangent = op.kron("horizontal_T", qperp, np.eye(3))
    gh = op.keep("horizontal_gradient", op.product("Tt_gb", tangent.T, gb.ravel(), True))
    horizontal = {}
    for name, matrix in (("jointGN", joint), ("reducedGN", reduced), ("true", true)):
        value = op.keep("Hh_" + name + "_unsymmetrized", op.product(name + "_TtHT", tangent.T, op.product(name + "_HT", matrix, tangent, True), True))
        op.check(name + "_symmetry", value, value.T)
        horizontal[name] = (value + value.T) / 2
    tau_round = 1000 * EPS * 994 * max(1.0, *(op.norm("Hh_" + k, x) for k, x in horizontal.items()))
    spectra = {}
    for name, matrix in horizontal.items():
        eigen, vectors = op.factor(name + "_eigh", "eigh", np.linalg.eigh, matrix)
        op.check(name + "_eigen_reconstruction", op.product(name + "_Vdiag_Vt", vectors * eigen, vectors.T), matrix, tolerance=2e-11)
        op.check(name + "_eigenvectors", op.product(name + "_VtV", vectors.T, vectors), np.eye(75), "orthogonal")
        components = op.keep(name + "_gradient_components", op.product(name + "_Vtgh", vectors.T, gh, True))
        sensitive = tau_round + uncertainty["eps_H"] if name == "true" else tau_round
        def signs_at(tau):
            return {"negative": int(np.sum(eigen < -tau)), "unresolved": int(np.sum(np.abs(eigen) <= tau)), "positive": int(np.sum(eigen > tau))}
        spectra[name] = {"values": eigen.tolist(), "gradient_components": components.tolist(), "tau_round": tau_round,
            "raw_numerical_sign_counts": signs_at(tau_round), "sensitivity_scale": sensitive,
            "sensitivity_sign_counts": signs_at(sensitive), "positive_condition_at_raw_scale": float(eigen[-1] / eigen[0]) if eigen[0] > tau_round else None,
            "interval_certified": False}
    gauge = []
    for i in range(3):
        for j in range(3):
            k0 = np.zeros((3, 3)); k0[i, j] = 1
            direction = op.product("gauge_BK", basis, k0)
            expected = -op.product("gauge_GBKt", gb, k0.T, True)
            actual = op.product("gauge_HBK", true, direction.ravel(), True).reshape(28, 3)
            op.keep(f"gauge_{i}_{j}_residual", actual - expected)
            gauge.append({"i": i, "j": j, "residual_norm": op.norm("gauge_residual", actual - expected),
                "sensitivity_scale": uncertainty["eps_H"] * op.norm("gauge_direction", direction) + uncertainty["eps_gradient"] + tau_round})
            cost["gauge_checks"] += 1
    partial.update({"spectra": spectra, "gauge": gauge, "GB_vertical": op.product("Bt_GB", basis.T, gb, True).tolist(),
        "true_minus_jointGN_frobenius": op.norm("residual_correction", horizontal["true"] - horizontal["jointGN"]),
        "true_minus_reducedGN_frobenius": op.norm("non_GN_curvature", horizontal["true"] - horizontal["reducedGN"]),
        "seconds": time.perf_counter() - began})
    return partial
