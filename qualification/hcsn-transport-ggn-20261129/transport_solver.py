"""Matrix-free transport GGN for the original shared-head objective.

This is iterative analytic-gradient optimization, not gradient-free learning.
No dataset loading, fitting, or filesystem mutation occurs on import.
"""

from __future__ import annotations

import math
import time

import torch
from torch.nn import functional as F

EPS = 1e-12
RULE = {
    "outer_iterations": 6,
    "pcg_iterations": 8,
    "pcg_relative_residual": 1e-3,
    "initial_damping_scale": 1e-3,
    "minimum_damping_scale": 1e-8,
    "accepted_damping_divisor": 3.0,
    "rejected_damping_multiplier": 10.0,
    "alphas": [1.0, 0.5, 0.25, 0.125, 0.0625, 0.03125],
    "armijo": 1e-4,
    "psd_relative_tolerance": 1e-10,
    "deployment_gain": 0.25,
    "epsilon": EPS,
}


class NumericalStateError(RuntimeError):
    """An explicit refused numerical state; never triggers another optimizer."""


def sym(value):
    return (value + value.T) / 2


def inner(left, right):
    return (left * right).sum()


def require_finite(value, code):
    if not bool(torch.isfinite(value).all()):
        raise NumericalStateError(code)


class Geometry:
    def __init__(self, original, anchors):
        start = time.perf_counter()
        self.w0 = original.detach().double().clone()
        self.anchors = anchors.detach().double().clone()
        self.width, self.output_width = self.w0.shape
        self.eye = torch.eye(self.width, dtype=torch.float64, device="cpu")
        if self.w0.device.type != "cpu" or self.anchors.device.type != "cpu":
            raise ValueError("CPU-only geometry")
        require_finite(self.w0, "NONFINITE_PARENT")
        require_finite(self.anchors, "NONFINITE_ANCHOR")
        self.s = self.eye + 1024 * (self.anchors.T @ self.anchors)
        eigen_start = time.perf_counter()
        eigen, vectors = torch.linalg.eigh(self.s)
        require_finite(eigen, "NONFINITE_S_SPECTRUM")
        if float(eigen.min()) <= 0:
            raise NumericalStateError("NONPOSITIVE_S")
        self.shalf = (vectors * eigen.sqrt()) @ vectors.T
        self.sinvhalf = (vectors * eigen.rsqrt()) @ vectors.T
        self.b = self.shalf @ self.w0
        self.q0 = self.b @ self.b.T
        self.q_eigen, self.q_vectors = torch.linalg.eigh(self.q0)
        require_finite(self.q_eigen, "NONFINITE_Q0_SPECTRUM")
        if float(self.q_eigen.min()) <= 0:
            raise NumericalStateError("NONPOSITIVE_Q0")
        self.eigensolve_seconds = time.perf_counter() - eigen_start
        aj = self.anchors @ self.sinvhalf
        self.g = self.sinvhalf.T @ self.sinvhalf + 1024 * (aj.T @ aj)
        self.setup_seconds = time.perf_counter() - start
        self.summary = {
            "s_eigen_min": float(eigen.min()),
            "s_eigen_max": float(eigen.max()),
            "q0_eigen_min": float(self.q_eigen.min()),
            "q0_eigen_max": float(self.q_eigen.max()),
            "g_minus_identity_max_abs": float((self.g - self.eye).abs().max()),
            "initial_factorization_max_abs": float(
                (self.sinvhalf @ self.b - self.w0).abs().max()
            ),
            "initial_weight_exact_numeric_equal": bool(
                torch.equal(self.weight(self.eye), self.w0)
            ),
            "setup_seconds": self.setup_seconds,
            "eigensolve_seconds": self.eigensolve_seconds,
            "setup_eigendecompositions": 2,
        }

    def weight(self, transport):
        return self.w0 + self.sinvhalf @ (sym(transport) - self.eye) @ self.b

    def direction(self, direction):
        return self.sinvhalf @ sym(direction) @ self.b

    def penalty(self, transport, count):
        # Evaluate the original expression, including the actual W-W0 rounding.
        delta = self.weight(transport) - self.w0
        return (delta.square().sum() + 1024 * (self.anchors @ delta).square().sum()) / (
            count * self.output_width
        )

    def penalty_gradient(self, transport, count):
        delta = self.weight(transport) - self.w0
        covector = delta + 1024 * (self.anchors.T @ (self.anchors @ delta))
        return (
            2 * sym(self.sinvhalf.T @ covector @ self.b.T) / (count * self.output_width)
        )

    def penalty_hvp(self, direction, count):
        return 2 * sym(self.g @ sym(direction) @ self.q0) / (count * self.output_width)

    def precondition(self, residual, count, damping):
        denominator = (self.q_eigen[:, None] + self.q_eigen[None, :]) / (
            count * self.output_width
        ) + damping
        require_finite(denominator, "PCG_NONFINITE_PRECONDITIONER")
        if float(denominator.min()) <= 0:
            raise NumericalStateError("PCG_NONPOSITIVE_PRECONDITIONER")
        coordinates = self.q_vectors.T @ residual @ self.q_vectors
        return sym(self.q_vectors @ (coordinates / denominator) @ self.q_vectors.T)


