"""Opt-in inference consumer of the validated HIA scalar Q48 memory image.

Only scalar mode updates execute in HIA. Coefficients, loops, quantization,
readout, the other model components and state serialization remain host work.
"""

import ctypes
import hashlib
import math
from numbers import Real
from pathlib import Path
import platform

import torch

from ..adapter import OriginalIntegratedHX

SCALE = 1 << 48
MAX_STATE = 1 << 60
IMAGE_SHA256 = "a2d1a32490b4286f2cad05c277a6df31de977c4e1de32a6194dda2472ee406a1"


class NativeMemoryInferenceHX(OriginalIntegratedHX):
    """Original IntegratedHX with an explicitly inference-only memory method.

    Use under torch.no_grad() or torch.inference_mode(). No automatic detach,
    straight-through gradient or fallback backend is provided. state_dict stays
    compatible; the explicit image path and scalar dt are separate metadata.
    """

    def __init__(self, native_image, width=8):
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise RuntimeError("validated native image requires Linux x86-64")
        path = Path(native_image).resolve()
        if hashlib.sha256(path.read_bytes()).hexdigest() != IMAGE_SHA256:
            raise ValueError("native image differs from the validated image")
        super().__init__(width)
        self._native_library = ctypes.CDLL(str(path))
        self._native_step = self._native_library.theta_mode
        self._native_step.argtypes = [ctypes.c_uint64] * 4
        self._native_step.restype = ctypes.c_uint64
        self.native_calls = 0
        self.max_export_word_delta = 0
        self.last_export_word_delta = 0

    def memory(self, drive, initial):
        if torch.is_grad_enabled():
            raise RuntimeError("native memory requires explicit no_grad or inference_mode")
        tensors = (drive, initial, self.rates, self.weights)
        if any(not isinstance(v, torch.Tensor) for v in tensors):
            raise TypeError("native memory accepts Torch tensors")
        if any(v.dtype != torch.float64 or v.device.type != "cpu" for v in tensors):
            raise ValueError("native memory requires F64 CPU tensors")
        if drive.ndim != 3 or min(drive.shape) < 1 or drive.shape[-1] != self.width:
            raise ValueError("native memory requires nonempty [batch,time,width] drive")
        batch, length, width = drive.shape
        if self.rates.ndim != 1 or self.rates.numel() < 1 or self.weights.shape != self.rates.shape:
            raise ValueError("native memory requires matching one-dimensional bank buffers")
        modes = self.rates.numel()
        if initial.shape != (batch, width, modes):
            raise ValueError("native memory initial state shape mismatch")
        if any(not bool(torch.isfinite(v).all()) for v in tensors):
            raise ValueError("native memory requires finite inputs and buffers")
        if bool((initial < 0).any() or (initial > 4096).any()):
            raise ValueError("native memory q must lie in [0,4096]")
        if bool((drive < 0).any() or (drive > 1).any()):
            raise ValueError("native memory drive must lie in [0,1]")
        if bool((self.rates <= 0).any()):
            raise ValueError("native memory rates must be positive")
        if isinstance(self.dt, bool) or not isinstance(self.dt, Real) or not math.isfinite(self.dt) or self.dt <= 0:
            raise ValueError("native memory dt must be a finite positive Python scalar")
        coefficients = []
        for rate in self.rates.tolist():
            if not math.isfinite(rate * self.dt):
                raise ValueError("native memory rate-duration product must be finite")
            decay = math.exp(-rate * self.dt)
            gain = -math.expm1(-rate * self.dt) / rate
            if not all(math.isfinite(v) and 0 <= v <= 1 for v in (decay, gain)):
                raise ValueError("native memory coefficients must lie in [0,1]")
            coefficients.append((round(decay * SCALE), round(gain * SCALE)))
        words = [[[round(value * SCALE) for value in row] for row in sample] for sample in initial.tolist()]
        drives, outputs = drive.tolist(), []
        for step in range(length):
            for b in range(batch):
                for w in range(width):
                    z = round(drives[b][step][w] * SCALE)
                    for mode, (decay, gain) in enumerate(coefficients):
                        q = words[b][w][mode]
                        if not (0 <= q <= MAX_STATE and 0 <= decay <= SCALE and
                                0 <= z <= SCALE and 0 <= gain <= SCALE):
                            raise ValueError("native memory quantized argument out of range")
                        # Check floor(numerator / SCALE) <= MAX_STATE before an
                        # aborting native call; Python integers cannot overflow.
                        if q * decay + z * gain >= (MAX_STATE + 1) * SCALE:
                            raise ValueError("native memory next quantized state exceeds its bound")
                        updated = int(self._native_step(q, decay, z, gain))
                        self.native_calls += 1
                        if not 0 <= updated <= MAX_STATE:
                            raise RuntimeError("native memory returned an invalid state")
                        words[b][w][mode] = updated
            state = torch.tensor(words, dtype=torch.float64) / SCALE
            exported = state.tolist()
            self.last_export_word_delta = max(abs(round(exported[b][w][m] * SCALE) - words[b][w][m])
                                             for b in range(batch) for w in range(width) for m in range(modes))
            self.max_export_word_delta = max(self.max_export_word_delta, self.last_export_word_delta)
            output = (state * self.weights).sum(dim=-1)
            if not bool(torch.isfinite(output).all()):
                raise ArithmeticError("native memory weighted readout is nonfinite")
            outputs.append(output)
        return torch.stack(outputs, dim=1), state
