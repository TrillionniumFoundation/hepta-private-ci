"""Saved QR residual propagation only: no decomposition, solve or new parameter."""
import math
import time

import numpy as np

PRODUCTS = (
    ("Qa_Ra", (994, 26), (26, 26)),
    ("QaT_Qa", (26, 994), (994, 26)),
    ("QperpT_Qperp", (25, 28), (28, 25)),
    ("QaT_r", (26, 994), (994, 4)),
    ("F_T", (3976, 84), (84, 75)),
    ("Tt_M", (75, 84), (84, 104)),
    ("Tt_D", (75, 84), (84, 104)),
    ("CF_T", (104, 84), (84, 75)),
    ("QaT_Fh_reshaped", (26, 994), (994, 300)),
    ("Dh_R", (75, 104), (104, 104)),
)
MULTIPLIES_PER_POINT = sum(left[0] * left[1] * right[1] for _, left, right in PRODUCTS)


class Arithmetic:
    def __init__(self, arrays, cost, partial):
        self.arrays, self.cost, self.operations = arrays, cost, []
        self.product_index = 0
        partial["operations"] = self.operations

    def keep(self, name, value):
        began = time.perf_counter()
        value = np.asarray(value).copy()
        self.arrays[name] = value
        self.cost["retained_array_bytes"] += value.nbytes
        self.cost["retained_array_seconds"] += time.perf_counter() - began
        return value

    def product(self, name, left, right, residual=False):
        if self.product_index >= len(PRODUCTS) or (name, left.shape, right.shape) != PRODUCTS[self.product_index]:
            raise ValueError("frozen_product_order_and_shapes")
        self.product_index += 1
        count = left.shape[0] * left.shape[1] * right.shape[1]
        began = time.perf_counter()
        value = left @ right
        self.cost["matrix_calls"] += 1
        self.cost["matrix_scalar_multiplies"] += count
        if residual:
            self.cost["residual_matrix_scalar_multiplies"] += count
        self.operations.append({"name": name, "kind": "matmul", "left": list(left.shape), "right": list(right.shape),
            "scalar_multiplies": count, "saved_residual_operand": residual, "seconds": time.perf_counter() - began})
        return self.keep(name, value)

    def kron(self, name, left, right):
        began = time.perf_counter()
        value = np.kron(left, right)
        count = left.size * right.size
        self.cost["kronecker_calls"] += 1
        self.cost["kronecker_scalar_multiplies"] += count
        self.operations.append({"name": name, "kind": "kron", "left": list(left.shape), "right": list(right.shape),
            "scalar_multiplies": count, "seconds": time.perf_counter() - began})
        return self.keep(name, value)

    def difference(self, name, left, right):
        began = time.perf_counter()
        value = left - right
        self.cost["elementwise_positions"] += value.size
        self.operations.append({"name": name, "kind": "subtract", "positions": value.size,
            "seconds": time.perf_counter() - began})
        return self.keep(name, value)

    def norm(self, name, value):
        began = time.perf_counter()
        result = float(np.linalg.norm(value))
        self.cost["norm_calls"] += 1
        self.cost["norm_scalar_positions"] += value.size
        self.operations.append({"name": name, "kind": "euclidean_or_frobenius_norm", "positions": value.size,
            "seconds": time.perf_counter() - began})
        return result

    def signs(self, name, values, threshold):
        began = time.perf_counter()
        result = {"negative": int(np.sum(values < -threshold)),
            "unresolved": int(np.sum(np.abs(values) <= threshold)), "positive": int(np.sum(values > threshold))}
        self.cost["elementwise_positions"] += 4 * values.size
        self.cost["reduction_positions"] += 3 * values.size
        self.operations.append({"name": name, "kind": "three_sign_masks", "values": values.size,
            "threshold": threshold, "seconds": time.perf_counter() - began})
        return result