class Objective:
    def __init__(self, geometry, keys, text, targets):
        self.geometry = geometry
        self.keys = keys.detach().double()
        self.text = text.detach().double()
        self.targets = targets.detach().long()
        self.count = len(keys)
        self.calls = {"context": 0, "score_jvp": 0, "score_vjp": 0, "ggn_hvp": 0}
        if self.count == 0 or len(self.targets) != self.count:
            raise ValueError("nonempty matching training rows")

    def context(self, transport, derivatives=True):
        self.calls["context"] += 1
        weight = self.geometry.weight(transport)
        z, u = self.keys @ weight, self.text @ weight
        rz, ru = z.norm(dim=1, keepdim=True), u.norm(dim=1, keepdim=True)
        if derivatives and (bool((rz == EPS).any()) or bool((ru == EPS).any())):
            raise NumericalStateError("NONDIFFERENTIABLE_NORM")
        p, q = F.normalize(z, dim=-1, eps=EPS), F.normalize(u, dim=-1, eps=EPS)
        scores = 12 * (p @ q.T)
        loss = F.cross_entropy(scores, self.targets) + self.geometry.penalty(
            transport, self.count
        )
        require_finite(scores, "NONFINITE_SCORES")
        require_finite(loss, "NONFINITE_OBJECTIVE")
        return {
            "transport": transport,
            "z": z,
            "u": u,
            "rz": rz,
            "ru": ru,
            "p": p,
            "q": q,
            "scores": scores,
            "probabilities": scores.softmax(dim=1),
            "loss": loss,
        }

    @staticmethod
    def normalize_direction(value, normalized, norms):
        denominator = norms.clamp_min(EPS)
        sphere = value - normalized * (normalized * value).sum(dim=1, keepdim=True)
        return torch.where(norms > EPS, sphere, value) / denominator

    def score_jvp(self, context, direction):
        self.calls["score_jvp"] += 1
        dw = self.geometry.direction(direction)
        dp = self.normalize_direction(self.keys @ dw, context["p"], context["rz"])
        dq = self.normalize_direction(self.text @ dw, context["q"], context["ru"])
        return 12 * (dp @ context["q"].T + context["p"] @ dq.T)

    def score_vjp(self, context, cotangent):
        self.calls["score_vjp"] += 1
        gp, gq = 12 * (cotangent @ context["q"]), 12 * (cotangent.T @ context["p"])
        gz = self.normalize_direction(gp, context["p"], context["rz"])
        gu = self.normalize_direction(gq, context["q"], context["ru"])
        gw = self.keys.T @ gz + self.text.T @ gu
        return sym(self.geometry.sinvhalf.T @ gw @ self.geometry.b.T)

    def gradient(self, context):
        cotangent = context["probabilities"].clone()
        cotangent[torch.arange(self.count), self.targets] -= 1
        return self.score_vjp(
            context, cotangent / self.count
        ) + self.geometry.penalty_gradient(context["transport"], self.count)

    def ggn_hvp(self, context, direction, damping=0.0):
        self.calls["ggn_hvp"] += 1
        value = self.score_jvp(context, direction)
        p = context["probabilities"]
        hvalue = p * (value - (p * value).sum(dim=1, keepdim=True)) / self.count
        return (
            self.score_vjp(context, hvalue)
            + self.geometry.penalty_hvp(direction, self.count)
            + damping * direction
        )


