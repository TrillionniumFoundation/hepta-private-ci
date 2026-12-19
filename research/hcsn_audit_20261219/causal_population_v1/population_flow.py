"""Finite margin-grid probability flow with a deterministic refractory queue.

Node zero absorbs; the upper endpoint uses a Neumann-ghost diffusion rate.
Event e[n] is timestamped t[n+1]. Released queue mass enters p[n+1] and
cannot flow again in that same step. No continuum convergence is assumed.
V2 computes scaled rate derivatives in log space and rejects zero D underflow.
"""
import math
import numpy as np


class DomainError(ValueError):
    pass


def _finite(*values):
    if not all(np.isfinite(v).all() for v in values):
        raise DomainError("Nonfinite derived quantity")


def _vector(value, size, name, nonnegative=False):
    a = np.asarray(value, dtype=np.float64)
    if a.shape != (size,) or not np.isfinite(a).all():
        raise DomainError(name + " has invalid shape or values")
    if nonnegative and np.any(a < 0):
        raise DomainError(name + " must be nonnegative")
    return a


def checked(config):
    p = dict(config)
    for name in ("nodes", "queue_length"):
        value = p[name]
        if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)):
            raise DomainError("Invalid " + name)
        if not math.isfinite(value) or int(value) != value or int(value) < (2 if name == "nodes" else 1):
            raise DomainError("Invalid " + name)
        p[name] = int(value)
    names = ("spacing", "step", "diffusion", "minimum_speed", "maximum_speed",
             "feature_decay", "feature_gain", "weight_call", "weight_risk")
    for name in names:
        p[name] = float(p[name])
    if not all(math.isfinite(p[name]) for name in names):
        raise DomainError("Model parameters must be finite")
    if min(p[name] for name in names[:7]) <= 0:
        raise DomainError("Grid, noise, speed, and feature scales must be positive")
    if p["maximum_speed"] < p["minimum_speed"] or min(p["weight_call"], p["weight_risk"]) < 0:
        raise DomainError("Invalid speed interval or channel weights")
    h = p["spacing"]
    variance = p["diffusion"] * p["diffusion"]
    spacing_squared = h * h
    if not math.isfinite(variance) or variance <= 0 or not math.isfinite(spacing_squared) or spacing_squared <= 0:
        raise DomainError("Squared grid and diffusion scales must be finite and positive")
    p["diffusion_coefficient"] = variance / 2
    if p["diffusion_coefficient"] <= 0:
        raise DomainError("Diffusion coefficient underflowed to zero")
    p["uniform_exit_bound"] = variance / spacing_squared + p["maximum_speed"] / h
    p["cfl_load"] = p["step"] * p["uniform_exit_bound"]
    _finite(p["diffusion_coefficient"], p["uniform_exit_bound"], p["cfl_load"])
    if p["cfl_load"] > 1:
        raise DomainError("Explicit step violates the declared positivity bound")
    p["reset_distribution"] = _vector(p["reset_distribution"], p["nodes"], "reset", True).copy()
    if abs(float(p["reset_distribution"].sum()) - 1) > 1e-12:
        raise DomainError("Reset distribution must sum to one")
    return p


def features(config):
    p = config
    s = p["spacing"] * np.arange(1, p["nodes"] + 1, dtype=np.float64)
    z = p["feature_decay"] * s
    _finite(s, z)
    F = np.expm1(-z) + z
    small = z < 1e-3
    if np.any(small):
        y = z[small]
        polynomial = np.zeros_like(y)
        for k in range(12, 1, -1):
            polynomial = polynomial * y + ((-1.0) ** k) / math.factorial(k)
        F[small] = y * y * polynomial
    C = p["feature_gain"] / p["feature_decay"] * F
    P = (1 + z) * np.exp(-z)
    _finite(C, P)
    return {"grid": s, "call": C, "risk": P}


def coefficients(config, input_value, feature_values):
    p = config
    value = float(input_value)
    if not math.isfinite(value):
        raise DomainError("Input must be finite")
    C = _vector(feature_values["call"],p["nodes"],"Call feature",True)
    P = _vector(feature_values["risk"],p["nodes"],"risk feature",True)
    argument = value + p["weight_risk"] * P - p["weight_call"] * C
    _finite(argument)
    logistic = np.empty_like(argument)
    positive = argument >= 0
    logistic[positive] = 1 / (1 + np.exp(-argument[positive]))
    exponential = np.exp(argument[~positive])
    logistic[~positive] = exponential / (1 + exponential)
    width = p["maximum_speed"] - p["minimum_speed"]
    speed = p["minimum_speed"] + width * logistic
    h = p["spacing"]
    base = p["diffusion_coefficient"] / h ** 2
    down = base + speed / h
    up = np.full(p["nodes"], base)
    # Neumann ghost at the endpoint node: f(L+h)=f(L-h).
    down[-1] += base
    up[-1] = 0
    # Differentiate the real-valued finite rate model without subtracting
    # a saturated sigmoid from one or underflowing an unscaled derivative.
    log_slope = -np.abs(argument) - 2*np.log1p(np.exp(-np.abs(argument)))
    ddown_input = np.zeros_like(argument)
    ddown_weights = np.zeros((p["nodes"],2))
    if width > 0:
        log_base = math.log(width) - math.log(h) + log_slope
        with np.errstate(over="ignore", under="ignore", invalid="raise"):
            ddown_input = np.exp(log_base)
            for j, feature in enumerate((C,P)):
                positive_feature = feature > 0
                ddown_weights[positive_feature,j] = np.exp(
                    log_base[positive_feature] + np.log(feature[positive_feature]))
        ddown_weights[:,0] *= -1
    _finite(speed, down, up, ddown_weights, ddown_input)
    if np.any(down < 0) or np.any(up < 0) or np.any(p["step"] * (down + up) > 1 + 8*np.finfo(float).eps):
        raise DomainError("Computed transition rates violate positivity")
    return {"speed": speed, "down": down, "up": up, "logistic": logistic,
            "argument":argument,"log_logistic_derivative":log_slope,
            "down_weight_jacobian": ddown_weights, "down_input_derivative": ddown_input}


