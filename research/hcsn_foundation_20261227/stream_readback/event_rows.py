"""CPU direct-stem functional reference. Keep only one linear map at a time."""
import numpy as np


def require(ok, label):
    if not ok:
        raise ValueError(label)


def _sigmoid(x):
    t = np.exp(-np.abs(x))
    return np.where(x >= 0, 1 / (1 + t), t / (1 + t))


def step(drive, time, b, ready, dt_min, dt_max):
    duration = dt_min + (dt_max - dt_min) * _sigmoid(time)
    x = .825 - drive
    y = np.maximum(x, 0)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = gap*gap*((469/2474)*(2+z) + (2944/11133)*(3+2*z+z*z))
    call += (640/3711)*(y*z*z*z*z-gap)
    put = (1+3*y)*np.exp(-3*y)
    hit = np.where(x >= 0, (.625+.5*y)*z*z, 1-.375*np.exp(2*np.minimum(x, 0)))
    hit = np.clip(hit, 0, 1)
    rate = .5 + hit
    eq = .5/rate
    steady = (3*np.clip(call, 0, 1) + 9*np.clip(put, 0, 1) + 4*eq*hit)/16
    diff = (rate-.75)*duration
    ratio = np.ones_like(diff)
    np.divide(-np.expm1(-diff), diff, out=ratio, where=diff != 0)
    db = np.exp(-.75*duration)
    coupling = (.75/4) * hit * duration * db * ratio
    b = db*b + (-np.expm1(-.75*duration))*steady + coupling*(ready-eq)
    ready = ready + (-np.expm1(-rate*duration))*(eq-ready)
    return b, ready


def forward(config, read, inputs, initial=None, *, transition=step):
    """Evaluate frozen F32 weights via a single-pass, shape-checked tensor supplier.

    The supplier has to verify its own immutable input and version before use.
    Inputs, states and outputs are local numeric arrays. This function neither
    decides a version nor authenticates a caller.
    """
    width, layers = config.width, config.layers
    require(config.bias and inputs.dtype == np.float32 and inputs.ndim == 3,
            "input type or preset")
    batch, steps, features = inputs.shape
    require(features == config.input_dim and batch > 0 and steps > 0 and
            np.isfinite(inputs).all() and np.max(np.abs(inputs)) <= 1, "input domain")
    state = np.empty((layers, 2, batch, width), np.float32)
    if initial is not None:
        require(initial.shape == state.shape and initial.dtype == np.float32 and
                np.isfinite(initial).all() and initial.min() >= 0 and initial.max() <= 1,
                "initial state")

    def linear(x, name, out):
        w = read(name+'.weight', (out, x.shape[-1]))
        bias = read(name+'.bias', (out,))
        require(w.dtype == bias.dtype == np.float32 and
                w.shape == (out, x.shape[-1]) and bias.shape == (out,), "projection")
        return (x.reshape(-1, x.shape[-1]) @ w.T + bias).reshape(batch, steps, out)

    x = linear(inputs, 'input_projection', width)
    for layer in range(layers):
        prefix = f'blocks.{layer}.'
        norm = x / np.sqrt(np.mean(x*x, axis=-1, keepdims=True) + config.rms_eps)
        drive = linear(norm, prefix+'drive', width)
        time = linear(norm, prefix+'time', width)
        gate = _sigmoid(linear(norm, prefix+'gate', width))
        if initial is None:
            b = np.full((batch, width), config.initial_boundary, np.float32)
            ready = np.full_like(b, config.initial_ready)
        else:
            b, ready = initial[layer]
        mix = np.empty_like(x)
        for t in range(steps):
            b, ready = transition(drive[:, t], time[:, t], b, ready, config.dt_min, config.dt_max)
            mix[:, t] = 6*(b-.375)*gate[:, t]
        state[layer, 0], state[layer, 1] = b, ready
        x = x + config.effective_residual_scale * linear(mix, prefix+'out', width)
    outputs = {'hidden': x, 'state': state}
    for key, spec in config.heads.items():
        outputs['head.'+key] = linear(x, 'heads.'+key, spec['dim'])
    require(all(v.dtype == np.float32 and np.isfinite(v).all() for v in outputs.values()),
            "nonfinite output or wrong precision")
    require(state.min() >= 0 and state.max() <= 1, "state domain")
    return outputs
