"""Read-only fixed-input observability check for the existing one-block HCSN."""
from dataclasses import dataclass
import hashlib
import json
import math
import numpy as np
from scipy.linalg import expm
from scipy.special import expit
from tools.hcsn.direct_stem_20261227.qualification_reference import channels_scalar

PROFILE = "hcsn-single-block-fixed-input-head-continuation-v1"
MODEL_PROFILE = "input_conditioned_frozen_erlang_v1"
SOURCE_PINS = {
    "tools/hcsn/direct_stem_20261227/upstream/model.py":
        "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    "tools/hcsn/direct_stem_20261227/upstream/config.py":
        "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    "tools/hcsn/direct_stem_20261227/qualification_reference.py":
        "2706550c967e750a0839fed435619afe2f11e21775b026d6b2a623abe0aab0e2",
}
MAX_WIDTH, MAX_HORIZON = 8, 256

def _array(value, shape, name):
    if not isinstance(value, np.ndarray) or value.dtype != np.dtype("float64") or value.shape != shape:
        raise ValueError(name + " requires the declared binary64 ndarray shape")
    if not np.isfinite(value).all() or np.max(np.abs(value), initial=0.) > 16.:
        raise ValueError(name + " exceeds the finite magnitude-16 input profile")
    result = np.array(value, copy=True, order="C")
    result.flags.writeable = False
    return result

def _positive(value, name, ceiling):
    if type(value) is not float or not math.isfinite(value) or not 0. < value <= ceiling:
        raise ValueError(name + " outside the positive bounded binary64 profile")
    return value

def _freeze(value):
    value = np.array(value, dtype=np.float64, copy=True, order="C")
    if not np.isfinite(value).all():
        raise ValueError("nonfinite compiled continuation")
    value.flags.writeable = False
    return value

@dataclass(frozen=True)
class Continuation:
    identity: str
    generator: np.ndarray
    transition: np.ndarray
    feature_map: np.ndarray
    initial_state: np.ndarray
    krylov_keys: np.ndarray

def compile_continuation(fixture, *, edit_site="head", source_pins=None):
    """Compile a single block with fixed inputs, parameters and complete state.

    The initial state precedes token one. Keys include the head intercept.
    The matrix exponential uses the continuous renewal ODE, independently of
    the consumer's triangular affine coefficient formula and scan.
    """
    if (not isinstance(fixture, dict) or edit_site != "head"
            or type(fixture.get("layers")) is not int or fixture["layers"] != 1):
        raise ValueError("only a single block and a downstream head edit are supported")
    if source_pins != SOURCE_PINS:
        raise ValueError("source identity mismatch")
    width = fixture.get("width")
    if type(width) is not int or not 1 <= width <= MAX_WIDTH:
        raise ValueError("width must be an integer from 1 through 8")
    inputs = fixture.get("inputs")
    if (not isinstance(inputs, np.ndarray) or inputs.ndim != 3
            or inputs.shape[0] != 1 or inputs.shape[2] != width
            or not 1 <= inputs.shape[1] <= MAX_HORIZON):
        raise ValueError("bounded [1, horizon, width] inputs required")
    inputs = _array(inputs, inputs.shape, "inputs")
    if not np.array_equal(inputs, np.broadcast_to(inputs[:, :1], inputs.shape)):
        raise ValueError("variable-input continuation is outside this profile")
    x = inputs[0, 0]
    b = _array(fixture.get("initial_boundary"), (1, width), "initial boundary")[0]
    ready = _array(fixture.get("initial_ready"), (1, width), "initial readiness")[0]
    if np.any(b < 0.) or np.any(b > 1.) or np.any(ready < 0.) or np.any(ready > 1.):
        raise ValueError("initial renewal state must be in [0,1]")
    eps = _positive(fixture.get("rms_eps"), "rms_eps", 1.)
    dt_min = _positive(fixture.get("dt_min"), "dt_min", 2.)
    dt_max = _positive(fixture.get("dt_max"), "dt_max", 2.)
    scale = _positive(fixture.get("residual_scale"), "residual_scale", 2.)
    if dt_min > dt_max:
        raise ValueError("reversed duration interval")
    names = {site + suffix for site in ("drive", "time", "gate", "out")
             for suffix in (".weight", ".bias")}
    weights = fixture.get("weights")
    if not isinstance(weights, dict) or set(weights) != names:
        raise ValueError("complete frozen block weights required")
    weights = {name: _array(weights[name], (width, width) if name.endswith("weight")
                           else (width,), name) for name in sorted(names)}
    normalized = x / math.sqrt(float(np.mean(x*x)) + eps)
    pre = {site: weights[site + ".weight"] @ normalized + weights[site + ".bias"]
           for site in ("drive", "time", "gate")}
    if any(np.max(np.abs(value)) > 8. for value in pre.values()):
        raise ValueError("preactivation exceeds the magnitude-8 profile")
    duration = dt_min + (dt_max-dt_min)*expit(pre["time"])
    call, put, hit = np.array([channels_scalar(.825-v) for v in pre["drive"]]).T
    size = 2*width+1
    generator = np.zeros((size, size))
    for i in range(width):
        generator[i, i] = -.75*duration[i]
        generator[i, width+i] = .75*.25*hit[i]*duration[i]
        generator[i, -1] = .75*(3*call[i]+9*put[i])*duration[i]/16
        generator[width+i, width+i] = -(.5+hit[i])*duration[i]
        generator[width+i, -1] = .5*duration[i]
    transition = expm(generator)
    feature_map = np.zeros((width+1, size))
    body = 6*scale*weights["out.weight"]*expit(pre["gate"])[None, :]
    feature_map[:width, :width] = body
    feature_map[:width, -1] = x + scale*weights["out.bias"] - .375*body.sum(axis=1)
    feature_map[-1, -1] = 1.
    initial = np.concatenate((b, ready, [1.]))
    state, keys = initial.copy(), []
    for _ in range(size):
        state = transition @ state
        keys.append(feature_map @ state)
    payload = dict(profile=PROFILE, model_profile=MODEL_PROFILE, sources=source_pins,
                   x=x.tolist(), initial_state=initial.tolist(), width=width,
                   rms_eps=eps, dt_min=dt_min, dt_max=dt_max, residual_scale=scale,
                   weights={name: value.tolist() for name, value in weights.items()})
    identity = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                        allow_nan=False).encode()).hexdigest()
    return Continuation(identity, *map(_freeze, (generator, transition, feature_map,
                                               initial, np.array(keys))))

