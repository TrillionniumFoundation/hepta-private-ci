"""Rebuild five controls from the licensee's pixels without importing any upstream code."""
import math
import numpy as np

from exact import C, N, check, sha

VECTORS = ((0,0),(-1,0),(0,-1),(1,0),(0,1),(-1,-1),(-1,1),(1,-1),(1,1),
           (-2,0),(2,0),(0,-2),(0,2))
GRID = 1 << 20


def local_features(x):
    # Explicitly receive just one four-frame context.
    check(x.shape == (4, 32, 32, 3), "causal prefix")
    obs = x.astype(np.float64)
    row = np.arange(32)
    costs = []
    for r, c in VECTORS:
        older = obs[:-1, (row+r).clip(0,31)][:,:, (row+c).clip(0,31)]
        err = (obs[1:]-older).reshape(3, 8, 4, 8, 4, 3)
        costs.append(np.einsum("tixjyc,tixjyc->ijt", err, err)/48)
    stack = np.moveaxis(np.array(costs), 0, -1)
    z = stack[..., :1]
    values = np.zeros((8, 8, 6, 16), dtype="<f4")
    values[:, :, :3, :13] = np.tanh((3*(z-stack))/(.003+z+stack))
    return values


def cues(frames, seal):
    windows, features = [], []
    for clip in frames["test"]:
        for i in range(17):
            section = clip[i:i+4].copy()
            windows.append(section)
            features.append(local_features(section))
    context = np.stack(windows)
    cube = np.stack(features)
    check(sha(context.tobytes()) == seal["context"] and sha(cube.tobytes()) == seal["features"],
          "independent context/features")
    check(not cube[:,:,:,3:].any() and not cube[...,13:].any() and not cube[...,0].any(),
          "unobserved steps, padding, self displacement")
    return context[:,-1], cube[:,:,:,:3,:13]


def templates(events):
    temporal = []
    for dt in (.91, .135):
        a = math.exp(-.75*dt)
        start = np.zeros_like(events[...,0,:], dtype=np.float64)
        # The stored evidence is float32. Each scalar innovation rounds once in that type.
        for x in np.moveaxis(events, 3, 0):
            start = a*start + np.multiply(x, 1-a, dtype="<f4")
        temporal.append(np.stack([start*a**h/(1-a**3) for h in range(4)], axis=1))
    latest = np.stack([events[:,:,:,-1,:].astype(float)*(.65**h) for h in range(4)], axis=1)
    smooth = np.clip((temporal[0]+temporal[1])*.5, -1, 1)
    return {"last":latest, "smooth":smooth, "zero":np.zeros_like(smooth)}


def motions(scores):
    # Evaluate the exact squared-distance expression by expanding each one-hot norm.
    q = np.rint(GRID*scores).astype(np.int64)
    d = (q*q).sum(axis=-1, keepdims=True) + GRID*GRID - 2*GRID*q
    check(d.min() >= 0 and d.max() <= 16*GRID**2, "distance bounds")
    off = np.array(VECTORS)
    radius = (off*off).sum(1)
    logits = 4*q.astype(float)/GRID - 1.5*radius
    cent = logits-logits[..., :1]
    check(np.array_equal(cent, -2*(d-d[..., :1])/float(GRID*GRID)-1.5*radius),
          "translation invariance")
    weights = np.exp(logits - logits.max(axis=-1, keepdims=True))
    norm = weights.sum(axis=-1, keepdims=True)
    # Pair opposing offsets before summation to preserve exact zero under symmetry.
    numerator = np.zeros(weights.shape[:-1] + (2,), dtype=float)
    for a, b in ((1,3),(2,4),(5,8),(6,7),(9,10),(11,12)):
        numerator += (weights[...,a]-weights[...,b])[...,None]*off[a]
    field = numerator/norm
    return field, d.size


def sample(a, u, v):
    m, n, _ = a.shape
    y, x = u.clip(0, m-1), v.clip(0, n-1)
    hi, hj = np.ceil(y).astype(int), np.ceil(x).astype(int)
    i, j = np.floor(y).astype(int), np.floor(x).astype(int)
    r = (y-i)[...,None]
    c = (x-j)[...,None]
    left = (1-r)*a[i,j] + r*a[hi,j]
    right = (1-r)*a[i,hj] + r*a[hi,hj]
    return left*(1-c) + right*c


def rollout(obs, flows):
    vec = np.arange(32, dtype=float)
    y, x = np.meshgrid(vec, vec, indexing="ij")
    xy = ((y-1.5)/4, (x-1.5)/4)
    result = []
    for image, group in zip(obs, flows, strict=True):
        y0 = image.astype(float)
        sequence = []
        for field in group:
            dy, dx = np.moveaxis(sample(field, *xy), -1, 0)
            y0 = sample(y0, y+dy, x+dx)
            sequence.append(y0.astype("<f4"))
        result.append(sequence)
    return np.asarray(result)


def mean_train(clips):
    # Sum exact scaled float32 values in int64. Divide once in binary64, then round to float32.
    t = (clips.astype(float)*(1 << 32)).astype(np.int64)
    check(np.array_equal(t/(1 << 32), clips), "train grid")
    frames = [t[:,h:h+17].sum(axis=(0,1))/(68*(1 << 32)) for h in range(4,8)]
    return np.asarray(frames, dtype="<f4")


def controls(data, seal, prediction):
    last, events = cues(data, seal)
    base = mean_train(data["train"])
    built = dict(persist=np.repeat(last[:,None], 4, axis=1),
                 mean=np.repeat(base[None], N, axis=0))
    calls = 0
    for name, rule in templates(events).items():
        flows, n = motions(rule)
        calls += n
        built[name] = rollout(last, flows)
    check(calls == 3*34*64*4*13 and seal["readouts"] == 7*34*64*4*13,
          "distance count")
    gaps = {}
    for name, v in built.items():
        w = prediction[name]
        gaps[name] = dict(unequal=int(np.count_nonzero(v.view("<u4") != w.view("<u4"))),
                          max_abs=float(np.max(np.abs(v.astype(float)-w.astype(float)))))
    check(not any(x['unequal'] for x in gaps.values()), 'control equality')
    return dict(causal_context_count=len(last), samples_verified=5*34*4*C,
                controls=gaps, analytic_distance_count=calls, reported_distance_count=seal["readouts"])
