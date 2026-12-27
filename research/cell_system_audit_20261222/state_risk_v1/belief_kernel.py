"""Posterior moments and conditional memory-risk reference/integer shadow.

No native execution. Only causal probabilities, visible payload and actual
memory enter; latent events and ideal memory belong to the evaluator.
"""
import numpy as np

Q = 1 << 24
PAYLOAD_SCALE = 2048
COST_Q24 = 167772
HOLD, WRITE, RESET = 0, 1, 2


def _inputs(moment, probability, payload, integer):
    m, p, x = map(np.asarray, (moment, probability, payload))
    if m.ndim != 3 or m.shape[1:] != (2, 3) or not 1 <= len(m) <= 4096:
        raise ValueError("batch x 2 slots x (valid, mean, second) required")
    if p.shape != (len(m), 3) or x.shape != (len(m),):
        raise ValueError("probability or payload shape")
    if x.dtype.kind not in "iu" or np.any(x < -PAYLOAD_SCALE) or np.any(x > PAYLOAD_SCALE):
        raise ValueError("integer payload code in [-2048, 2048] required")
    if integer:
        if m.dtype.kind not in "iu" or p.dtype.kind not in "iu":
            raise ValueError("integer state and probabilities required")
        if np.any(p < 0) or np.any(p > Q) or np.any(p.sum(axis=1) != Q):
            raise ValueError("Q24 probability simplex")
        if np.any(m < -2 * Q) or np.any(m > 2 * Q) or np.any(m[:, :, (0, 2)] < 0):
            raise ValueError("bounded integer moment state")
        return m.astype(np.int64), p.astype(np.int64), x.astype(np.int64)
    if not np.isfinite(m).all() or not np.isfinite(p).all():
        raise ValueError("finite moments and probabilities required")
    if np.any(p < 0) or not np.allclose(p.sum(axis=1), 1., rtol=0, atol=1e-12):
        raise ValueError("probability simplex")
    if np.any(np.abs(m) > 2.) or np.any(m[:, :, (0, 2)] < -1e-12):
        raise ValueError("bounded moment state")
    return m.astype(np.float64), p.astype(np.float64), x.astype(np.float64)


