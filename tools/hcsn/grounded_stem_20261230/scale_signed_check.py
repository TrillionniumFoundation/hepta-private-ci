"""Check the signed child's normalization bound with integer arithmetic.

This recomputes the projection from the verified source, including F32
rounding. Does not need checkpoint files, Torch, or a solver.
"""
from fractions import Fraction
import json
from pathlib import Path

import numpy as np

from . import scale_replay as r
from .scale_visit import SCALES


def norm_words(projection):
    r.require(projection.dtype == np.dtype("<f4"), "requires f32le")
    # Every finite single precision scalar is an integer times 2^(-149).
    total = 0
    for bits in projection.view("<u4").flat:
        val = int(bits)
        exponent = (val >> 23) & 255
        r.require(exponent != 255, "non-finite")
        mantissa = val & ((1 << 23) - 1)
        if exponent:
            mantissa = ((1 << 23) | mantissa) << (exponent - 1)
        total += mantissa * mantissa
    return total


def verify(scale):
    p = r.program_for(scale)
    spec = p.specs[0]
    r.require(spec.name == "input_projection.weight", "first tensor")
    m = p.fill(spec, 0, spec.numel).reshape(spec.shape)
    m[-2:] = 0
    m[-2, 0] = 1
    squared = norm_words(m)
    exact = Fraction(squared * 32, (1 << 298) * p.config.width)
    exact += Fraction.from_float(p.config.rms_eps)
    r.require(exact < 25, "RMS upper bound failed")
    return dict(projection_sha256=r.digest(m), square_sum_times_2pow298=str(squared),
                rms_square_bound_numerator=str(exact.numerator),
                rms_square_bound_denominator=str(exact.denominator),
                rms_square_strictly_below_25=bool(exact < 25))


if __name__ == "__main__":
    print(json.dumps(dict(scales={s: verify(s) for s in SCALES},
                          script_sha256=r.digest(Path(__file__).read_bytes())), indent=2))