def diagnose(saved, old, arrays, cost, partial):
    began = time.perf_counter()
    op = Arithmetic(arrays, cost, partial)
    a, qa, ra = saved["a"], saved["a_QR_return_0"], saved["a_QR_return_1"]
    qperp, residual = saved["Qperp"], saved["r"]
    spectrum = saved["Ra_singular_values_return_0"]
    ea = op.difference("QR_residual", a, op.product("Qa_Ra", qa, ra))
    qdefect = op.difference("Qa_gram_defect", op.product("QaT_Qa", qa.T, qa), np.eye(26))
    tdefect = op.difference("chart_gram_defect", op.product("QperpT_Qperp", qperp.T, qperp), np.eye(25))
    z = op.product("QaT_r", qa.T, residual.reshape(994, 4), True)
    tangent = op.kron("fixed_T", qperp, np.eye(3))
    rbig = op.kron("fixed_R", ra, np.eye(4))
    fh = op.product("F_T", saved["F"], tangent)
    mh = op.product("Tt_M", tangent.T, saved["M"], True)
    dh = op.product("Tt_D", tangent.T, saved["DM_raw_return"], True)
    ch = op.product("CF_T", saved["CF"], tangent)
    direct_ch = op.product("QaT_Fh_reshaped", qa.T, fh.reshape(994, 300)).reshape(104, 75)
    cf_defect = op.difference("CF_horizontal_association_defect", ch, direct_ch)
    sh = op.difference("triangular_residual", op.product("Dh_R", dh, rbig, True), mh)
    primitives = {
        "e_QR": op.norm("QR_residual", ea), "eta_Q": op.norm("Qa_gram_defect", qdefect),
        "eta_T": op.norm("chart_gram_defect", tdefect), "z_norm": op.norm("Qt_r", z),
        "r_norm": op.norm("saved_residual", residual), "Fh_norm": op.norm("Fh", fh),
        "Mh_norm": op.norm("Mh", mh), "Ch_norm": op.norm("Ch", ch), "Dh_norm": op.norm("Dh", dh),
        "triangular_residual_norm": op.norm("Sh", sh), "CF_association_defect_norm": op.norm("CF_defect", cf_defect),
        "old_Hh_norm": op.norm("old_Hh", saved["Hh_true_unsymmetrized"]),
        "old_horizontal_gradient_norm": op.norm("old_horizontal_gradient", saved["horizontal_gradient"]),
        "s_min_saved": float(spectrum[-1]), "s_max_saved": float(spectrum[0]),
        "L_squared_saved": old["linear_elimination_sensitivity"]["L_squared"],
    }
    partial["primitives"] = primitives
    scalar_started = time.perf_counter()
    cost["scalar_formula_blocks"] += 1
    try:
        e, eta, s = primitives["e_QR"], primitives["eta_Q"], primitives["s_min_saved"]
        if not all(math.isfinite(v) for v in primitives.values()) or eta >= 1 or s <= 0:
            raise ArithmeticError("finite_QR_bound_domain")
        qminus = math.sqrt(1 - eta)
        sb = qminus * s
        sg = sb - e
        if sg <= 0 or primitives["L_squared_saved"] < 0:
            raise ArithmeticError("positive_lower_singular_estimate")
        tnorm = math.sqrt(1 + primitives["eta_T"])
        lh = tnorm * math.sqrt(primitives["L_squared_saved"])
        zeta = primitives["z_norm"] / qminus
        rnorm = primitives["r_norm"]
        epsu = zeta / sg + e * rnorm / sg ** 2
        epsr = zeta + e * rnorm / sg
        epsf, epsm = lh * epsu, lh * epsr
        f0, m0 = primitives["Fh_norm"], primitives["Mh_norm"]
        elimination = (2 * (2 * f0 * epsf + epsf ** 2)
            + 4 / sg * (m0 * epsf + f0 * epsm + epsf * epsm)
            + 2 / sg ** 2 * (2 * m0 * epsm + epsm ** 2))
        beta = e / (sg * sb) + e / sg ** 2
        delta_plus = beta + eta * math.sqrt(1 + eta) / (s * (1 - eta))
        delta_k = beta * (1 / sg + 1 / sb) + eta / (s ** 2 * (1 - eta))
        delta_gram = min(1.0, e / sg) + eta ** 2
        qr = 2 * f0 ** 2 * delta_gram + 4 * m0 * f0 * delta_plus + 2 * m0 ** 2 * delta_k
        d_d = primitives["triangular_residual_norm"] / s
        solve = 4 * (primitives["Ch_norm"] + primitives["Dh_norm"]) * d_d + 2 * d_d ** 2
        total = elimination + qr + solve
        estimates = {"rho_assumed_for_component_only": 0.0, "q_minus": qminus, "s_b_lower_estimate": sb,
            "s_g_lower_estimate": sg, "T_norm_upper_estimate": tnorm, "L_h_upper_estimate": lh,
            "zeta": zeta, "eps_u": epsu, "eps_r": epsr, "eps_Fh": epsf, "eps_Mh": epsm,
            "beta": beta, "delta_plus": delta_plus, "delta_K": delta_k, "delta_Gram": delta_gram,
            "D_solve_error_estimate": d_d, "eps_H_elimination": elimination, "eps_H_QR": qr,
            "eps_H_solve": solve, "three_component_sum": total,
            "old_eps_H": old["linear_elimination_sensitivity"]["eps_H"],
            "new_sum_over_old_eps_H": total / old["linear_elimination_sensitivity"]["eps_H"]}
    finally:
        cost["scalar_formula_seconds"] += time.perf_counter() - scalar_started
    partial["conditional_rho0_estimates"] = estimates
    if not all(math.isfinite(v) and v >= 0 for v in estimates.values()):
        raise ArithmeticError("finite_nonnegative_propagation_estimates")
    eigen = saved["true_eigh_return_0"]
    old_spectra = old["spectra"]["true"]
    tau = old_spectra["tau_round"]
    partial.update({"raw_true_min": float(eigen[0]), "raw_true_max": float(eigen[-1]),
        "original_tau_round": tau, "original_sensitivity_scale": old_spectra["sensitivity_scale"],
        "original_raw_sign_counts": old_spectra["raw_numerical_sign_counts"],
        "original_sensitivity_sign_counts_UNCHANGED": old_spectra["sensitivity_sign_counts"],
        "conditional_component_plus_old_round_scale": total + tau,
        "conditional_component_sign_counts_NOT_CERTIFIED": op.signs("conditional_only", eigen, total + tau),
        "original_checks_UNCHANGED": old["checks"],
        "uncertified_components": ["residual_assembly_rho", "FP64_bound_and_spectrum_evaluation",
            "matrix_and_eigen_assembly", "CF_and_chart_association_rounding"],
        "interval_certified": False, "new_fits": 0, "corrected_u_formed": False,
        "old_UNRESOLVED_rewritten": False, "seconds": time.perf_counter() - began})
    if op.product_index != len(PRODUCTS):
        raise RuntimeError("complete_prescribed_products")
    return partial