def pcg(objective, context, gradient, damping):
    right = -sym(gradient)
    norm = float(right.norm())
    if not norm:
        return torch.zeros_like(right), {
            "status": "ZERO_RIGHT_HAND_SIDE",
            "iterations": 0,
            "relative_residual": 0.0,
        }
    require_finite(right, "PCG_NONFINITE_RIGHT_HAND_SIDE")
    if not math.isfinite(norm):
        raise NumericalStateError("PCG_NONFINITE_RIGHT_HAND_SIDE_NORM")
    output, residual = torch.zeros_like(right), right.clone()
    z = objective.geometry.precondition(residual, objective.count, damping)
    require_finite(z, "PCG_NONFINITE_PRECONDITIONED_RESIDUAL")
    product = float(inner(residual, z))
    if not math.isfinite(product):
        raise NumericalStateError("PCG_NONFINITE_PRECONDITIONED_NORM")
    if not product > 0:
        raise NumericalStateError("PCG_NONPOSITIVE_PRECONDITIONED_NORM")
    direction, history = z.clone(), []
    for index in range(RULE["pcg_iterations"]):
        hd = objective.ggn_hvp(context, direction, damping)
        require_finite(hd, "PCG_NONFINITE_CURVATURE")
        curvature = float(inner(direction, hd))
        if not math.isfinite(curvature):
            raise NumericalStateError("PCG_NONFINITE_CURVATURE_PRODUCT")
        if not curvature > 0:
            raise NumericalStateError("PCG_NONPOSITIVE_CURVATURE")
        step = product / curvature
        output = sym(output + step * direction)
        residual = sym(residual - step * hd)
        require_finite(output, "PCG_NONFINITE_DIRECTION")
        require_finite(residual, "PCG_NONFINITE_RESIDUAL")
        relative = float(residual.norm()) / norm
        history.append(relative)
        if relative <= RULE["pcg_relative_residual"]:
            return output, {
                "status": "RESIDUAL_CONVERGED",
                "iterations": index + 1,
                "relative_residual": relative,
                "history": history,
            }
        z = objective.geometry.precondition(residual, objective.count, damping)
        require_finite(z, "PCG_NONFINITE_PRECONDITIONED_RESIDUAL")
        new_product = float(inner(residual, z))
        if not math.isfinite(new_product):
            raise NumericalStateError("PCG_NONFINITE_PRECONDITIONED_NORM")
        if not new_product > 0:
            raise NumericalStateError("PCG_NONPOSITIVE_PRECONDITIONED_NORM")
        direction = sym(z + (new_product / product) * direction)
        product = new_product
    return output, {
        "status": "ITERATION_LIMIT",
        "iterations": RULE["pcg_iterations"],
        "relative_residual": history[-1],
        "history": history,
    }


def project_psd(transport):
    start = time.perf_counter()
    require_finite(transport, "PSD_NONFINITE_INPUT")
    eigen, vectors = torch.linalg.eigh(sym(transport))
    require_finite(eigen, "PSD_NONFINITE_SPECTRUM")
    projected = sym((vectors * eigen.clamp_min(0)) @ vectors.T)
    after = torch.linalg.eigvalsh(projected)
    scale = max(1.0, float(after.abs().max()))
    if float(after.min()) < -RULE["psd_relative_tolerance"] * scale:
        raise NumericalStateError("PSD_RECONSTRUCTION_FAILED")
    return projected, {
        "negative_eigenvalues": int((eigen < 0).sum()),
        "minimum_eigen_before": float(eigen.min()),
        "minimum_eigen_after": float(after.min()),
        "projection_frobenius_change": float((projected - transport).norm()),
        "eigendecompositions": 2,
        "seconds": time.perf_counter() - start,
    }


