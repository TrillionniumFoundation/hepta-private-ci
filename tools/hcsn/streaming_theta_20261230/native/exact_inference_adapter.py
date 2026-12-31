"""Exact carried-word variant; only scalar memory updates execute in HIA."""

import torch

from .exact_state import ExactQ48State, Q48Profile, SCALE, MAX_STATE, MAX_WORDS, MAX_MODES
from .inference_adapter import IMAGE_SHA256, NativeMemoryInferenceHX

SOURCE_SHA256 = "e154cf0f0bb1db21729b2295e109e59bf1f17de2598182c4354715f67eda154e"


class ExactNativeMemoryInferenceHX(NativeMemoryInferenceHX):
    """Preserve exact Q48 words in state[2]; readout remains ordinary F64.

    The inherited original features/forward pass q0 into memory and return its
    final state unchanged. Only the original default all-zero F64 q0 is accepted
    as an implicit initializer. Nonzero F64 tensors are never labeled exact.
    """

    def memory_profile(self):
        if any(v.dtype != torch.float64 or v.device.type != "cpu" for v in (self.rates, self.weights)):
            raise ValueError("exact memory bank requires F64 CPU buffers")
        if self.rates.ndim != 1 or self.weights.shape != self.rates.shape or not 1 <= self.rates.numel() <= MAX_MODES:
            raise ValueError("exact memory bank shape mismatch")
        return Q48Profile.create(self.rates.tolist(), self.weights.tolist(), self.dt, IMAGE_SHA256, SOURCE_SHA256)

    def memory(self, drive, initial):
        if torch.is_grad_enabled():
            raise RuntimeError("exact native memory requires explicit no_grad or inference_mode")
        if not isinstance(drive, torch.Tensor) or drive.dtype != torch.float64 or drive.device.type != "cpu":
            raise ValueError("exact memory drive requires an F64 CPU tensor")
        if drive.ndim != 3 or min(drive.shape) < 1 or drive.shape[-1] != self.width:
            raise ValueError("exact memory requires nonempty [batch,time,width] drive")
        if not bool(torch.isfinite(drive).all()) or bool((drive < 0).any() or (drive > 1).any()):
            raise ValueError("exact memory drive must be finite in [0,1]")
        batch, length, width = drive.shape
        profile = self.memory_profile()
        modes = len(profile.mode_ids)
        if batch * width * modes > MAX_WORDS:
            raise ValueError("exact carried-state shape exceeds the bounded codec profile")
        if isinstance(initial, torch.Tensor):
            if (initial.dtype != torch.float64 or initial.device.type != "cpu" or
                    initial.shape != (batch, width, modes) or not bool((initial == 0).all())):
                raise ValueError("only default all-zero F64 initialization is allowed; use exact words otherwise")
            initial = ExactQ48State(profile, batch, width, (0,) * (batch * width * modes))
        if type(initial) is not ExactQ48State:
            raise TypeError("ExactQ48State required")
        if initial.shape != (batch, width, modes) or initial.profile.to_bytes() != profile.to_bytes():
            raise ValueError("exact carried-state shape or profile identity mismatch")
        words, drives, outputs = list(initial.words), drive.tolist(), []
        for step in range(length):
            for b in range(batch):
                for w in range(width):
                    z = round(drives[b][step][w] * SCALE)
                    for mode, (decay, gain) in enumerate(zip(profile.decay_words, profile.gain_words)):
                        index = (b * width + w) * modes + mode
                        q = words[index]
                        if q * decay + z * gain >= (MAX_STATE + 1) * SCALE:
                            raise ValueError("exact native memory next quantized state exceeds its bound")
                        updated = int(self._native_step(q, decay, z, gain))
                        self.native_calls += 1
                        if not 0 <= updated <= MAX_STATE:
                            raise RuntimeError("native memory returned an invalid state")
                        words[index] = updated
            # F64 conversion is only a readout view, never the next carried state.
            physical = torch.tensor(words, dtype=torch.float64).reshape(batch, width, modes) / SCALE
            output = (physical * self.weights).sum(dim=-1)
            if not bool(torch.isfinite(output).all()):
                raise ArithmeticError("exact memory weighted readout is nonfinite")
            outputs.append(output)
        return torch.stack(outputs, dim=1), ExactQ48State(profile, batch, width, tuple(words))
