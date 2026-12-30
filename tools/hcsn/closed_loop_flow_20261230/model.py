"""Finite two-cell probability/readout/memory feedback, synchronous frozen map.

Only p0, q0, W and H are differentiable inputs. Financial coefficients,
external input table, duration, layout, spectrum and step count are fixed.
"""
from fractions import Fraction as F
import math

import torch

LAMBDAS = (0.25, 1., 4.)
WEIGHTS = (0.25, 0.5, 0.25)
BIAS = (0.0625, -0.0625)
W_LIMIT, H_LIMIT = F(1, 16), F(1, 32)
MAX_STEPS, MAX_DURATION, MAX_BITS = 256, 8., 128


def _tensor(value, shape, name):
    if (not isinstance(value, torch.Tensor) or value.layout != torch.strided
            or value.device.type != "cpu" or value.dtype != torch.float64
            or tuple(value.shape) != shape
            or not bool(torch.isfinite(value.detach()).all())):
        raise ValueError(name + " requires finite strided CPU float64 values")


def _fraction(value):
    x = F(float(value))
    if abs(x.numerator).bit_length() > MAX_BITS or x.denominator.bit_length() > MAX_BITS:
        raise ValueError("stored values exceed the 128-bit Fraction profile")
    return x


def _flat(value):
    return tuple(_fraction(x) for x in value.detach().reshape(-1).tolist())


def _initial(p, q, W, H):
    for value, shape, name in ((p, (2, 3), "probability"), (q, (2, 2, 3), "memory"),
                               (W, (2, 2, 2), "W"), (H, (2, 2, 2), "H")):
        _tensor(value, shape, name)
    pv, qv, wv, hv = map(_flat, (p, q, W, H))
    if min(pv) < 0 or any(sum(pv[3*i:3*i+3], F()) != 1 for i in range(2)):
        raise ValueError("each stored initial probability row must sum exactly to one")
    caps = (F(4), F(1), F(1, 4)) * 4
    if any(x < 0 or x > cap for x, cap in zip(qv, caps)):
        raise ValueError("initial memory must be in [0,1/lambda] for each mode")
    if any(abs(x) > W_LIMIT for x in wv) or any(abs(x) > H_LIMIT for x in hv):
        raise ValueError("feedback weights exceed the fixed small-gain parameter box")
    return pv, qv, wv, hv


def _validate(p, q, W, H, c, inputs, duration, steps):
    if type(steps) is not int or not 1 <= steps <= MAX_STEPS:
        raise ValueError("fixed Python integer steps in [1,256] required")
    if (type(duration) is not float or not math.isfinite(duration)
            or not 0 < duration <= MAX_DURATION):
        raise ValueError("constant Python-float duration in (0,8] required")
    _fraction(duration)
    _initial(p, q, W, H)
    _tensor(c, (3, 2), "fixed dual readout")
    _tensor(inputs, (steps, 2), "fixed external inputs")
    if c.requires_grad or inputs.requires_grad:
        raise ValueError("financial readout and external input table are fixed")
    cv, uv = _flat(c), _flat(inputs)
    if min(cv) < 0 or max(cv) > 1 or cv[-2:] != (F(), F(1)):
        raise ValueError("readout must be in [0,1] with recovery row (0,1)")
    if any(abs(x) > 1 for x in uv):
        raise ValueError("external input coordinates must lie in [-1,1]")


def _stage(p, q, W, H, c, external_input):
    y = p @ c
    memory_readout = (q * q.new_tensor(WEIGHTS)).sum(dim=-1)
    z = (external_input / 4 + p.new_tensor(BIAS)
         + (W * y).sum(dim=(1, 2)) + (H * memory_readout).sum(dim=(1, 2)))
    s = torch.sigmoid(z)
    u, d = 1 + s / 4, 1 + (1 - s) / 4
    v, zero, one = d, torch.zeros_like(s), torch.ones_like(s)
    rates = torch.stack((torch.stack((zero, u, d), dim=-1),
                         torch.stack((v, zero, zero), dim=-1),
                         torch.stack((zero, one, zero), dim=-1)), dim=-2)
    Q = rates - torch.diag_embed(rates.sum(dim=-1))
    return Q, y, z, p[:, 0] * d, p[:, 2]


