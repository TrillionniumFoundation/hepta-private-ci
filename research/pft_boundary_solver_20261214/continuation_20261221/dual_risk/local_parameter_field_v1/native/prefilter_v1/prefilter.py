"""Conservative logits-only wrapper around the unchanged finite support field.

Linux x86_64 native prototype. An unsupported or uncertain case executes the
original F64 apply; this module neither trains nor loads a model or candidate.
"""
import ctypes
from fractions import Fraction
import hashlib
import inspect
import math
import os
from pathlib import Path
import platform
import sys
import time

import numpy as np


WIDTH = 128
MAX_DISTANCE2 = 549739036800
ARTIFACT_SHA256 = "e0b84235a517a42c8659c9cc20e36d6a92b4d48446c495a056d241bb5e1bb001"
FIELD_SOURCE_SHA256 = "38b235a5dff9c8620a5af6628eefca4f4d75f0804d9739264a3be58a6c6efa91"
GAMMA = Fraction(132, (1 << 53)-132)
STATE_ARRAYS = ("centers", "radii2", "labels", "amplitudes", "norms2")


def array_identity(array):
    value = np.asarray(array)
    return (value.dtype.str, value.shape, hashlib.sha256(value.tobytes(order="C")).hexdigest())


def choose_grid(centers_f32, protected_f32):
    """Smallest power-of-two step whose training range is at most 32766."""
    peak = max(float(np.max(np.abs(centers_f32.astype(np.float64)))),
               float(np.max(np.abs(protected_f32.astype(np.float64)))))
    exact_peak = Fraction.from_float(peak)
    if not math.isfinite(peak) or peak <= 0:
        raise ValueError("positive finite training range required")
    exponent = math.frexp(peak)[1]-15
    step = Fraction(2**exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)
    while 32766*step < exact_peak:
        exponent += 1
        step *= 2
    while 32766*step/2 >= exact_peak:
        exponent -= 1
        step /= 2
    return exponent, step


