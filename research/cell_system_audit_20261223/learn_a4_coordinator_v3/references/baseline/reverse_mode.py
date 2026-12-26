"""True HIPS Autograd reverse AD for the fixed 25-parameter affine surrogate."""
import time
from baseline_common import (ETA, LAMBDA, Q, WIDTH, feature_rows, fraction_float64_rows,
                             project_float64, reader_scores, require, target_values, theta_values)

class ReverseMode:
    def __init__(self, dependencies):
        self.dependencies = dependencies
        self.gradient_attempts = 0
        self.gradient_returns = 0

    def step(self, exact_phi, targets, theta_q24, parent_q24, actual_reader_scores_q24):
        started, cpu = time.perf_counter_ns(), time.process_time_ns()
        phi = feature_rows(exact_phi, 16)
        y = target_values(targets, 16)
        theta = theta_values(theta_q24)
        parent = theta_values(parent_q24)
        actual_scores = reader_scores(actual_reader_scores_q24)
        deps = self.dependencies
        np, anp, autograd = deps.numpy, deps.autograd_numpy, deps.autograd
        matrix64 = fraction_float64_rows(phi)
        matrix = np.asarray(matrix64, dtype=np.float64)
        target = np.asarray(y, dtype=np.float64)
        current = np.asarray(theta, dtype=np.float64) / Q
        reference = np.asarray(parent, dtype=np.float64) / Q
        require(matrix.shape == (16, WIDTH) and matrix.dtype == np.dtype("float64"),
                "dense binary64 feature matrix")
        graph_evaluations = 0

        def objective(parameters):
            nonlocal graph_evaluations
            graph_evaluations += 1
            residual = anp.dot(matrix, parameters) - target
            penalty = parameters - reference
            return 0.5 * anp.mean(residual * residual) + 0.5 * LAMBDA * anp.sum(penalty * penalty)

        self.gradient_attempts += 1
        gradient = autograd.grad(objective)(current)
        self.gradient_returns += 1
        require(isinstance(gradient, np.ndarray) and gradient.shape == (WIDTH,)
                and gradient.dtype == np.dtype("float64") and bool(np.all(np.isfinite(gradient))),
                "actual reverse AD finite gradient")
        require(graph_evaluations == 1, "one actual reverse-mode graph evaluation")
        unprojected = current - ETA * gradient
        raw_candidate = [float(x) for x in unprojected]
        candidate = project_float64(raw_candidate)
        return {
            "schema": "hepta.learn.baselines.reverse-step.v1",
            "status": "NUMERIC_CANDIDATE_ONLY",
            "theta_before_q24": list(theta), "fixed_generation_parent_q24": list(parent),
            "theta_after_q24": candidate,
            "actual_reader_scores_q24_from_caller": list(actual_scores),
            "reader_provenance_authenticated_here": False,
            "phi_float64_hex": [[x.hex() for x in row] for row in matrix64],
            "gradient_float64_hex": [float(x).hex() for x in gradient],
            "unprojected_float64_hex": [x.hex() for x in raw_candidate],
            "eta": ETA, "lambda": LAMBDA, "autograd_grad_invocations": 1,
            "surrogate_graph_evaluations": graph_evaluations,
            "new_reader_calls_inside_module": 0, "required_external_reader_records": 16,
            "new_hia_f0_calls": 0, "adoption_authority": False,
            "wall_ns": time.perf_counter_ns() - started,
            "process_cpu_ns": time.process_time_ns() - cpu,
            "wall_scope": "function entry through result preparation; caller also accounts serialization, dependency activation and actual Reader consumption",
            "scope": "fixed affine-head continuous surrogate reverse AD; not full-network BPTT or the exact derivative of quantized Reader"}
