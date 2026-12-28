"""Independent CPU reference and frozen inputs for direct-event qualification.

No model, compiler, artifact writer or Torch is imported. The renewal ODE is
integrated with classical RK4 instead of the consumer's triangular affine scan.
All numeric ports are dimensionless.
"""
import math
import numpy as np


def frozen_inputs_v1(input_dim):
    if isinstance(input_dim, bool) or not isinstance(input_dim, int) or input_dim < 1:
        raise ValueError("positive integer input dimension required")
    features = np.arange(input_dim, dtype=np.float64)
    result = np.zeros((4, 6, input_dim), dtype=np.float64)
    channel_ramp = 2*(features % 7)/6-1
    amplitudes = .25+.5*features/max(1, input_dim-1)
    for step in range(6):
        result[0, step] = (step/5)*channel_ramp
        result[1, step] = np.where((features+step) % 2 == 0, 1., -1.)*amplitudes
    result[2, 1] = np.where(features % 3 == 0, 1., 0.)
    result[2, 4] = np.where(features % 3 == 1, -1., 0.)
    result[3] = np.random.Generator(np.random.PCG64(62027139)).uniform(
        -.9, .9, size=(6, input_dim))
    return result.astype(np.float32)


def channels_scalar(distance):
    """Independent scalar channels with explicit rational constants."""
    distance = float(distance)
    if not math.isfinite(distance):
        raise ValueError("finite scalar distance required")
    y = max(0., distance)
    z = math.exp(-y)
    gap = -math.expm1(-y)
    call = gap*gap*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
    call += (640/3711)*(y*math.exp(-4*y)-gap)
    put = (1+3*y)*math.exp(-3*y)
    hit = ((.625+.5*y)*math.exp(-2*y) if distance >= 0
           else 1-.375*math.exp(2*distance))
    return min(1., max(0., call)), min(1., max(0., put)), min(1., max(0., hit))


def integrate_rates_scalar(call, put, hit, duration, boundary, ready, substeps=512):
    """Integrate b, a, cumulative events using a separate expanded ODE."""
    if not all(math.isfinite(float(v)) for v in (call, put, hit, duration, boundary, ready)):
        raise ValueError("finite ODE inputs required")
    if not (0 <= call <= 1 and 0 <= put <= 1 and 0 <= hit <= 1):
        raise ValueError("channel range")
    if duration <= 0 or substeps < 1:
        raise ValueError("positive duration/substeps required")
    dt = duration/substeps
    b, a, events = float(boundary), float(ready), 0.

    def slope(bb, aa):
        return (.75*((3*call+9*put+4*aa*hit)/16-bb),
                .5*(1-aa)-aa*hit, aa*hit)

    for _ in range(substeps):
        k1 = slope(b, a)
        k2 = slope(b+dt*k1[0]/2, a+dt*k1[1]/2)
        k3 = slope(b+dt*k2[0]/2, a+dt*k2[1]/2)
        k4 = slope(b+dt*k3[0], a+dt*k3[1])
        b += dt*(k1[0]+2*k2[0]+2*k3[0]+k4[0])/6
        a += dt*(k1[1]+2*k2[1]+2*k3[1]+k4[1])/6
        events += dt*(k1[2]+2*k2[2]+2*k3[2]+k4[2])/6
    return b, a, events


def small_block_fixture_v1():
    """Independent small dense fixture; never calls the weight compiler."""
    width = 5
    row = np.arange(1, width+1, dtype=np.float64)[:, None]
    col = np.arange(1, width+1, dtype=np.float64)[None, :]
    weights = {}
    for site, factor, offset in (("drive", .12, 0.), ("time", .08, .3),
                                 ("gate", .11, .6), ("out", .09, .9)):
        weights[site+".weight"] = factor*np.cos(row*(col+offset))
        weights[site+".bias"] = np.linspace(-.07, .09, width)+offset/20
    inputs = np.asarray([[0., .2, -.4, .6, -.8], [.9, -.1, .3, -.5, .7],
                         [-.3, .4, -.2, .8, -.6], [.1, -.8, .7, -.2, .5]],
                        dtype=np.float64)[None]
    return dict(width=width, layers=2, rms_eps=1e-6, dt_min=.05, dt_max=1.,
                residual_scale=2**-.5, weights=weights, inputs=inputs,
                initial_boundary=np.asarray([[.2, .4, .6, .8, .5]]),
                initial_ready=np.asarray([[.9, .7, .5, .3, .1]]))


