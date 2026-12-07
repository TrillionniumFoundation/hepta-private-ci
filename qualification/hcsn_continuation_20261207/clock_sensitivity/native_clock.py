"""Same-compiler candidate and ordinary control, with exact operation order."""
import ctypes
from functools import lru_cache
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

import numpy as np

from positive_paired import PairedRateNetwork, paired_rate_function
from positive_taylor import forward as propagate


class Kernel:
    def __init__(self):
        began = time.perf_counter()
        source = Path(__file__).with_name("clock_kernel.c")
        compiler = shutil.which("cc")
        if compiler is None:
            raise RuntimeError("explicit C compiler required; no fallback profile")
        compiler = Path(compiler).resolve()
        flags = ["-O3", "-std=c99", "-shared", "-fPIC", "-fno-fast-math",
                 "-ffp-contract=off", "-fexcess-precision=standard"]
        root = Path(tempfile.mkdtemp(prefix="hepta-clock-kernel-"))
        library = root/"clock_kernel.so"
        version = subprocess.run([str(compiler), "--version"], check=True, capture_output=True, text=True).stdout
        command = [str(compiler), *flags, str(source), "-o", str(library)]
        subprocess.run(command, check=True, capture_output=True, text=True)
        self.library = ctypes.CDLL(str(library))
        array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
        rhs_array = np.ctypeslib.ndpointer(dtype=np.float64)
        self.library.hepta_transition.argtypes = [ctypes.c_size_t] + [array]*6
        self.library.hepta_transition.restype = None
        self.library.hepta_tridiagonal.argtypes = [ctypes.c_size_t, ctypes.c_size_t,
            array, array, rhs_array, ctypes.c_double, array]
        self.library.hepta_tridiagonal.restype = None
        self.library.hepta_polynomial.argtypes = [ctypes.c_size_t, array, array, array,
            ctypes.c_double, ctypes.c_size_t, ctypes.c_int, array, array]
        self.library.hepta_polynomial.restype = ctypes.c_int
        self.receipt = {"source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "compiler_sha256": hashlib.sha256(compiler.read_bytes()).hexdigest(),
            "compiler": str(compiler), "compiler_version": version, "flags": flags,
            "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
            "build_seconds": time.perf_counter()-began, "build_command": command}

    def transition(self, active, stay, up, down, unused_product):
        if active.shape[-1] != 26 or any(v.shape != active.shape for v in (stay, up, down)):
            raise ValueError("fixed 26-state aligned arrays required")
        output, event = np.empty_like(active), np.empty(active.shape[:-1])
        self.library.hepta_transition(active.size//26, active, stay, up, down, output, event)
        return output, event

    def solve(self, up, down, rhs, dt):
        if rhs.ndim != 3 or rhs.shape[-1] != 26 or up.shape != rhs.shape or down.shape != rhs.shape:
            raise ValueError("three-dimensional 26-state batch required")
        if rhs.strides[-1] != 8 or rhs.strides[-2] < 26*8 or rhs.strides[0] != rhs.shape[1]*rhs.strides[1]:
            raise ValueError("ordinary contiguous row layout required")
        output = np.empty(rhs.shape, dtype=np.float64)
        self.library.hepta_tridiagonal(rhs.size//26, rhs.strides[-2]//8, up, down, rhs, dt, output)
        return output

    def polynomial(self, active, up, down, duration, count, order):
        if active.shape[-1] != 26 or up.shape != active.shape or down.shape != active.shape:
            raise ValueError("fixed 26-state arrays required")
        if type(count) is not int or count < 1 or order not in (1, 2, 3) or not np.isfinite(duration) or duration <= 0:
            raise ValueError("declared finite positive duration, count and order required")
        output, event = np.empty_like(active), np.empty(active.shape[:-1])
        status = self.library.hepta_polynomial(active.size//26, active, up, down,
                                               duration, count, order, output, event)
        if status:
            raise ArithmeticError("actual rate violates positivity admission; no clipping performed")
        return output, event


@lru_cache(maxsize=1)
def kernel():
    return Kernel()


class NativeLegacy(PairedRateNetwork):
    """The unchanged legacy implicit step with the same compiled kernel budget."""
    def step(self, state, u, dense=False):
        if self.arm == "tanh" or dense:
            return super().step(state, u, dense=dense)
        active, age = state[..., :26], state[..., 26:]
        up, down = self.rates(u)
        value = kernel().solve(up, down, active, self.dt)
        event = self.dt*down[..., 0]*value[..., 0]
        result = np.concatenate((value+self.geo["reset"]*age[..., 0, None], age[..., 1:], event[..., None]), -1)
        return result, event


def forward(model, params, x):
    implementation = kernel()
    result = propagate(model, params, x, full_order=3,
        rate_function=None if model.arm == "tanh" else paired_rate_function(model),
        active_propagator=implementation.polynomial)
    result["native_source_sha256"] = implementation.receipt["source_sha256"]
    return result
