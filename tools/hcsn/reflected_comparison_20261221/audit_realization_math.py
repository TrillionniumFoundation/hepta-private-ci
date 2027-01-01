"""Fixed-head realization bounds on saved feature arrays; no body or solve."""
import numpy as np


def ratio(numerator, denominator):
    if denominator <= 0:
        return None
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        value = float(numerator/denominator)
    return value if np.isfinite(value) else None


def radius(budget, gradient_norm, diameter, label_diameter):
    if budget <= 0:
        return None, "no_positive_target_budget"
    if diameter <= 0 or label_diameter <= 0:
        return None, "feature_invariant_head"
    denominator = gradient_norm+np.sqrt(gradient_norm**2+diameter**2*budget/2)
    value = max(2*budget/denominator, budget/label_diameter)
    if not np.isfinite(value) or value <= 0:
        return None, "numerical_radius_nonfinite_or_underflow"
    return value, None


class FixedHead:
    def __init__(self, audit, parameters):
        self.audit = audit
        self.weights = parameters[76:156].reshape(8, 10)
        self.bias = parameters[156:166]
        self.system = self.weights @ self.weights.T+np.eye(8)
        pairs = self.weights.T[:, None, :]-self.weights.T[None, :, :]
        self.pair_l2 = np.sqrt(np.sum(pairs*pairs, axis=2))
        self.pair_l1 = np.sum(np.abs(pairs), axis=2)
        self.s_l2 = float(self.pair_l2.max())
        self.s_linf = float(self.pair_l1.max())
        if not all(np.isfinite(values).all() for values in
                   (self.system, self.pair_l2, self.pair_l1)):
            raise ValueError("nonfinite derived fixed-head constants")
        audit.operations.update(fixed_head_calls=0, ce_calls=0,
            softmax_with_log_prob_calls=0, log_probability_rows=0,
            head_pair_distance_matrix_builds=1, coefficient_updates=0,
            head_column_pairs_evaluated=100, analytic_output_error_rows=0,
            fixed_head_feature_gradient_rows=0, head_direction_projection_rows=0,
            head_residual_product_rows=0, error_logit_projection_rows=0,
            exact_CE_decomposition_rows=0, sufficient_radius_calls=0)

    def head(self, features):
        self.audit.operations["fixed_head_calls"] += 1
        return self.audit.head(features, self.weights, self.bias)

    def ce(self, logits, labels):
        self.audit.operations["ce_calls"] += 1
        return self.audit.ce(logits, labels)

    def distribution(self, logits):
        values = np.asarray(logits, dtype=float).reshape(-1, 10)
        self.audit.operations["softmax_with_log_prob_calls"] += 1
        self.audit.operations["softmax_rows"] += len(values)
        self.audit.operations["log_probability_rows"] += len(values)
        shifted = values-values.max(axis=1, keepdims=True)
        exponential = np.exp(shifted)
        total = exponential.sum(axis=1, keepdims=True)
        return exponential/total, shifted-np.log(total)

    def prepare(self, name, features, labels, saved_logits, saved_ce, records):
        delta = np.asarray([row["adjusted_target"] for row in records], dtype=float)
        direction = np.asarray([row["uncapped_direction"] for row in records], dtype=float)
        cap = np.array([row["feature_cap_factor"] for row in records], dtype=float)
        beta = np.array([row["beta"] for row in records], dtype=float)
        if delta.shape != features.shape or direction.shape != features.shape or not all(
                np.isfinite(values).all() for values in (delta, direction, cap, beta)):
            raise ValueError("invalid saved target dimensions or values")
        self.audit.check(name+"/cap_beta_domain", np.all((cap >= 0) & (cap <= 1) & (beta >= 0) & (beta <= 1)))
        norms = np.max(np.abs(direction), axis=1)
        expected_cap = np.ones(len(norms))
        oversized = norms > .02
        expected_cap[oversized] = .02/norms[oversized]
        self.audit.close(name+"/original_feature_cap", cap, expected_cap)
        t = cap*beta
        self.audit.close(name+"/saved_alpha", [row["alpha"] for row in records], t)
        self.audit.close(name+"/uniform_target", delta, (direction*cap[:, None])*beta[:, None])
        base_logits = self.head(features)
        target_features = features+delta
        target_logits = self.head(target_features)
        ray_delta = direction*t[:, None]
        ray_logits = self.head(features+ray_delta)
        base_ce = self.ce(base_logits, labels)
        target_ce = self.ce(target_logits, labels)
        ray_ce = self.ce(ray_logits, labels)
        self.audit.close(name+"/saved_base_logits", saved_logits, base_logits, atol=2e-12, rtol=2e-12)
        self.audit.close(name+"/saved_base_ce", saved_ce, base_ce, atol=2e-12, rtol=2e-12)
        self.audit.close(name+"/saved_target_ce", [row["fixed_head_target_ce"] for row in records],
                         target_ce, atol=2e-12, rtol=2e-12)
        p0, _ = self.distribution(base_logits)
        pt, log_pt = self.distribution(target_logits)
        label_vectors = np.eye(10)[labels]
        self.audit.operations["analytic_output_error_rows"] += 2*len(labels)
        self.audit.operations["fixed_head_feature_gradient_rows"] += len(labels)
        self.audit.operations["head_direction_projection_rows"] += len(labels)
        self.audit.operations["head_residual_product_rows"] += len(labels)
        q = pt-label_vectors
        g = q @ self.weights.T
        head_direction = direction @ self.weights
        a = np.sum(head_direction*head_direction, axis=1)
        b = np.sum(direction*direction, axis=1)
        residual = direction @ self.system.T-(label_vectors-p0) @ self.weights.T
        nominal = t*((1-t/4)*a+b)
        corrected = nominal-t*np.sum(residual*direction, axis=1)
        return {"features": features, "labels": labels, "delta": delta, "direction": direction,
            "cap": cap, "beta": beta, "t": t, "target_features": target_features,
            "target_logits": target_logits, "target_ce": target_ce, "base_ce": base_ce,
            "saved_base_ce": saved_ce, "pt": pt, "log_pt": log_pt, "q": q, "g": g,
            "g_l2": np.linalg.norm(g, axis=1), "g_l1": np.sum(np.abs(g), axis=1),
            "sy_l2": self.pair_l2[labels].max(axis=1), "sy_linf": self.pair_l1[labels].max(axis=1),
            "target_drop": base_ce-target_ce, "ray_target_drop": base_ce-ray_ce,
            "ray_nominal_budget": nominal, "ray_residual_budget": corrected,
            "target_association_error_linf": np.max(np.abs(delta-ray_delta), axis=1)}

    def candidate(self, name, target, features, saved_logits, saved_ce, samples):
        labels = target["labels"]
        logits = self.head(features)
        loss = self.ce(logits, labels)
        _, log_pf = self.distribution(logits)
        self.audit.close(name+"/saved_free_logits", saved_logits, logits, atol=2e-12, rtol=2e-12)
        self.audit.close(name+"/saved_free_ce", saved_ce, loss, atol=2e-12, rtol=2e-12)
        error = features-target["target_features"]
        ray_error = features-target["features"]-target["t"][:, None]*target["direction"]
        z = logits-target["target_logits"]
        self.audit.operations["error_logit_projection_rows"] += len(labels)
        z_from_error = error @ self.weights
        linear = np.sum(target["q"]*z, axis=1)
        feature_linear = np.sum(target["g"]*error, axis=1)
        kl = np.sum(target["pt"]*(target["log_pt"]-log_pf), axis=1)
        omega = np.ptp(z, axis=1)
        u_h = linear+omega*omega/8
        u_l = z.max(axis=1)-z[np.arange(len(labels)), labels]
        upper = np.minimum(u_h, u_l)
        change = loss-target["base_ce"]
        self.audit.operations["saved_ce_difference_arithmetic"] += len(labels)
        saved_change = saved_ce-target["saved_base_ce"]
        self.audit.operations["exact_CE_decomposition_rows"] += len(labels)
        drop = target["target_drop"]
        self.audit.close(name+"/exact_decomposition", change, -drop+linear+kl, atol=5e-12, rtol=2e-11)
        self.audit.close(name+"/feature_logit_error_binding", z, z_from_error, atol=5e-12, rtol=2e-11)
        self.audit.check(name+"/finite_KL_upper_bound", bool(np.all(kl >= -5e-12)
            and np.all(kl <= omega*omega/8+5e-12)))
        self.audit.check(name+"/finite_loss_upper_bound", bool(np.all(change <= -drop+upper+5e-12)))
        rows = []
        for i, sample in enumerate(samples):
            e2, ei = float(np.linalg.norm(error[i])), float(np.max(np.abs(error[i])))
            self.audit.operations["sufficient_radius_calls"] += 2
            rho2, why2 = radius(drop[i], target["g_l2"][i], self.s_l2, target["sy_l2"][i])
            rhoi, whyi = radius(drop[i], target["g_l1"][i], self.s_linf, target["sy_linf"][i])
            direction_norm = float(np.linalg.norm(target["direction"][i]))
            ray_error_norm = float(np.linalg.norm(ray_error[i]))
            gap = float(drop[i]-upper[i])
            rows.append({"sample": int(sample), "label": int(labels[i]),
                "t": float(target["t"][i]), "cap": float(target["cap"][i]), "beta": float(target["beta"][i]),
                "target_drop": float(drop[i]), "ray_target_drop": float(target["ray_target_drop"][i]),
                "ray_nominal_budget": float(target["ray_nominal_budget"][i]),
                "ray_residual_budget": float(target["ray_residual_budget"][i]),
                "target_association_error_linf": float(target["target_association_error_linf"][i]),
                "linear_logit_error": float(linear[i]), "linear_feature_error": float(feature_linear[i]),
                "KL_target_to_free": float(kl[i]), "logit_error_range": float(omega[i]),
                "U_Hoeffding": float(u_h[i]), "U_label_max": float(u_l[i]), "U_min": float(upper[i]),
                "computed_sufficient_gap": gap, "computed_condition_holds": gap > 0,
                "gap_exceeds_numeric_consistency_tolerance": gap > 5e-12,
                "head_CE_change": float(change[i]), "saved_native_CE_change": float(saved_change[i]),
                "actual_head_CE_decreased": bool(change[i] < 0),
                "feature_error_l2": e2, "feature_error_linf": ei,
                "radius_l2": None if rho2 is None else float(rho2), "radius_l2_unavailable_reason": why2,
                "radius_linf": None if rhoi is None else float(rhoi), "radius_linf_unavailable_reason": whyi,
                "error_over_radius_l2": None if rho2 is None else ratio(e2, rho2),
                "radius_over_error_l2": None if rho2 is None else ratio(rho2, e2),
                "error_over_radius_linf": None if rhoi is None else ratio(ei, rhoi),
                "radius_over_error_linf": None if rhoi is None else ratio(rhoi, ei),
                "ray_error_over_t_direction": ratio(ray_error_norm, target["t"][i]*direction_norm),
                "radius_l2_over_t": None if rho2 is None else ratio(rho2, target["t"][i]),
                "uncapped_direction_l2": direction_norm,
                "ray_target_displacement_l2": float(target["t"][i]*direction_norm),
                "stored_target_displacement_l2": float(np.linalg.norm(target["delta"][i])),
                "ray_realization_error_l2": ray_error_norm,
                "zero_realization_error": e2 == 0, "zero_target_time": bool(target["t"][i] == 0)})
        gap = float(np.mean(drop-upper))
        return rows, {"examples": len(rows), "mean_target_drop": float(drop.mean()),
            "mean_signed_error_upper": float(upper.mean()), "computed_batch_sufficient_gap": gap,
            "computed_CE_gate_sufficient": gap > 1e-10,
            "gap_exceeds_gate_plus_numeric_consistency_tolerance": gap > 1e-10+5e-12,
            "actual_mean_head_CE_change": float(change.mean()),
            "actual_mean_saved_native_CE_change": float(saved_change.mean()),
            "examples_condition_holds": sum(row["computed_condition_holds"] for row in rows),
            "condition_fail_but_CE_decreases": sum(not row["computed_condition_holds"]
                and row["actual_head_CE_decreased"] for row in rows),
            "scope": "Computed finite-precision sufficient-condition diagnostics; bound failure is not a CE failure or interval proof"}
