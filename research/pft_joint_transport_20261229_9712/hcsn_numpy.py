"""F64 research port of the repository's input-conditioned renewal HCSN.

The original Torch implementation is tools/hcsn/direct_stem_20261227/upstream.
This port exposes hidden features; it is not a replacement runtime backend.
"""

import numpy as np
from scipy.special import expit


def channels(distance):
    y = np.maximum(distance, 0.)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = gap**2*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
    call += (640/3711)*(y*np.exp(-4*y)-gap)
    put = (1+3*y)*np.exp(-3*y)
    hit = np.where(distance >= 0, (.625+.5*y)*np.exp(-2*y),
                   1-.375*np.exp(2*np.minimum(distance, 0.)))
    return tuple(np.clip(v, 0., 1.) for v in (call, put, hit))


def block(inputs, weights, *, layers=2, initial_boundary=.5, initial_ready=.5):
    norm = inputs/np.sqrt(np.mean(inputs**2, axis=-1, keepdims=True)+1e-6)
    pre = {name: norm @ weights[name+".weight"].T+weights[name+".bias"]
           for name in ("drive", "time", "gate")}
    dt = .05+.95*expit(pre["time"])
    call, put, hit = channels(.825-pre["drive"])
    lam = .5+hit
    equilibrium = .5/lam
    steady = (3*call+9*put+4*equilibrium*hit)/16
    db, da = np.exp(-.75*dt), np.exp(-lam*dt)
    gap = (lam-.75)*dt
    near = np.abs(gap) < 1e-4
    safe = np.where(near, 1., np.abs(gap))
    tail = np.where(gap >= 0, db, da)*(-np.expm1(-np.abs(gap))/safe)
    small = np.where(near, gap, 0.)
    series = db*(1+small*(-.5+small*(1/6-small/24)))
    integral = dt*np.where(near, series, tail)
    g = .75*.25*hit*integral
    rb = -np.expm1(-.75*dt)*steady-g*equilibrium
    ra = -np.expm1(-lam*dt)*equilibrium
    b = np.broadcast_to(initial_boundary, inputs[:, 0].shape).copy()
    a = np.broadcast_to(initial_ready, inputs[:, 0].shape).copy()
    boundaries, ready = [], []
    for t in range(inputs.shape[1]):
        b, a = db[:, t]*b+g[:, t]*a+rb[:, t], da[:, t]*a+ra[:, t]
        boundaries.append(b)
        ready.append(a)
    boundaries, ready = np.stack(boundaries, 1), np.stack(ready, 1)
    mix = 6*(boundaries-.375)*expit(pre["gate"])
    output = inputs+layers**-.5*(mix @ weights["out.weight"].T+weights["out.bias"])
    return {"hidden": output, "boundary": boundaries, "ready": ready}


def make_parameters(seed, width=32, layers=2):
    rng = np.random.default_rng(seed)
    result = {"input_projection.weight": rng.normal(size=(width, 8))/np.sqrt(8),
              "input_projection.bias": .05*rng.normal(size=width)}
    for layer in range(layers):
        for name in ("drive", "time", "gate", "out"):
            prefix = f"blocks.{layer}.{name}"
            result[prefix+".weight"] = rng.normal(size=(width, width))/np.sqrt(width)
            result[prefix+".bias"] = .05*rng.normal(size=width)
    return result


def perturb(parameters, seed, layers=2):
    rng = np.random.default_rng(seed+100000)
    result = {name: value.copy() for name, value in parameters.items()}
    width = result["input_projection.weight"].shape[0]
    for layer in range(layers):
        result[f"blocks.{layer}.drive.weight"] += .35*rng.normal(size=(width, width))/np.sqrt(width)
        result[f"blocks.{layer}.drive.bias"] += .1*np.sin(np.arange(width))
    return result


def hidden(inputs, parameters, layers=2):
    h = inputs @ parameters["input_projection.weight"].T+parameters["input_projection.bias"]
    for layer in range(layers):
        prefix = f"blocks.{layer}."
        weights = {name.removeprefix(prefix): v for name, v in parameters.items()
                   if name.startswith(prefix)}
        h = block(h, weights, layers=layers)["hidden"]
    return h


def features(inputs, parameters, layers=2):
    h = hidden(inputs, parameters, layers).mean(axis=1)
    return np.column_stack((h, np.ones(len(h))))
