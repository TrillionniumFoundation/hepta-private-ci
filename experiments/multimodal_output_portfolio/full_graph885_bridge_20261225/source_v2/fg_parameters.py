"""A distinct 885-word parameter contract; no old 78/378 coordinate mask."""
import hashlib
import numpy as np

SHAPES = {"encoder_w": (64, 5), "encoder_b": (5,), "body": (76,),
          "adapter": (8, 6), "driver_raw": (2, 5), "actor_w": (15, 3),
          "actor_b": (3,), "head_w": (8, 42), "head_b": (42,)}
BOX = 16.0
STEPS = (0.5, 0.25, 0.125)
MARGIN = 1e-10

def admit(parameters):
    if type(parameters) is not dict or tuple(parameters) != tuple(SHAPES):
        raise ValueError("All nine ordered blocks are required")
    for name, shape in SHAPES.items():
        a = parameters[name]
        if (type(a) is not np.ndarray or a.dtype != np.dtype("<f8")
                or a.shape != shape or not a.flags.c_contiguous
                or not np.isfinite(a).all() or np.any(np.abs(a) > BOX)):
            raise ValueError("Invalid finite boxed F64 parameter: " + name)
    return parameters

def identity(parameters):
    admit(parameters)
    h = hashlib.sha256(b"hepta.full-graph-885.parameters.v1")
    for name, a in parameters.items():
        h.update(name.encode("ascii") + repr(a.shape).encode("ascii"))
        h.update(a.tobytes(order="C"))
    return h.hexdigest()

def snapshot(parameters):
    admit(parameters)
    copied = {name: a.copy(order="C") for name, a in parameters.items()}
    for a in copied.values():
        a.flags.writeable = False
    return copied

def flatten(values, *, gradient=False):
    if tuple(values) != tuple(SHAPES):
        raise ValueError("Nine complete ordered blocks required")
    for name, shape in SHAPES.items():
        a = values[name]
        if (type(a) is not np.ndarray or a.dtype != np.dtype("<f8")
                or a.shape != shape or not np.isfinite(a).all()):
            raise ValueError("Invalid complete gradient or parameter block")
    if not gradient:
        admit(values)
    result = np.concatenate([values[name].reshape(-1) for name in SHAPES])
    if result.shape != (885,):
        raise AssertionError("This profile is 885, not the optional 847-word anchor")
    return result

def unpack(vector):
    if (type(vector) is not np.ndarray or vector.dtype != np.dtype("<f8")
            or vector.shape != (885,) or not np.isfinite(vector).all()):
        raise ValueError("Exactly 885 finite F64 words required")
    result, start = {}, 0
    for name, shape in SHAPES.items():
        size = int(np.prod(shape))
        result[name] = vector[start:start + size].reshape(shape).copy()
        start += size
    return admit(result)

def proposals(parameters, loss_gradient):
    base = flatten(parameters)
    g = flatten(loss_gradient, gradient=True)
    scale = max(1.0, float(np.linalg.norm(g)))
    if not np.isfinite(scale):
        raise FloatingPointError("Nonfinite global gradient norm")
    return tuple(unpack(np.clip(base - step * g / scale, -BOX, BOX))
                 for step in STEPS)