def conservative_threshold(radius2, step):
    exact = Fraction.from_float(float(radius2))/((1-GAMMA)*step*step)
    root = math.isqrt(exact.numerator//exact.denominator)
    if root*root*exact.denominator < exact.numerator:
        root += 1
    return min((root+12)**2, MAX_DISTANCE2+1), root


class NativeGate128:
    """Load the already qualified exact ELF bytes through a sealed memfd."""

    def __init__(self, artifact):
        self.fd = None
        self.error = None
        self.function = None
        self.artifact_sha256 = None
        self.calls_started = 0
        self.calls_completed = 0
        started = time.perf_counter()
        try:
            if sys.platform != "linux" or platform.machine() != "x86_64" or sys.byteorder != "little":
                raise RuntimeError("qualified Linux x86_64 little-endian profile required")
            import fcntl
            raw = Path(artifact).read_bytes()
            self.artifact_sha256 = hashlib.sha256(raw).hexdigest()
            if self.artifact_sha256 != ARTIFACT_SHA256:
                raise ValueError("native artifact identity mismatch")
            self.fd = os.memfd_create("pft-prefilter-gate128", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
            if os.write(self.fd, raw) != len(raw):
                raise OSError("incomplete native image write")
            fcntl.fcntl(self.fd, fcntl.F_ADD_SEALS, fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK |
                        fcntl.F_SEAL_WRITE | fcntl.F_SEAL_SEAL)
            self.library = ctypes.CDLL("/proc/self/fd/"+str(self.fd))
            self.function = self.library.pft_gate128
            self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p,
                                      ctypes.c_uint64, ctypes.c_int64]
            self.function.restype = ctypes.c_uint64
            self.libc = ctypes.CDLL(None)
            self.libc.fegetround.argtypes = []
            self.libc.fegetround.restype = ctypes.c_int
        except Exception as error:
            self.error = type(error).__name__+": "+str(error)
            self.function = None
            if self.fd is not None:
                os.close(self.fd)
                self.fd = None
        self.load_wall_seconds = time.perf_counter()-started

    def arithmetic_ok(self):
        if self.function is None or self.libc.fegetround() != 0:
            return False
        tiny32 = np.array([1], dtype=np.uint32).view(np.float32).astype(np.float64)[0]
        return (tiny32 == float.fromhex("0x1p-149") and
                np.finfo(np.float64).nmant == 52 and np.finfo(np.float32).nmant == 23)

    def evaluate(self, query_bytes, center_bytes, threshold):
        if (self.function is None or len(query_bytes) != 256 or len(center_bytes) != 256
                or type(threshold) is not int or not 0 <= threshold <= MAX_DISTANCE2+1):
            raise ValueError("native prefilter call contract rejected")
        query = ctypes.create_string_buffer(query_bytes, 256)
        center = ctypes.create_string_buffer(center_bytes, 256)
        self.calls_started += 1
        result = int(self.function(query, 256, center, 256, threshold))
        self.calls_completed += 1
        return result

    def close(self):
        self.function = None
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


class ConservativePrefilter:
    """Keep the original F64 fallback and zero-active same-array behavior.

    Parameters must not be changed concurrently with a call. Sequential changes
    are detected before every fast-path attempt, including norms and amplitudes.
    Only source-defined LocalParameterField objects with 1..33 cells are eligible.
    """

    def __init__(self, field, protected_f32, native):
        self.field = field
        self.original_apply = field.apply
        self.native = native
        self.disabled_reason = None
        self.metadata = {"artifact_sha256": native.artifact_sha256,
                         "field_source_sha256": None, "width": WIDTH}
        self.stats = {"calls": 0, "fast_returns": 0, "fallback_calls": 0,
                      "fallback_exceptions": 0, "native_calls": 0, "native_errors": 0,
                      "total_wall_seconds": 0., "quantize_wall_seconds": 0.,
                      "native_wall_seconds": 0., "fallback_wall_seconds": 0.,
                      "fallback_reasons": {}}
        started = time.perf_counter()
        try:
            source = Path(inspect.getsourcefile(type(field))).read_bytes()
            self.metadata["field_source_sha256"] = hashlib.sha256(source).hexdigest()
            if (type(field).__name__ != "LocalParameterField" or
                    self.metadata["field_source_sha256"] != FIELD_SOURCE_SHA256 or
                    set(field.__dict__) != set(STATE_ARRAYS)):
                raise ValueError("frozen field source or instance contract mismatch")
            centers = np.asarray(field.centers)
            protected = np.asarray(protected_f32)
            cells = len(centers)
            if (centers.dtype != np.float64 or centers.shape != (cells, WIDTH)
                    or not 1 <= cells <= 33 or not np.isfinite(centers).all()
                    or protected.dtype != np.float32 or protected.ndim != 2
                    or protected.shape[1] != WIDTH or len(protected) < 1
                    or not np.isfinite(protected).all()):
                raise ValueError("F32 training/protection and bounded 128D field required")
            with np.errstate(over="ignore", invalid="ignore"):
                centers_f32 = centers.astype(np.float32)
            if not np.array_equal(centers_f32.astype(np.float64), centers):
                raise ValueError("centers are not exact F32 values")
            for name in ("radii2", "amplitudes", "norms2"):
                value = getattr(field, name)
                if (value.dtype != np.float64 or value.shape != (cells,) or
                        not np.isfinite(value).all()):
                    raise ValueError("finite F64 field vectors required")
            if (field.labels.dtype != np.int64 or field.labels.shape != (cells,)
                    or not np.all(field.radii2 > 0) or not np.all(field.norms2 > 0)
                    or not np.all(field.amplitudes >= 0)
                    or not np.array_equal(field.norms2, np.sum(centers*centers, axis=1,
                                                              dtype=np.float64))):
                raise ValueError("invalid frozen field vectors or norms")
            self.exponent, self.step = choose_grid(centers_f32, protected)
            # The original np.where evaluates its inactive branch too. Keep
            # that F64 expression finite even under numpy seterr(over='raise').
            maximum_ratio = 256*(65536*self.step)**2/Fraction.from_float(float(np.min(field.radii2)))
            if maximum_ratio > 1 << 500:
                raise ValueError("original inactive gate expression may overflow")
            quantized = self.quantize(centers_f32)
            if quantized is None:
                raise ValueError("training quantization outside int16")
            self.center_bytes = tuple(row.tobytes() for row in quantized)
            pairs = [conservative_threshold(r, self.step) for r in field.radii2]
            self.thresholds = tuple(p[0] for p in pairs)
            self.identity = self.state_identity()
            self.metadata.update(cells=cells, scale_exponent=self.exponent,
                                 thresholds=list(self.thresholds), ceil_roots=[p[1] for p in pairs],
                                 protected_identity=array_identity(protected),
                                 field_state_identity=self.identity,
                                 concurrent_parameter_writes_supported=False,
                                 all_outside_returns_original_array=True)
        except Exception as error:
            self.disabled_reason = type(error).__name__+": "+str(error)
        self.prepare_wall_seconds = time.perf_counter()-started

    def state_identity(self):
        if set(self.field.__dict__) != set(STATE_ARRAYS):
            return None
        return tuple((name, array_identity(getattr(self.field, name))) for name in STATE_ARRAYS)

    def quantize(self, values_f32):
        with np.errstate(over="ignore", invalid="ignore", under="ignore"):
            scaled = np.ldexp(values_f32.astype(np.float64), -self.exponent)
            rounded = np.rint(scaled)
        if (not np.isfinite(rounded).all() or np.any(rounded < -32768)
                or np.any(rounded > 32767)):
            return None
        return rounded.astype("<i2")

    def fallback(self, hidden, parent_logits, reason):
        self.stats["fallback_calls"] += 1
        reasons = self.stats["fallback_reasons"]
        reasons[reason] = reasons.get(reason, 0)+1
        started = time.perf_counter()
        try:
            return self.original_apply(hidden, parent_logits)[0]
        except Exception:
            self.stats["fallback_exceptions"] += 1
            raise
        finally:
            self.stats["fallback_wall_seconds"] += time.perf_counter()-started

    def apply_logits(self, hidden, parent_logits):
        started = time.perf_counter()
        self.stats["calls"] += 1
        try:
            if self.disabled_reason is not None:
                return self.fallback(hidden, parent_logits, "preparation_disabled")
            if self.native.function is None:
                return self.fallback(hidden, parent_logits, "native_unavailable")
            try:
                valid_state = self.state_identity() == self.identity
                arithmetic_ok = self.native.arithmetic_ok()
            except Exception:
                return self.fallback(hidden, parent_logits, "state_or_arithmetic_error")
            if not valid_state:
                return self.fallback(hidden, parent_logits, "field_changed")
            if not arithmetic_ok:
                return self.fallback(hidden, parent_logits, "arithmetic_contract")
            if (not isinstance(hidden, np.ndarray) or hidden.dtype != np.float32
                    or hidden.ndim not in (1, 2) or not np.isfinite(hidden).all()):
                return self.fallback(hidden, parent_logits, "hidden_contract")
            h = hidden[None, :] if hidden.ndim == 1 else hidden
            logits = np.asarray(parent_logits)
            if (h.shape[1] != WIDTH or not 1 <= len(h) <= 64 or
                    logits.dtype != np.float32 or logits.ndim != 2 or
                    logits.shape[0] != len(h) or not np.isfinite(logits).all() or
                    np.any(self.field.labels < 0) or np.any(self.field.labels >= logits.shape[1])):
                return self.fallback(hidden, parent_logits, "shape_logits_or_labels")
            quantize_started = time.perf_counter()
            quantize_reason = "quantization_range"
            try:
                query = self.quantize(h)
            except Exception:
                query = None
                quantize_reason = "quantization_error"
            finally:
                self.stats["quantize_wall_seconds"] += time.perf_counter()-quantize_started
            if query is None:
                return self.fallback(hidden, parent_logits, quantize_reason)
            for row in query:
                query_bytes = row.tobytes()
                for center, threshold in zip(self.center_bytes, self.thresholds):
                    self.stats["native_calls"] += 1
                    call_started = time.perf_counter()
                    try:
                        status = self.native.evaluate(query_bytes, center, threshold)
                    except Exception:
                        status = None
                    self.stats["native_wall_seconds"] += time.perf_counter()-call_started
                    if status == 1:
                        return self.fallback(hidden, parent_logits, "uncertain_support")
                    if status != 0:
                        self.stats["native_errors"] += 1
                        return self.fallback(hidden, parent_logits, "native_error")
            self.stats["fast_returns"] += 1
            return logits
        finally:
            self.stats["total_wall_seconds"] += time.perf_counter()-started