def block_reference(fixture, substeps=512):
    inputs = np.asarray(fixture["inputs"], dtype=np.float64)
    weights = fixture["weights"]
    b = np.asarray(fixture["initial_boundary"], dtype=np.float64).copy()
    a = np.asarray(fixture["initial_ready"], dtype=np.float64).copy()
    shape = inputs.shape
    outputs = np.empty(shape)
    bs, ready, events = (np.empty(shape) for _ in range(3))
    for batch in range(shape[0]):
        for step in range(shape[1]):
            x = inputs[batch, step]
            rms = math.sqrt(math.fsum(float(v*v) for v in x)/len(x)+fixture["rms_eps"])
            norm = x/rms
            pre = {site: weights[site+".weight"] @ norm+weights[site+".bias"]
                   for site in ("drive", "time", "gate")}
            mix = np.empty(shape[-1])
            for channel in range(shape[-1]):
                call, put, hit = channels_scalar(.825-pre["drive"][channel])
                duration = fixture["dt_min"]+(fixture["dt_max"]-fixture["dt_min"])/(
                    1+math.exp(-pre["time"][channel]))
                b[batch, channel], a[batch, channel], count = integrate_rates_scalar(
                    call, put, hit, duration, b[batch, channel], a[batch, channel], substeps)
                mix[channel] = 6*(b[batch, channel]-.375)/(1+math.exp(-pre["gate"][channel]))
                events[batch, step, channel] = count
            bs[batch, step], ready[batch, step] = b[batch], a[batch]
            outputs[batch, step] = x+fixture["residual_scale"]*(
                weights["out.weight"] @ mix+weights["out.bias"])
    return dict(hidden=outputs, boundary=bs, ready=ready, events=events)


def protected_head_candidate(weight, bias, old_keys, new_key, requested_delta=.03125):
    """CPU FP64 finite-anchor solve, explicit F32 storage, and original-key checks."""
    w, b = np.asarray(weight, dtype=np.float32), np.asarray(bias, dtype=np.float32)
    old, new = np.asarray(old_keys, dtype=np.float64), np.asarray(new_key, dtype=np.float64)
    if w.ndim != 2 or b.shape != (w.shape[0],) or old.ndim != 2:
        raise ValueError("head/anchor shape")
    if old.shape[1] != w.shape[1] or new.shape != (w.shape[1],):
        raise ValueError("feature dimensions")
    if not all(np.isfinite(x).all() for x in (w, b, old, new)):
        raise ValueError("finite head and anchors required")
    old_augmented = np.column_stack((old, np.ones(len(old))))
    new_augmented = np.concatenate((new, [1.]))
    _, singular, right = np.linalg.svd(old_augmented, full_matrices=False)
    cutoff = np.finfo(np.float64).eps*max(old_augmented.shape)*max(singular[0], 1.)
    basis = right[singular > cutoff]
    free = new_augmented-(new_augmented @ basis.T) @ basis
    denominator = float(new_augmented @ free)
    if denominator <= 1e-10 or not math.isfinite(denominator):
        return dict(accepted=False, reason="new key has no qualified edit direction",
                    denominator=denominator)
    update = float(requested_delta)*free/denominator
    modified_weight, modified_bias = w.copy(), b.copy()
    modified_weight[0] = (w[0].astype(np.float64)+update[:-1]).astype(np.float32)
    modified_bias[0] = np.float32(float(b[0])+update[-1])
    actual_delta = np.concatenate((
        modified_weight[0].astype(np.float64)-w[0].astype(np.float64),
        [float(modified_bias[0])-float(b[0])]))
    anchor = old_augmented @ actual_delta
    new_shift = float(new_augmented @ actual_delta)
    accepted = bool(np.max(np.abs(anchor), initial=0.) <= 2e-5
                    and abs(new_shift-requested_delta) <= 2e-4)
    return dict(
        accepted=accepted,
        reason="accepted within frozen F32 tolerance" if accepted else "stored F32 residual failed",
        weight=modified_weight, bias=modified_bias, old_weight=w.copy(), old_bias=b.copy(),
        actual_anchor_shifts=anchor, actual_new_shift=new_shift,
        requested_delta=float(requested_delta), denominator=denominator,
        update_l2=float(np.linalg.norm(actual_delta)), rank=int(len(basis)),
        arithmetic="CPU NumPy float64 solve, stored float32; finite anchors only")

