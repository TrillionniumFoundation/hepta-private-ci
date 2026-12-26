"""Fixed finite observation profile and target-free generation parameters."""
from dataclasses import dataclass, field
import hashlib
from types import MappingProxyType
import numpy as np

PROFILE = "hepta.full400.joint-observation.single-query.v1.eta4.cap40"
ETA, PRICE, TICKS, CAP, OFFSET = 4.0, .0005, 16, 40, .25
PREFIX_UNITS, QUERY_UNITS, CHILD_UNITS, TOTAL_UNITS = 17, 2, 18, 37
TARGET_IDS = ("target0", "target1", "target2")
VISIBLE = ((np.indices((8, 8)).sum(axis=0) % 2) == 0).ravel()
MISSING = ~VISIBLE
DELTA = np.array([.30, -.20, .15, -.25, .35], dtype=np.float64)
SHAPES = {"body": (76,), "adapter": (8, 6), "encoder_w": (64, 5), "encoder_b": (5,),
          "driver_raw": (5,), "belief_driver": (3, 5), "head_w": (8, 42), "head_b": (42,)}


def digest(domain, arrays):
    value = hashlib.sha256(domain.encode())
    for name, array in arrays:
        a = np.asarray(array)
        value.update((name + repr((a.dtype.str, a.shape))).encode())
        value.update(np.ascontiguousarray(a).tobytes())
    return value.hexdigest()


def frozen(value, shape, name, limit=16.0):
    a = np.asarray(value)
    if a.dtype != np.float64 or a.shape != shape or not np.isfinite(a).all() or np.any(np.abs(a) > limit):
        raise ValueError(name + " violates the finite F64 layout")
    return np.frombuffer(a.tobytes(), dtype=np.float64).reshape(shape)


def parameters(values):
    if not isinstance(values, dict) or set(values) != set(SHAPES):
        raise ValueError("The explicit eight parameter blocks are required")
    return MappingProxyType({k: frozen(values[k], shape, k) for k, shape in SHAPES.items()})


def observed_input(value):
    a = np.asarray(value)
    if a.ndim != 2 or a.shape[1] != 64 or not 1 <= len(a) <= 2:
        raise ValueError("One or two fixed visible input rows are required")
    a = frozen(a, a.shape, "observed", 1.0)
    if np.any(a < 0) or np.any(a[:, MISSING] != 0):
        raise ValueError("Missing pixels must be zero and visible pixels in [0,1]")
    return a


@dataclass(frozen=True)
class FrozenPrior:
    weight: np.ndarray
    bias: np.ndarray
    identity: str = field(init=False)

    def __post_init__(self):
        w, b = frozen(self.weight, (64, 3), "prior weight", 2.), frozen(self.bias, (3,), "prior bias", 2.)
        if np.any(w[MISSING] != 0):
            raise ValueError("The prior reads only actually observed inputs")
        object.__setattr__(self, "weight", w)
        object.__setattr__(self, "bias", b)
        object.__setattr__(self, "identity", digest("observation400.prior", (("w", w), ("b", b))))


@dataclass(frozen=True)
class FrozenChannel:
    """Known synthetic K; fixed coefficients, nonzero state/input derivatives.

    The declared environment couples the observed symbol to the same hidden Y.
    These coefficients are not optimizer blocks or evidence about real sensors.
    """
    weight: np.ndarray
    bias: np.ndarray
    identity: str = field(init=False)

    def __post_init__(self):
        w, b = frozen(self.weight, (15, 3), "channel weight", 2.), frozen(self.bias, (3,), "channel bias", 2.)
        object.__setattr__(self, "weight", w)
        object.__setattr__(self, "bias", b)
        object.__setattr__(self, "identity", digest("observation400.channel", (("w", w), ("b", b))))


@dataclass(frozen=True)
class ScoreSupport:
    """Offline joint target hypotheses, never a generator argument or realized Y."""
    labels: tuple
    missing_images: np.ndarray
    target_ids: tuple = TARGET_IDS
    identity: str = field(init=False)

    def __post_init__(self):
        if (self.target_ids != TARGET_IDS or not isinstance(self.labels, tuple) or len(self.labels) != 3
                or any(type(x) is not int or not 0 <= x < 10 for x in self.labels)):
            raise ValueError("The ordered target support labels differ")
        images = frozen(self.missing_images, (3, 32), "target support", 1.)
        if np.any(images < 0):
            raise ValueError("Target image support must be in [0,1]")
        object.__setattr__(self, "missing_images", images)
        object.__setattr__(self, "identity", digest("observation400.score." + repr(self.labels), (("image", images),)))
