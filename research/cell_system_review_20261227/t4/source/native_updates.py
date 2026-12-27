"""Frozen-image research updates; this is not a production execution provider."""
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent/"native_reference"))
from prepare import plasticity_delta, S, MIN, MAX
from qualify_native import sealed_image

class NativeUpdates:
    def __init__(self, protocol):
        self.protocol=protocol
        self.fd=sealed_image(Path(__file__).resolve().parent/"native_reference/program.elf",
                             protocol["native_image_sha256"])
        self.library=ctypes.CDLL(f"/proc/self/fd/{self.fd}",mode=os.RTLD_LOCAL|os.RTLD_NOW)
        self.function=self.library.plasticity_delta
        self.function.argtypes=[ctypes.c_int64]*6
        self.function.restype=ctypes.c_int64
        self.calls=0
        self.trace=hashlib.sha256()
    def delta(self, gradient):
        if not math.isfinite(gradient):
            raise ValueError("Nonfinite gradient")
        if abs(gradient)>self.protocol["gradient_absolute_limit"]:
            raise ValueError("Gradient exceeds this finite-model arithmetic bound")
        raw=round(gradient*S)
        if not MIN<=raw<=MAX:
            raise OverflowError("Gradient outside signed Q32 input range")
        bound=self.protocol["delta_bound_q32"]
        args=(raw,-S,self.protocol["learning_rate_q32"],S,-bound,bound)
        expected=plasticity_delta(*args)
        actual=int(self.function(*args))
        if actual!=expected:
            raise AssertionError("Native update differs from integer contract")
        self.calls+=1
        self.trace.update((json.dumps([list(args),actual],separators=(",",":"))+"\n").encode())
        return actual
    def receipt(self):
        return {"image_sha256":self.protocol["native_image_sha256"],
                "calls":self.calls,"mismatches":0,"trace_sha256":self.trace.hexdigest(),
                "loading":"sealed memfd; RTLD_LOCAL|RTLD_NOW; bounded research child",
                "production_owner_or_adoption_authority":False}
    def close(self):
        os.close(self.fd)
