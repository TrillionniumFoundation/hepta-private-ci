"""Checked ABI for the HIA two-purchase decision. A mask is also its debited cost."""

import ctypes
import hashlib
import math
from pathlib import Path

SCALE = 1 << 23
OFFSET = 1 << 31
LIMIT = (1 << 32) - 1
DENY = 255


def quantize(logit):
    if type(logit) not in (float, int) or not math.isfinite(logit) or abs(logit) > 256:
        raise ValueError("invalid logit")
    wire = OFFSET + round(logit * SCALE)
    if not 0 <= wire <= LIMIT:
        raise ValueError("quantization overflow")
    return wire


def reference(stop, a, v, held, credits, valid):
    if held > 3 or held + credits != 3 or valid != 1:
        return DENY
    scores = [stop, a, v]
    legal = [i for i in range(3) if (i & held) == 0 and i <= credits]
    action = max(legal, key=lambda i: scores[i])
    return ((held | action) << 2) + action


class Order:
    def __init__(self, path, digest):
        image = Path(path).resolve(strict=True)
        if hashlib.sha256(image.read_bytes()).hexdigest() != digest:
            raise ValueError("unrecognized image")
        self.lib = ctypes.CDLL(str(image))
        self.call = self.lib.order
        self.call.argtypes = [ctypes.c_uint32] * 3 + [ctypes.c_uint8] * 3
        self.call.restype = ctypes.c_uint8

    def __call__(self, stop, a, v, held, credits, valid):
        if any(type(x) is not int or x < 0 or x > LIMIT for x in (stop, a, v)) or any(
            type(x) is not int or x < 0 or x > 255 for x in (held, credits, valid)
        ):
            raise ValueError("outside wire domain")
        return self.call(stop, a, v, held, credits, valid)

    def decide(self, logits, held, credits):
        # Unavailable columns get a sentinel but must be excluded by the native
        # function regardless of their value. The broker separately owns debits.
        if held == 0 and len(logits) == 3:
            packed = list(map(quantize, logits))
        elif held in (1, 2) and len(logits) == 2:
            packed = [quantize(logits[0]), LIMIT, LIMIT]
            packed[3 - held] = quantize(logits[1])
        elif held == 3 and len(logits) == 1:
            packed = [quantize(logits[0]), LIMIT, LIMIT]
        else:
            raise ValueError("wire shape")
        word = self(*packed, held, credits, 1)
        if word == DENY:
            raise ValueError("inconsistent budget")
        action = word & 3
        new = word >> 2
        if action == 3 or action & held or action > credits or new != held | action:
            raise ValueError("inconsistent action")
        return action, new
