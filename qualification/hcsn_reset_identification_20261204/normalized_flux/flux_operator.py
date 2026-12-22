"""Fixed positive-kernel stationary regenerative channels, with analytic VJP."""
import importlib.util
from pathlib import Path
import time

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.integrate import solve_ivp
from scipy.special import logsumexp


HERE = Path(__file__).resolve().parent
TOP = 1.3
DIFFUSION = .004
REFRACTORY = .05
REFERENCE_INPUT = .48


def build_kernel(nodes):
    """Build a fixed positive quadrature; this does not train any parameters."""
    started = time.perf_counter()
    spec = importlib.util.spec_from_file_location("flux_bridge", HERE.parent / "hx_reset_bridge/study.py")
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    cell, contract_error = bridge.smooth_contract(.6, premium=.08)

    def force(x, unused):
        equity, loss = bridge.prices(cell, float(x))
        return [float(x + .1*equity + .6*loss*loss/(loss*loss+.03**2))]

    potential = solve_ivp(force, (0., TOP), [0.], method="DOP853", rtol=1e-12,
                          atol=1e-13, dense_output=True)
    if not potential.success:
        raise ArithmeticError(potential.message)
    points, weights = leggauss(nodes)
    breaks = sorted({0., TOP, *[float(TOP-r) for r in bridge.SUPPORT]})
    lag = np.concatenate([(b-a)*(points+1)/2+a for a, b in zip(breaks[:-1], breaks[1:])])
    lag_weights = np.concatenate([(b-a)*weights/2 for a, b in zip(breaks[:-1], breaks[1:])])
    inner_logs, inner_features = [], []
    minimum_equity, clipped_count = float("inf"), 0
    for reset, probability in zip(bridge.SUPPORT, bridge.TRUTH):
        upper = np.minimum(reset, TOP-lag)
        x = upper[:, None]*(points[None, :]+1)/2
        y = x+lag[:, None]
        difference = potential.sol(y.ravel())[0].reshape(y.shape)-potential.sol(x.ravel())[0].reshape(x.shape)
        logs = (np.log(probability)+np.log(upper[:, None]/2)
                + np.log(weights[None, :])-difference/DIFFUSION)
        price = np.array([bridge.prices(cell, float(t)) for t in y.ravel()]).reshape(*y.shape, 2)
        minimum_equity = min(minimum_equity, float(price[:, :, 0].min()))
        if minimum_equity < -1e-10:
            raise ArithmeticError("Equity positivity exceeded declared rounding tolerance")
        clipped_count += int(np.count_nonzero(price[:, :, 0] < 0))
        equity = np.maximum(price[:, :, 0], 0.)
        loss = price[:, :, 1]
        bounded = np.stack([equity/(1+equity), loss*loss/(loss*loss+.03**2)], axis=-1)
        inner_logs.append(logs)
        inner_features.append(bounded)
    inner_logs = np.concatenate(inner_logs, axis=1)
    inner_features = np.concatenate(inner_features, axis=1)
    log_mass = logsumexp(inner_logs, axis=1)
    conditional = np.exp(inner_logs-log_mass[:, None])
    reward = np.sum(conditional[:, :, None]*inner_features, axis=1)
    log_weights = np.r_[np.log(REFRACTORY), log_mass+np.log(lag_weights/DIFFUSION)+REFERENCE_INPUT*lag/DIFFUSION]
    slopes = np.r_[0., lag/TOP]
    features = np.vstack([[1., 0., 0.], np.column_stack([np.zeros(len(lag)), reward])])
    return {"log_weights": log_weights, "slopes": slopes, "features": features}, {
        "nodes_per_interval": nodes, "atom_count": len(slopes),
        "minimum_equity_before_rounding_clip": minimum_equity,
        "equity_rounding_clip_count": clipped_count, "contract_error": contract_error,
        "maximum_feature": float(features.max()), "minimum_feature": float(features.min()),
        "potential_function_evaluations": potential.nfev,
        "build_wall_seconds": time.perf_counter()-started}


def numpy_forward(kernel, excitation):
    """Return three stationary channels and derivatives in dimensionless u."""
    u = np.asarray(excitation, dtype=np.float64)
    logits = kernel["log_weights"][None, :]-u.reshape(-1, 1)*kernel["slopes"][None, :]
    probabilities = np.exp(logits-logsumexp(logits, axis=1, keepdims=True))
    value = probabilities@kernel["features"]
    mean_slope = probabilities@kernel["slopes"]
    mixed = probabilities@(kernel["features"]*kernel["slopes"][:, None])
    derivative = -(mixed-value*mean_slope[:, None])
    shape = u.shape+(3,)
    return value.reshape(shape), derivative.reshape(shape)