def rollout(space, horizon):
    if type(horizon) is not int or not 1 <= horizon <= MAX_HORIZON:
        raise ValueError("horizon must be an integer from 1 through 256")
    state, states, keys = space.initial_state.copy(), [], []
    for _ in range(horizon):
        state = space.transition @ state
        states.append(state.copy())
        keys.append(space.feature_map @ state)
    return _freeze(states), _freeze(keys)

def assess_delta(space, delta_weight, delta_bias, *, bound_identity, horizon=256):
    """Check a stored delta without installation or an unbounded numeric claim.

    A production owner must separately bind the real head generation and bytes.
    This research object is not an authorization or tamper-resistance boundary.
    """
    if bound_identity != space.identity:
        raise ValueError("continuation identity mismatch")
    width = space.feature_map.shape[0]-1
    if (not isinstance(delta_weight, np.ndarray) or delta_weight.ndim != 2
            or not 1 <= delta_weight.shape[0] <= 8):
        raise ValueError("one through eight head outputs required")
    delta_weight = _array(delta_weight, (delta_weight.shape[0], width), "delta weight")
    delta_bias = _array(delta_bias, (delta_weight.shape[0],), "delta bias")
    delta = np.column_stack((delta_weight, delta_bias))
    _, keys = rollout(space, horizon)
    closure_error = float(np.max(np.abs(space.krylov_keys @ delta.T)))
    replay_error = float(np.max(np.abs(keys @ delta.T)))
    singular = np.linalg.svd(space.krylov_keys, compute_uv=False)
    threshold = np.finfo(np.float64).eps*max(space.krylov_keys.shape)*max(float(singular[0]), 1.)
    return dict(profile=PROFILE, continuation_identity=space.identity,
                checked_horizon=horizon, closure_rows=len(space.krylov_keys),
                numeric_rank=int(np.count_nonzero(singular > threshold)),
                singular_values=singular.tolist(), rank_threshold=threshold,
                closure_max_abs_shift=closure_error, replay_max_abs_shift=replay_error,
                accepted=bool(max(closure_error, replay_error) <= 2e-5),
                unbounded_float_protection_established=False,
                production_adoption_established=False, quality_improvement_claimed=False)