def trajectory(p0, q0, W, H, c, inputs, *, duration, steps):
    """Propagate all 18 state coordinates and preserve their Torch graph.

    Only the public initial state is checked for exact stored probability mass.
    Intermediate states are neither renormalized nor revalidated as new inputs.
    Every cell/mode uses the same old p/q/readout. Returned fluxes are
    instantaneous old-state rates, not integrated event counts.
    """
    _validate(p0, q0, W, H, c, inputs, duration, steps)
    h, p, q = duration / steps, p0, q0
    lambdas = q0.new_tensor(LAMBDAS)
    decay, gain = torch.exp(-h*lambdas), -torch.expm1(-h*lambdas)/lambdas
    ps, qs, matrices, readouts, logits, trigger, recovery = [p], [q], [], [], [], [], []
    for k in range(steps):
        Q, y, z, jin, jout = _stage(p, q, W, H, c, inputs[k])
        next_p = torch.stack([p[i] @ torch.matrix_exp(h*Q[i]) for i in range(2)])
        next_q = decay*q + gain*y[:, :, None]
        matrices.append(Q)
        readouts.append(y)
        logits.append(z)
        trigger.append(jin)
        recovery.append(jout)
        p, q = next_p, next_q
        ps.append(p)
        qs.append(q)
    if not bool(torch.isfinite(p.detach()).all() & torch.isfinite(q.detach()).all()):
        raise ArithmeticError("nonfinite complete closed-loop state")
    return {"p": p, "q": q, "p_history": torch.stack(ps), "q_history": torch.stack(qs),
            "Q_history": torch.stack(matrices), "y_history": torch.stack(readouts),
            "z_history": torch.stack(logits), "trigger_flux_history": torch.stack(trigger),
            "recovery_flux_history": torch.stack(recovery)}


def direction_metadata(p, q, W, H, dp, dq, dW, dH):
    """Exact affine-direction feasibility for the declared initial/weight box.

    No validator derivative or floating error bound is provided. The radius
    excludes resource/representability gates on any later call.
    """
    values = _initial(p, q, W, H)
    for value, shape, name in ((dp, (2, 3), "dp"), (dq, (2, 2, 3), "dq"),
                               (dW, (2, 2, 2), "dW"), (dH, (2, 2, 2), "dH")):
        _tensor(value, shape, name)
    changes = tuple(map(_flat, (dp, dq, dW, dH)))
    if any(sum(changes[0][3*i:3*i+3], F()) != 0 for i in range(2)):
        raise ValueError("probability directions must have exact zero row sums")
    constraints = list(zip(values[0], changes[0]))
    caps = (F(4), F(1), F(1, 4)) * 4
    for x, dx, cap in zip(values[1], changes[1], caps):
        constraints.extend(((x, dx), (cap-x, -dx)))
    for xs, dxs, cap in ((values[2], changes[2], W_LIMIT), (values[3], changes[3], H_LIMIT)):
        for x, dx in zip(xs, dxs):
            constraints.extend(((cap+x, dx), (cap-x, -dx)))
    ratios = [x/abs(dx) for x, dx in constraints if dx]
    return {"symmetric_parameter_radius": min(ratios) if ratios else None,
            "positive_side_locally_feasible": all(x > 0 or dx >= 0 for x, dx in constraints),
            "negative_side_locally_feasible": all(x > 0 or dx <= 0 for x, dx in constraints),
            "scope": "declared affine initial-state and feedback box; floating/resource gates excluded"}


def stability_contract():
    """Exact rational comparison matrix valid on the declared complete domain.

    Its 14 distances are two cell probability L1 distances followed by twelve
    memory-coordinate distances. Stored readouts separately pass the [0,1] gate.
    """
    lambdas, weights = (F(1, 4), F(1), F(4)), (F(1, 4), F(1, 2), F(1, 4))
    matrix = [[F() for _ in range(14)] for _ in range(14)]
    omega = (F(1), F(1)) + tuple(1/x for _ in range(4) for x in lambdas)
    gamma, lip = F(1, 8), F(1, 8)
    for i in range(2):
        matrix[i][i] = -1
        for j in range(2):
            matrix[i][j] += lip*2*W_LIMIT*F(1, 2)
            for channel in range(2):
                for mode in range(3):
                    index = 2+(2*j+channel)*3+mode
                    matrix[i][index] = lip*H_LIMIT*weights[mode]
    for j in range(2):
        for channel in range(2):
            for mode, rate in enumerate(lambdas):
                index = 2+(2*j+channel)*3+mode
                matrix[index][j], matrix[index][index] = F(1, 2), -rate
    products = tuple(sum((a*b for a, b in zip(row, omega)), F()) for row in matrix)
    dc_gain = sum((w/rate for w, rate in zip(weights, lambdas)), F())
    return {"matrix": tuple(tuple(row) for row in matrix), "omega": omega,
            "gamma": gamma, "row_products": products,
            "exact_small_gain_passed": all(x <= -gamma*w for x, w in zip(products, omega)),
            "generator_alpha_lower": F(1), "generator_lipschitz_upper": lip,
            "feedback_gain_g": F(41, 1024), "memory_DC_gain": dc_gain,
            "logit_absolute_bound": F(1, 4)+F(1, 16)+4*W_LIMIT+4*H_LIMIT*dc_gain,
            "discrete_contraction": "rho(h)=(1+exp(-h/4))/2 for the ideal synchronous map"}
