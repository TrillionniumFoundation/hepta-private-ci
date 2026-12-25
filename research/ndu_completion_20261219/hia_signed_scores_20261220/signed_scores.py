"""Select finite binary32 continuation values with the retained HIA kernel.

The adapter preserves numeric order without a Q16 approximation. Callers must
round learned values to binary32 explicitly before passing them here. This is
an exact selector for supplied scores, not an estimator of continuation value.
"""

import ctypes
import hashlib
import math
from pathlib import Path
import platform
import struct


PROTOCOL = "finite-binary32-total-numeric-rank-high32-u32-cost-low32-v1"
ELF_SHA256 = "31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206"
U32_MAX = (1 << 32) - 1
SIGN = 1 << 31


def binary32_rank(score):
    """Return an unsigned rank of an already representable, finite F32 value.

    Both signed zeros receive one rank. Inexact conversion, overflow, underflow
    to a different value, NaNs and infinities are rejected. A float32 tensor's
    scalar ``item()`` / ``tolist()`` value meets this contract exactly.
    """
    if type(score) not in (float, int):
        raise ValueError("score must be a Python float or integer, excluding bool")
    try:
        value = float(score)
        if not math.isfinite(value):
            raise ValueError("score must be finite")
        raw = struct.pack("<f", value)
    except (OverflowError, struct.error) as exc:
        raise ValueError("score is outside finite binary32 range") from exc
    rounded = struct.unpack("<f", raw)[0]
    if not math.isfinite(rounded) or rounded != score:
        raise ValueError("score must already be exactly representable as binary32")
    bits = struct.unpack("<I", raw)[0] if rounded != 0 else 0
    return (bits ^ U32_MAX) if bits & SIGN else (bits ^ SIGN)


def pack_actions(scores, costs, budget, allowed):
    """Validate one to four scores and return the native scalar argument tuple.

    ``allowed`` contains only bits for the provided actions. Fees are known
    u32 amounts or valid conservative reservations in the caller's cost unit.
    The adapter does not infer feasibility, billing, STOP, or continuation Q.
    """
    scores, costs = tuple(scores), tuple(costs)
    count = len(scores)
    if not 1 <= count <= 4 or len(costs) != count:
        raise ValueError("one to four scores and matching costs are required")
    if type(budget) is not int or not 0 <= budget <= U32_MAX:
        raise ValueError("budget must be u32 without truncation")
    if type(allowed) is not int or not 0 <= allowed < (1 << count):
        raise ValueError("allowed mask must contain only provided action bits")
    if any(type(cost) is not int or not 0 <= cost <= U32_MAX for cost in costs):
        raise ValueError("costs must be u32 without truncation")
    words = [(binary32_rank(score) << 32) | cost for score, cost in zip(scores, costs)]
    return budget, allowed, *words, *([0] * (4 - count))


class NativeF32Selector:
    """Validated Python-to-HIA FFI for supplied signed finite F32 action values."""

    def __init__(self, image=None):
        if (platform.system() != "Linux" or platform.machine() != "x86_64"
                or ctypes.sizeof(ctypes.c_void_p) != 8):
            raise RuntimeError("retained HIA image requires Linux x86_64 LP64")
        if image is None:
            image = (Path(__file__).resolve().parents[1] / "hia_portfolio_kernel_20261220"
                     / "originals" / "native_image.elf.bin")
        image = Path(image).resolve()
        self.image_sha256 = hashlib.sha256(image.read_bytes()).hexdigest()
        if self.image_sha256 != ELF_SHA256:
            raise ValueError("retained HIA image identity mismatch")
        self._library = ctypes.CDLL(str(image))
        self._choose = self._library.choose
        self._choose.argtypes = [ctypes.c_uint32, ctypes.c_uint8] + [ctypes.c_uint64] * 4
        self._choose.restype = ctypes.c_uint32
        self.native_calls = 0

    def choose(self, scores, costs, budget, allowed):
        """Return the feasible maximizer, lowest index on a tie, or None.

        None means no feasible action; it never implicitly authorizes STOP.
        Every supplied score, including disabled actions, must satisfy the F32
        contract. Invalid inputs are rejected before crossing the native ABI.
        """
        scores, costs = tuple(scores), tuple(costs)
        arguments = pack_actions(scores, costs, budget, allowed)
        self.native_calls += 1
        result = int(self._choose(*arguments))
        legal = [index for index, cost in enumerate(costs)
                 if allowed & (1 << index) and cost <= budget]
        if result == 4:
            if legal:
                raise RuntimeError("native selector rejected feasible actions")
            return None
        if result not in legal:
            raise RuntimeError("native selector returned an infeasible action")
        return result
