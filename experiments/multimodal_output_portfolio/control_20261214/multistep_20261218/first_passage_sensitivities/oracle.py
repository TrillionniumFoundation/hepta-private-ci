"""Independent high-precision value oracle; no production scores or cap code."""
import copy

import mpmath as mp


def mp_inputs(raw):
    return {side: {name: mp.mpf(value) for name, value in block.items()} for side, block in raw.items()}


def integral(raw, active, power=None):
    """Physical-time density and image-pair killed density on y=b-distance.

    Inputs may be complex for the independent complex-step derivative.
    The active cap is explicitly fixed in a real neighborhood. No production
    Params.T, Value.at, standardized support, score or remainder helper is used.
    """
    p, hit, timeout = (raw[name] for name in ("p", "hit", "timeout"))
    T = p["H"] - p["t"] if active == "deadline" else (p["B"] - p["e_B"] - p["k_B"]) / p["c_B"]
    a, sigma = p["b"] - p["x"], p["sigma"]
    variance = sigma * sigma * T

    def value(v, time, state, budget):
        return v["bias"] + v["time_rate"] * time + v["budget_rate"] * budget + v["state_tanh"] * mp.tanh(state / v["state_scale"])

    def payoff_weight(q):
        return q ** power if power is not None else mp.exp(-p["rho"] * q)

    def hit_integrand(u):
        if u == 0:
            return mp.mpf(0)
        density = a / (sigma * mp.sqrt(2 * mp.pi * u**3)) * mp.exp(-(a - p["mu"] * u)**2 / (2 * sigma**2 * u))
        q = -p["c_U"] * u - p["k_U"] + mp.exp(-p["delta"] * u) * value(hit, p["t"] + u, p["r"], p["B"] - p["c_B"] * u - p["k_B"])
        return density * payoff_weight(q)

    def timeout_integrand(distance):
        y = p["b"] - distance
        first = mp.exp(-(y - p["x"])**2 / (2 * variance))
        image = mp.exp(-(y + p["x"] - 2 * p["b"])**2 / (2 * variance))
        density = mp.exp(p["mu"] * (y - p["x"]) / sigma**2 - p["mu"]**2 * T / (2 * sigma**2)) * (first - image) / mp.sqrt(2 * mp.pi * variance)
        q = -p["c_U"] * T + mp.exp(-p["delta"] * T) * value(timeout, p["t"] + T, y, p["B"] - p["c_B"] * T)
        return density * payoff_weight(q)

    return mp.quad(hit_integrand, [0, T / 4, T / 2, T]) + mp.quad(timeout_integrand, [0, 1, 3, 8, mp.inf])


def value(raw, active):
    rho = raw["p"]["rho"]
    return integral(raw, active, power=1) if rho == 0 else -mp.log(integral(raw, active)) / rho


def complex_gradient(raw, active, coordinate, step):
    side, name = coordinate.split(".")
    perturbed = copy.deepcopy(raw)
    perturbed[side][name] += mp.j * step
    return mp.im(value(perturbed, active)) / step


def central_gradient(raw, active, coordinate, step):
    side, name = coordinate.split(".")
    plus, minus = copy.deepcopy(raw), copy.deepcopy(raw)
    plus[side][name] += step
    minus[side][name] -= step
    return (value(plus, active) - value(minus, active)) / (2 * step)
