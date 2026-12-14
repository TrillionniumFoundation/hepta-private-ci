"""Direct residual ridge for fixed24-dimensional decoder features."""
import hashlib

import numpy as np

RIDGE = .001


class Moments:
    def __init__(self, output_dim):
        self.n, self.requests, self.batches = 0, 0, 0
        self.sum_x = np.zeros(24, dtype="float64")
        self.sum_t = np.zeros(output_dim, dtype="float64")
        self.sum_xx = np.zeros((24, 24), dtype="float64")
        self.sum_xt = np.zeros((24, output_dim), dtype="float64")
        self.sum_t2 = 0.
        self.feature_hash = hashlib.sha256()
        self.target_hash = hashlib.sha256()
        self.gram_mac = self.cross_mac = self.target_norm_mac = 0

    def add(self, features, target):
        """features[path,request,24]; target[request,D] is shared across paths."""
        features = np.asarray(features)
        target = np.asarray(target, dtype="float64")
        if features.ndim != 3 or features.shape[0] != 21 or features.shape[2] != 24 or target.shape != (features.shape[1], len(self.sum_t)):
            raise ValueError("streaming moment geometry")
        if not np.isfinite(features).all() or not np.isfinite(target).all():
            raise ArithmeticError("nonfinite streaming feature/target")
        self.feature_hash.update(np.ascontiguousarray(features).tobytes())
        self.target_hash.update(np.ascontiguousarray(target).tobytes())
        x = features.astype("float64")
        flat = x.reshape(-1, 24)
        requests, outputs = len(target), target.shape[1]
        self.sum_x += flat.sum(0)
        self.sum_t += 21 * target.sum(0)
        self.sum_xx += flat.T @ flat
        # Exactly the uniform21-path objective; no21-fold target materialization.
        self.sum_xt += x.sum(0).T @ target
        self.sum_t2 += 21 * float(target.ravel() @ target.ravel())
        self.n += len(flat)
        self.requests += requests
        self.batches += 1
        self.gram_mac += len(flat) * 24 * 24
        self.cross_mac += requests * 24 * outputs
        self.target_norm_mac += requests * outputs

    def solve(self, old_weight, old_bias, guard=lambda: None):
        w0 = np.asarray(old_weight, dtype="float64").T
        b0 = np.asarray(old_bias, dtype="float64")
        n, d, outputs = self.n, 24, len(b0)
        if n == 0 or w0.shape != (d, outputs) or b0.shape != self.sum_t.shape:
            raise ValueError("empty/mismatched ridge problem")
        mx, mt = self.sum_x / n, self.sum_t / n
        cxx = self.sum_xx / n - np.outer(mx, mx)
        cxt = self.sum_xt / n - np.outer(mx, mt)
        cxx = (cxx + cxx.T) / 2
        gram = cxx + RIDGE * np.eye(d)
        rhs = cxt - cxx @ w0
        mean_residual = mt - mx @ w0 - b0
        lower = np.zeros((d, d), dtype="float64")
        cholesky_mac = 0
        for i in range(d):
            guard()
            for j in range(i + 1):
                value = gram[i, j] - np.dot(lower[i, :j], lower[j, :j])
                cholesky_mac += j
                if i == j and value <= 0:
                    raise ArithmeticError("regularized Gram is not positive definite")
                lower[i, j] = np.sqrt(value) if i == j else value / lower[j, j]
        middle, delta = np.zeros_like(rhs), np.zeros_like(rhs)
        triangular_mac = 0
        for i in range(d):
            middle[i] = (rhs[i] - lower[i, :i] @ middle[:i]) / lower[i, i]
            triangular_mac += i * outputs
        for i in reversed(range(d)):
            delta[i] = (middle[i] - lower[i + 1:, i] @ delta[i + 1:]) / lower[i, i]
            triangular_mac += (d - i - 1) * outputs
        assert cholesky_mac == d * (d - 1) * (d + 1) // 6
        assert triangular_mac == d * (d - 1) * outputs
        weight = w0 + delta
        bias = mt - mx @ weight
        residual = gram @ delta - rhs
        residual_max = float(np.abs(residual).max())
        if not np.isfinite(weight).all() or not np.isfinite(bias).all() or residual_max > 1e-9 * max(1., float(np.abs(rhs).max())):
            raise ArithmeticError("ridge normal equation or finite failure")
        target_variance_trace = self.sum_t2 / n - float(np.sum(mt * mt))

        def objective(w, b):
            centered = target_variance_trace - 2 * np.sum(w * cxt) + np.sum(w * (cxx @ w))
            mean_error = mt - mx @ w - b
            data = float(centered + np.sum(mean_error * mean_error))
            penalty = RIDGE * float(np.square(w - w0).sum())
            return {"transformed_target_mean_squared_error_sum_outputs": data,
                    "ridge_penalty": penalty, "objective": data + penalty}

        deployed_w, deployed_b = weight.astype("float32"), bias.astype("float32")
        objectives = {"original": objective(w0, b0), "solved_float64": objective(weight, bias),
                      "deployed_float32": objective(deployed_w.astype("float64"), deployed_b.astype("float64"))}
        if objectives["solved_float64"]["objective"] > objectives["original"]["objective"] + 1e-9:
            raise ArithmeticError("direct solution increased its declared objective")
        cpu = {"streaming_gram_mac": self.gram_mac, "streaming_cross_mac": self.cross_mac,
               "streaming_target_norm_mac": self.target_norm_mac,
               "residual_rhs_mac": d * d * outputs,
               "mean_residual_mac": d * outputs,
               "cholesky_inner_product_mac": cholesky_mac,
               "triangular_solve_mac": triangular_mac,
               "recovered_bias_mac": d * outputs,
               "normal_equation_verification_mac": d * d * outputs,
               "three_objective_diagnostics_mac": 3 * (d * d * outputs + d * outputs)}
        stats = {"n_path_request_rows": n, "requests": self.requests, "batches": self.batches,
                 "feature_dim": d, "output_dim": outputs, "lambda": RIDGE,
                 "normalization": "none; training centering only; unpenalized bias",
                 "prior": "original weight; bias unpenalized",
                 "feature_stream_sha256": self.feature_hash.hexdigest(),
                 "transformed_target_stream_sha256": self.target_hash.hexdigest(),
                 "maximum_normal_equation_residual": residual_max,
                 "cpu_dense_contractions": cpu, "total_cpu_dense_contractions": sum(cpu.values()),
                 "cholesky_scalar_divisions": d * (d - 1) // 2,
                 "cholesky_scalar_square_roots": d, "triangular_scalar_divisions": 2 * d * outputs,
                 "objectives": objectives,
                 "cost_scope": "Explicit matrix products/dot contractions; sums, outer products, activations and other pointwise work excluded and not claimed free."}
        arrays = {"sum_x": self.sum_x, "sum_t": self.sum_t, "sum_xx": self.sum_xx,
                  "sum_xt": self.sum_xt, "sum_t2": np.asarray(self.sum_t2),
                  "n": np.asarray(n, dtype="int64"), "mean_x": mx, "mean_t": mt,
                  "centered_xx": cxx, "centered_xt": cxt, "gram": gram, "rhs": rhs,
                  "mean_residual": mean_residual, "cholesky": lower,
                  "delta_weight": delta, "old_weight": np.asarray(old_weight).copy(),
                  "old_bias": np.asarray(old_bias).copy(), "new_weight_float64": weight.T,
                  "new_bias_float64": bias, "new_weight": deployed_w.T, "new_bias": deployed_b,
                  "normal_equation_residual": residual}
        return deployed_w.T, deployed_b, stats, arrays
