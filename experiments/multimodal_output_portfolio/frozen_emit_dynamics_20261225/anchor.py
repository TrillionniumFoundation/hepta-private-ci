"""Admit the immutable anchor and precisely the 78 free scalar coordinates."""
from dataclasses import dataclass
import hashlib
from pathlib import Path
from types import MappingProxyType
import numpy as np
from settings import SHAPES, FREE_SIZE, BOX, ANCHOR_NPZ_SHA256, SIGNAL_ID, TARGET_ID


def array_identity(value):
    if not isinstance(value, np.ndarray):
        raise ValueError("An explicit NumPy array is required")
    return (value.dtype.str, value.shape, value.tobytes(order="C"))


def parameters_digest(parameters):
    digest = hashlib.sha256(b"hepta.frozen-emit.complete-parameters.v1")
    for name in SHAPES:
        dtype, shape, raw = array_identity(parameters[name])
        digest.update(name.encode()+repr((dtype,shape)).encode()+raw)
    return digest.hexdigest()


def body_words_digest(parameters):
    dtype, shape, raw = array_identity(parameters["body"])
    return hashlib.sha256(b"hepta.frozen-emit.body76-words.v1"+
                          repr((dtype,shape)).encode()+raw).hexdigest()


def immutable(value):
    result = value.copy()
    result.flags.writeable = False
    return result


@dataclass(frozen=True)
class Anchor:
    parameters: object
    mean: np.ndarray
    signal: object
    provider: object
    parameter_id: str
    mean_words: tuple
    input_npz_sha256: str

    def check(self):
        if (parameters_digest(self.parameters) != self.parameter_id
                or array_identity(self.mean) != self.mean_words
                or self.signal.identity() != SIGNAL_ID or self.provider.identity() != TARGET_ID):
            raise ValueError("An immutable anchor or external-law block changed")

    def validate(self, parameters):
        self.check()
        if not hasattr(parameters, "keys") or set(parameters) != set(SHAPES):
            raise ValueError("All nine original parameter blocks are required")
        for name, shape in SHAPES.items():
            value = parameters[name]
            if (not isinstance(value,np.ndarray) or value.dtype != np.dtype("float64")
                    or value.shape != shape or not np.isfinite(value).all()
                    or np.any(np.abs(value)>BOX)):
                raise ValueError("Invalid finite boxed F64 block: "+name)
            if name not in ("body","driver_raw") and array_identity(value) != array_identity(self.parameters[name]):
                raise ValueError("A frozen parameter block changed before forward: "+name)
        if parameters["body"][68:76].tobytes() != self.parameters["body"][68:76].tobytes():
            raise ValueError("Frozen initial-boundary body coordinates changed before forward")
        return parameters

    def parameters_at(self, vector):
        if (not isinstance(vector,np.ndarray) or vector.dtype != np.dtype("float64")
                or vector.shape != (FREE_SIZE,) or not np.isfinite(vector).all()
                or np.any(np.abs(vector)>BOX)):
            raise ValueError("Exactly 78 finite boxed F64 coordinates are required")
        result = {name:value.copy() for name,value in self.parameters.items()}
        result["body"][:68] = vector[:68]
        result["driver_raw"][:] = vector[68:].reshape(2,5)
        return self.validate(result)

    def free_vector(self, parameters=None):
        parameters = self.parameters if parameters is None else parameters
        self.validate(parameters)
        return np.r_[parameters["body"][:68], parameters["driver_raw"].reshape(-1)].copy()

    def restricted_gradient(self, gradient):
        if set(gradient) != set(SHAPES):
            raise ValueError("The complete original VJP must precede coordinate restriction")
        for name,shape in SHAPES.items():
            value = gradient[name]
            if (not isinstance(value,np.ndarray) or value.dtype != np.dtype("float64")
                    or value.shape != shape or not np.isfinite(value).all()):
                raise ValueError("Invalid complete original cotangent: "+name)
        return np.r_[gradient["body"][:68], gradient["driver_raw"].reshape(-1)].copy()


def load_anchor(path, reference):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != ANCHOR_NPZ_SHA256:
        raise ValueError("Original immutable retained-array archive changed")
    with np.load(path,allow_pickle=False) as source:
        parameters = {name:immutable(source["baseline_parameter_"+name]) for name in SHAPES}
        mean = immutable(source["mean"])
        signal = reference.signal.FrozenVisibleKernel(source["visible_kernel_weight"],
                                                       source["visible_kernel_bias"])
        provider = reference.dep.target_law.FrozenAffineLawMap(source["target_map_weight"],
            source["target_map_bias"],source["target_labels"],source["target_templates"])
    if (mean.shape != (64,) or mean.dtype != np.dtype("float64")
            or not np.isfinite(mean).all() or np.any(mean<0) or np.any(mean>1)
            or np.any(mean[reference.core.MISSING] != 0)):
        raise ValueError("The original observed-fit mean is invalid")
    result = Anchor(MappingProxyType(parameters),mean,signal,provider,
                    parameters_digest(parameters),array_identity(mean),ANCHOR_NPZ_SHA256)
    result.validate(parameters)
    return result


def validate_observed(observed, reference):
    if (not isinstance(observed,np.ndarray) or observed.dtype != np.dtype("float64")
            or observed.ndim != 2 or observed.shape[1] != 64 or not len(observed)
            or not np.isfinite(observed).all() or np.any(observed<0) or np.any(observed>1)
            or np.any(observed[:,reference.core.MISSING] != 0)):
        raise ValueError("Finite masked input words must be admitted before forward")
    return observed