@torch.no_grad()
def fit_stage(geometry, transport, keys, text, targets):
    start = time.perf_counter()
    objective = Objective(geometry, keys, text, targets)
    state = sym(transport.detach().clone())
    scale = (
        2
        * float(geometry.q0.trace())
        / (len(keys) * geometry.output_width * geometry.width)
    )
    damping = RULE["initial_damping_scale"] * scale
    records, accepted = [], 0
    for outer in range(RULE["outer_iterations"]):
        began = time.perf_counter()
        row = {"outer": outer, "damping": damping, "accepted": False, "trials": []}
        try:
            context = objective.context(state)
            row["objective_before"] = float(context["loss"])
            gradient = objective.gradient(context)
            require_finite(gradient, "NONFINITE_GRADIENT")
            row["gradient_norm"] = float(gradient.norm())
            pcg_start = time.perf_counter()
            direction, pcg_record = pcg(objective, context, gradient, damping)
            row.update(pcg=pcg_record, pcg_seconds=time.perf_counter() - pcg_start)
            if pcg_record["status"] == "ZERO_RIGHT_HAND_SIDE":
                row.update(
                    status="CONVERGED_ZERO_GRADIENT",
                    seconds=time.perf_counter() - began,
                )
                records.append(row)
                break
            for alpha in RULE["alphas"]:
                trial_start = time.perf_counter()
                trial = {"alpha": alpha}
                try:
                    candidate, projection = project_psd(state + alpha * direction)
                    displacement = candidate - state
                    linear = float(inner(gradient, displacement))
                    trial.update(projection=projection, directional_prediction=linear)
                    if not linear < 0:
                        trial["status"] = "NON_DESCENT_PROJECTED_STEP"
                    else:
                        candidate_context = objective.context(candidate)
                        value = float(candidate_context["loss"])
                        bound = row["objective_before"] + RULE["armijo"] * linear
                        trial.update(objective=value, armijo_bound=bound)
                        if value <= bound:
                            state = candidate
                            accepted += 1
                            row.update(
                                accepted=True,
                                status="ACCEPTED",
                                objective_after=value,
                                accepted_alpha=alpha,
                            )
                            trial["status"] = "ACCEPTED"
                        else:
                            trial["status"] = "ARMIJO_REJECTED"
                except NumericalStateError as error:
                    trial["status"] = str(error)
                trial["seconds"] = time.perf_counter() - trial_start
                row["trials"].append(trial)
                if row["accepted"]:
                    break
            if row["accepted"]:
                damping = max(
                    damping / RULE["accepted_damping_divisor"],
                    RULE["minimum_damping_scale"] * scale,
                )
            else:
                row["status"] = "NO_ACCEPTABLE_STEP"
                damping *= RULE["rejected_damping_multiplier"]
        except NumericalStateError as error:
            row["status"] = str(error)
            damping *= RULE["rejected_damping_multiplier"]
        row["seconds"] = time.perf_counter() - began
        records.append(row)
    result = {
        "accepted_steps": accepted,
        "outer_steps": len(records),
        "outer": records,
        "calls": objective.calls,
        "seconds": time.perf_counter() - start,
        "fit_completed_under_fixed_budget": True,
        "state_changed": bool(not torch.equal(state, transport)),
        "fallback_optimizer_used": False,
        "refused_outer_steps": sum(
            r["status"] not in ("ACCEPTED", "CONVERGED_ZERO_GRADIENT") for r in records
        ),
    }
    return state, result


@torch.no_grad()
def canonical_factor(geometry, weight):
    """Independent weighted Procrustes diagnostic, not a training update."""
    start = time.perf_counter()
    # QR avoids forming a Gram matrix merely to refactor it; original W is full row rank.
    _, triangular = torch.linalg.qr(weight.double().T, mode="reduced")
    factor = triangular.T
    cross = factor.T @ geometry.s @ geometry.w0
    left, singular, right = torch.linalg.svd(cross, full_matrices=False)
    canonical = factor @ left @ right
    require_finite(canonical, "NONFINITE_CANONICAL_FACTOR")
    numerator = float(
        (canonical - geometry.w0).square().sum()
        + 1024 * (geometry.anchors @ (canonical - geometry.w0)).square().sum()
    )
    reference = float(
        (weight.double() - geometry.w0).square().sum()
        + 1024 * (geometry.anchors @ (weight.double() - geometry.w0)).square().sum()
    )
    metric = weight.double() @ weight.double().T
    formula = float(
        (geometry.s @ metric).trace()
        + (geometry.s @ (geometry.w0 @ geometry.w0.T)).trace()
        - 2 * singular.sum()
    )
    return canonical, {
        "seconds": time.perf_counter() - start,
        "qr": 1,
        "svd": 1,
        "raw_metric_max_abs_change": float(
            (canonical @ canonical.T - metric).abs().max()
        ),
        "original_penalty_numerator": reference,
        "canonical_penalty_numerator": numerator,
        "minimum_penalty_trace_formula": formula,
        "formula_absolute_cancellation_error": abs(formula - numerator),
    }