def quantize_probability(probability):
    p = np.asarray(probability, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 3 or not np.isfinite(p).all():
        raise ValueError("finite batch x 3 probabilities")
    if np.any(p < 0) or not np.allclose(p.sum(axis=1), 1., rtol=0, atol=1e-12):
        raise ValueError("probability simplex")
    scaled = p * Q
    q = np.floor(scaled).astype(np.int64)
    remainder = Q - q.sum(axis=1)
    if np.any(remainder < 0) or np.any(remainder > 2):
        raise ArithmeticError("probability quantization remainder")
    order = np.argsort(-(scaled - q), axis=1, kind="stable")
    for j in range(2):
        rows = np.flatnonzero(remainder > j)
        q[rows, order[rows, j]] += 1
    return q


def moment_step(moment, probability, payload):
    m, p, x = _inputs(moment, probability, payload, False)
    h, w = p[:, HOLD], p[:, WRITE]
    x /= PAYLOAD_SCALE
    new = np.empty_like(m)
    new[:, :, 0] = h[:, None] * m[:, :, 0] + w[:, None]
    empty_write = w * (1. - m[:, 0, 0])
    new[:, 0, 1] = (h + w) * m[:, 0, 1] + empty_write * x
    new[:, 0, 2] = (h + w) * m[:, 0, 2] + empty_write * x * x
    new[:, 1, 1] = h * m[:, 1, 1] + w * x
    new[:, 1, 2] = h * m[:, 1, 2] + w * x * x
    return new


def _toward_zero(numerator, denominator):
    return np.where(numerator >= 0, numerator // denominator,
                    -((-numerator) // denominator))


def moment_step_q24(moment, probability, payload):
    m, p, code = _inputs(moment, probability, payload, True)
    h, w = p[:, HOLD], p[:, WRITE]
    x = code * (Q // PAYLOAD_SCALE)
    x2 = code * code * (Q // (PAYLOAD_SCALE * PAYLOAD_SCALE))
    new = np.empty_like(m)
    new[:, :, 0] = _toward_zero(h[:, None] * m[:, :, 0], Q) + w[:, None]
    empty_write = _toward_zero(w * (Q - m[:, 0, 0]), Q)
    new[:, 0, 1] = _toward_zero((h + w) * m[:, 0, 1] + empty_write * x, Q)
    new[:, 0, 2] = _toward_zero((h + w) * m[:, 0, 2] + empty_write * x2, Q)
    new[:, 1, 1] = _toward_zero(h * m[:, 1, 1] + w * x, Q)
    new[:, 1, 2] = _toward_zero(h * m[:, 1, 2] + w * x2, Q)
    return new


def error_step(bound, probability_q24, payload):
    """Error vs exact recurrence for the same Q24 probabilities, not model error."""
    b = np.asarray(bound, dtype=np.float64)
    p = np.asarray(probability_q24, dtype=np.float64) / Q
    h, w = p[:, HOLD], p[:, WRITE]
    x = np.abs(np.asarray(payload, dtype=np.float64)) / PAYLOAD_SCALE
    rho = 1. / Q
    new = np.empty_like(b)
    new[:, :, 0] = h[:, None] * b[:, :, 0] + rho
    new[:, 0, 1] = (h + w) * b[:, 0, 1] + w * x * b[:, 0, 0] + (1. + x) * rho
    new[:, 0, 2] = (h + w) * b[:, 0, 2] + w * x * x * b[:, 0, 0] + (1. + x * x) * rho
    new[:, 1, 1:] = h[:, None] * b[:, 1, 1:] + rho
    return np.nextafter(new + 32 * np.finfo(np.float64).eps, np.inf)


def action_views(value, valid, payload):
    value, valid, payload = map(np.asarray, (value, valid, payload))
    if value.ndim != 2 or value.shape[1] != 2 or valid.shape != value.shape:
        raise ValueError("two-slot actual state required")
    if value.dtype.kind not in "iu" or valid.dtype != np.bool_ or payload.shape != (len(value),):
        raise ValueError("actual state/payload types")
    if payload.dtype.kind not in "iu" or np.any(payload < -PAYLOAD_SCALE) or np.any(payload > PAYLOAD_SCALE):
        raise ValueError("payload range")
    if np.any(value < -PAYLOAD_SCALE) or np.any(value > PAYLOAD_SCALE) or np.any(value[~valid] != 0):
        raise ValueError("bounded canonical actual state")
    values = np.repeat(value[:, None, :], 3, axis=1).astype(np.int64)
    flags = np.repeat(valid[:, None, :], 3, axis=1)
    values[:, WRITE, 0] = np.where(valid[:, 0], value[:, 0], payload)
    values[:, WRITE, 1] = payload
    flags[:, WRITE, :] = True
    values[:, RESET, :] = 0
    flags[:, RESET, :] = False
    calls = np.broadcast_to(np.asarray([2, 4, 4]), (len(value), 3)).copy()
    calls[:, WRITE] += ~valid[:, 0]
    return values, flags, calls


def _risk_moment(moment, batch, integer):
    m = np.asarray(moment)
    if m.shape != (batch, 2, 3):
        raise ValueError("risk moment shape")
    limit = 2 * Q if integer else 2.
    if integer and m.dtype.kind not in "iu":
        raise ValueError("integer risk state")
    if not np.isfinite(m).all() or np.any(m < -limit) or np.any(m > limit):
        raise ValueError("finite bounded risk state")
    if np.any(m[:, :, (0, 2)] < 0):
        raise ValueError("nonnegative probability and second moment")
    return m.astype(np.int64 if integer else np.float64)[:, None, :, :]


def risk_scores(moment, value, valid, payload):
    values, flags, calls = action_views(value, valid, payload)
    x, y = values.astype(np.float64) / PAYLOAD_SCALE, flags.astype(np.float64)
    m = _risk_moment(moment, len(value), False)
    loss = y * x * x - 2 * y * x * m[:, :, :, 1] + m[:, :, :, 2]
    loss += y + m[:, :, :, 0] - 2 * y * m[:, :, :, 0]
    return loss.sum(axis=2) / 10. + (COST_Q24 / Q) * calls / 5.


def risk_scores_q24(moment, value, valid, payload):
    values, flags, calls = action_views(value, valid, payload)
    x = values * (Q // PAYLOAD_SCALE)
    x2 = values * values * (Q // (PAYLOAD_SCALE * PAYLOAD_SCALE))
    y = flags.astype(np.int64)
    m = _risk_moment(moment, len(value), True)
    loss = y * x2 - 2 * _toward_zero(y * x * m[:, :, :, 1], Q) + m[:, :, :, 2]
    loss += y * Q + m[:, :, :, 0] - 2 * y * m[:, :, :, 0]
    return _toward_zero(loss.sum(axis=2), 10) + _toward_zero(COST_Q24 * calls, 5)


def risk_error_bound(moment_bound):
    b = np.asarray(moment_bound, dtype=np.float64)
    error = (2 * b[:, :, 1] + b[:, :, 2] + b[:, :, 0]).sum(axis=1) / 10. + 3. / Q
    return np.nextafter(error + 32 * np.finfo(np.float64).eps, np.inf)
