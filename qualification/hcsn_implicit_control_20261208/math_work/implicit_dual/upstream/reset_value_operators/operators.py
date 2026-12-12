"""O(N) dual reset prices with the exact pinned finite-law event clock."""

import hashlib
import importlib.util
from pathlib import Path

import numpy as np
from scipy.linalg import solve_banded


SOURCE = Path(__file__).resolve().parents[1] / "varpro_pilot" / "source"
PINS = {"model.py": "b647e64307c545197bc5ce32c0d48fce6e2df900aacb5b7f23e296a1a3b0c353",
        "geometry.npz": "ef269b1af65d381b9471a59d25712c07478d3bc70ab553ef46c34c8fbe0af1a7"}
for name, expected in PINS.items():
    if hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() != expected:
        raise RuntimeError("Pinned finite-law source changed: " + name)
spec = importlib.util.spec_from_file_location("priced_reset_source", SOURCE / "model.py")
BASE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BASE)


def resolvent(up, down, discount, rhs):
    """Backward killed-generator solve (discount I-Q) value = rhs."""
    band = np.zeros((3, len(up)))
    band[0, 1:] = -up[:-1]
    band[1] = discount + up + down
    band[2, :-1] = -down[1:]
    return solve_banded((1, 1), band, rhs, check_finite=True)


def generator_action(up, down, field):
    out = -(up + down) * field
    out[:-1] += up[:-1] * field[1:]
    out[1:] += down[1:] * field[:-1]
    return out


def price(control, discount, dt=.025):
    if not np.isfinite([control, discount, dt]).all() or discount <= 0:
        raise ValueError("Finite control and positive finite discount required")
    network = BASE.Network("moving_boundary", dt, SOURCE / "geometry.npz")
    up, down, du, dd = network.rates(np.asarray(control, dtype=float))
    if (not all(np.isfinite(v).all() for v in (up, down, du, dd))
            or np.any(up[:-1] <= 0) or up[-1] != 0 or np.any(down <= 0)):
        raise ArithmeticError("Rates leave the positive representable generator domain")
    reset, reward = network.geo["reset"], network.geo["reward"][:, 0]
    if np.any(reset < 0) or not np.isclose(reset.sum(), 1, atol=1e-14, rtol=0):
        raise ValueError("Invalid reset law")
    z = float(np.exp(-discount * dt))
    effective_discount = float(-np.expm1(-discount * dt) / dt)
    exit_rate, exit_derivative = np.zeros(len(up)), np.zeros(len(up))
    exit_rate[0], exit_derivative[0] = down[0], dd[0]
    f = resolvent(up, down, effective_discount, exit_rate)
    g = resolvent(up, down, effective_discount, reward)
    df = resolvent(up, down, effective_discount, generator_action(du, dd, f) + exit_derivative)
    dg = resolvent(up, down, effective_discount, generator_action(du, dd, g))
    hit, hit_u = z * f, z * df
    single_reward, single_reward_u = dt * reward + z * g, z * dg
    wait_discount = z ** network.age
    cycle = wait_discount * (reset @ hit)
    cycle_u = wait_discount * (reset @ hit_u)
    denominator = 1 - cycle
    if not np.isfinite(denominator) or denominator <= 64 * np.finfo(float).eps:
        raise ArithmeticError("Renewal denominator is not numerically separated from zero")
    event = hit / denominator
    event_u = hit_u / denominator + hit * cycle_u / denominator ** 2
    tail = wait_discount * (reset @ single_reward)
    tail_u = wait_discount * (reset @ single_reward_u)
    call = single_reward + hit * tail / denominator
    call_u = single_reward_u + (hit_u * tail + hit * tail_u) / denominator + hit * tail * cycle_u / denominator ** 2
    age_factor = z ** np.arange(1, network.age + 1)
    full_call = np.r_[call, age_factor * (reset @ call)]
    full_event = np.r_[event, age_factor * (reset @ event)]
    full_call_u = np.r_[call_u, age_factor * (reset @ call_u)]
    full_event_u = np.r_[event_u, age_factor * (reset @ event_u)]
    mean_hit = resolvent(up, down, 0., np.ones(len(up)))
    mean_hit_u = resolvent(up, down, 0., generator_action(du, dd, mean_hit))
    mean_reset_hit = float(reset @ mean_hit)
    cycle_time = mean_reset_hit + (network.age + 1) * dt
    rate = 1 / cycle_time
    result = {"call": full_call, "event": full_event, "call_control_derivative": full_call_u,
              "event_control_derivative": full_event_u, "discounted_first_hit": hit,
              "mean_continuous_reset_hit": mean_reset_hit, "cycle_time": cycle_time,
              "stationary_event_rate": rate, "stationary_rate_control_derivative": -rate ** 2 * float(reset @ mean_hit_u),
              "renewal_denominator": denominator, "effective_discount": effective_discount,
              "queue_bins": network.age, "step_discount": z,
              "up": up, "down": down, "up_control_derivative": du, "down_control_derivative": dd,
              "reset": reset, "reward": reward}
    if not all(np.isfinite(v).all() for v in result.values()):
        raise ArithmeticError("Nonfinite reset prices")
    if min(full_call.min(), full_event.min()) < -1e-12:
        raise ArithmeticError("Nonnegative reward produced a negative value")
    return result
