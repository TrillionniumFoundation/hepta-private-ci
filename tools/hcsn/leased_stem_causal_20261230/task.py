"""Deterministic observed prefixes and independently branched future labels."""
import hashlib
import numpy as np


def transition(duration, omega, damping):
    angle = omega * duration
    c, s = np.cos(angle), np.sin(angle)
    return np.exp(-damping * duration) * np.array([[c, -s], [s, c]])


def episode(protocol, replica, split, index):
    regime = protocol["regimes"]["shift" if split == "test_shift" else "id"]
    rng = np.random.default_rng(np.random.SeedSequence(
        [protocol["entropy"], replica, protocol["split_codes"][split], index]))
    steps, damping = protocol["steps"], protocol["damping"]
    latent = rng.normal(size=2)
    elapsed = rng.choice(regime["elapsed"], size=steps)
    process, noise, future = rng.normal(size=(steps, 2)), rng.normal(size=steps), rng.normal(size=(steps, 2))
    horizon = transition(protocol["horizon"], regime["omega"], damping)
    future_scale = np.sqrt(-np.expm1(-2 * damping * protocol["horizon"]))
    inputs = np.zeros((steps, 32))
    targets, hidden, kalman = np.empty(steps), np.empty(steps), np.empty(steps)
    mean, covariance = np.zeros(2), np.eye(2)
    for t, dt in enumerate(elapsed):
        f = transition(dt, regime["omega"], damping)
        q = -np.expm1(-2 * damping * dt)
        latent = f @ latent + np.sqrt(q) * process[t]
        y = latent[0] + regime["observation_sigma"] * noise[t]
        inputs[t, 1:4] = np.tanh(y / 2), dt / 2 - 1, 1
        if abs(inputs[t, 1]) >= 1:
            raise ArithmeticError("encoded observation is not invertible; no episode replacement")
        decoded = 2 * np.arctanh(inputs[t, 1])
        mean, covariance = f @ mean, f @ covariance @ f.T + q * np.eye(2)
        variance = regime["observation_sigma"] ** 2
        gain = covariance[:, 0] / (covariance[0, 0] + variance)
        mean = mean + gain * (decoded - mean[0])
        correction = np.eye(2) - np.outer(gain, [1., 0.])
        covariance = correction @ covariance @ correction.T + variance * np.outer(gain, gain)
        targets[t] = (horizon @ latent + future_scale * future[t])[0]
        hidden[t], kalman[t] = (horizon @ latent)[0], (horizon @ mean)[0]
    return dict(inputs=inputs, elapsed=elapsed, targets=targets,
                hidden_mean=hidden, kalman_mean=kalman,
                input_sha256=hashlib.sha256(inputs.tobytes() + elapsed.tobytes()).hexdigest())


def readout_rows(weights, penalty):
    rows = np.zeros((3, 71), dtype=np.float32)
    rows[0], rows[2] = 2 * weights, -2 * weights
    rows[[0, 2], -1] -= np.float32(1 + penalty)
    return rows


def losses(prediction, action, targets, penalty):
    mse = (prediction - targets) ** 2
    cost = (targets + action) ** 2 + penalty * action ** 2
    candidates = np.array([-1, 0, 1])
    hindsight = np.min((targets[:, None] + candidates) ** 2 + penalty * candidates ** 2, axis=1)
    return mse, cost, cost - hindsight