def generator(down, up):
    """Column generator on active nodes; missing column mass is absorption."""
    down = np.asarray(down, dtype=np.float64)
    up = np.asarray(up, dtype=np.float64)
    if down.ndim != 1 or down.size < 2 or up.shape != down.shape:
        raise DomainError("Rate shapes are invalid")
    _finite(down, up)
    if np.any(down < 0) or np.any(up < 0) or up[-1] != 0:
        raise DomainError("Rates must be nonnegative with zero outward top rate")
    Q = np.diag(-(down + up))
    Q[np.arange(down.size-1), np.arange(1, down.size)] = down[1:]
    Q[np.arange(1, down.size), np.arange(down.size-1)] = up[:-1]
    return Q


def step(config, active, queue, rates):
    p = config
    active = _vector(active, p["nodes"], "active", True)
    queue = _vector(queue, p["queue_length"], "queue", True)
    down, up, dt = rates["down"], rates["up"], p["step"]
    next_active = (1 - dt*(down+up)) * active
    next_active[:-1] += dt * down[1:] * active[1:]
    next_active[1:] += dt * up[:-1] * active[:-1]
    released = float(queue[0])
    next_active += p["reset_distribution"] * released
    event = float(dt * down[0] * active[0])
    next_queue = np.concatenate((queue[1:], [event]))
    _finite(next_active, next_queue, event)
    if np.any(next_active < 0) or np.any(next_queue < 0):
        raise DomainError("Negative state; no clipping or renormalization is applied")
    return next_active, next_queue, event, released


def forward(config, inputs, initial_active, initial_queue):
    p = checked(config)
    inputs = np.asarray(inputs, dtype=np.float64)
    if inputs.ndim != 1 or inputs.size == 0 or not np.isfinite(inputs).all():
        raise DomainError("Inputs must be a nonempty finite vector")
    n = inputs.size
    feature_values = features(p)
    active = np.empty((n+1, p["nodes"]))
    queue = np.empty((n+1, p["queue_length"]))
    active[0] = _vector(initial_active, p["nodes"], "initial active", True)
    queue[0] = _vector(initial_queue, p["queue_length"], "initial queue", True)
    down, up, speed, logistic = [np.empty((n,p["nodes"])) for _ in range(4)]
    dweights = np.empty((n,p["nodes"],2))
    dinputs = np.empty((n,p["nodes"]))
    events, releases = np.empty(n), np.empty(n)
    for k, value in enumerate(inputs):
        rates = coefficients(p, value, feature_values)
        active[k+1], queue[k+1], events[k], releases[k] = step(p,active[k],queue[k],rates)
        down[k], up[k], speed[k], logistic[k] = [rates[key] for key in ("down","up","speed","logistic")]
        dweights[k] = rates["down_weight_jacobian"]
        dinputs[k] = rates["down_input_derivative"]
    masses = active.sum(axis=1) + queue.sum(axis=1)
    return {"config":p,"inputs":inputs.copy(),"features":feature_values,
            "active":active,"queue":queue,"events":events,"releases":releases,
            "down":down,"up":up,"speed":speed,"logistic":logistic,
            "down_weight_jacobian":dweights,"down_input_derivative":dinputs,
            "mass":masses,"mass_change":masses-masses[0],
            "state_times":p["step"]*np.arange(n+1),
            "event_times":p["step"]*np.arange(1,n+1)}


def reverse(trace, terminal_active_bar, terminal_queue_bar, event_bar):
    """Exact reverse mode of the finite map, including queue and input signals."""
    p = trace["config"]
    n = trace["inputs"].size
    active_bar = np.empty_like(trace["active"])
    queue_bar = np.empty_like(trace["queue"])
    active_bar[-1] = _vector(terminal_active_bar,p["nodes"],"terminal active adjoint")
    queue_bar[-1] = _vector(terminal_queue_bar,p["queue_length"],"terminal queue adjoint")
    event_bar = _vector(event_bar,n,"event adjoint")
    weights_bar = np.zeros(2)
    input_bar = np.empty(n)
    down_bar = np.empty_like(trace["down"])
    dt = p["step"]
    for k in range(n-1,-1,-1):
        b, qbar = active_bar[k+1], queue_bar[k+1]
        down, up = trace["down"][k], trace["up"][k]
        absorption_bar = qbar[-1] + event_bar[k]
        left_bar = np.concatenate(([absorption_bar],b[:-1]))
        down_bar[k] = dt * trace["active"][k] * (left_bar-b)
        weights_bar += down_bar[k] @ trace["down_weight_jacobian"][k]
        input_bar[k] = down_bar[k] @ trace["down_input_derivative"][k]
        previous = (1-dt*(down+up))*b
        previous += dt*down*left_bar
        previous[:-1] += dt*up[:-1]*b[1:]
        active_bar[k] = previous
        queue_bar[k,0] = p["reset_distribution"] @ b
        queue_bar[k,1:] = qbar[:-1]
    _finite(active_bar,queue_bar,weights_bar,input_bar,down_bar)
    return {"weight_gradient":weights_bar,"input_gradient":input_bar,
            "active_adjoint":active_bar,"queue_adjoint":queue_bar,
            "down_rate_adjoint":down_bar,
            "initial_active_gradient":active_bar[0],"initial_queue_gradient":queue_bar[0]}
