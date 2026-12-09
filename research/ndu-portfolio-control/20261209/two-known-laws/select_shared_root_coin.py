"""An exact, externally seeded initial lottery for a fixed pair of known empirical scenarios."""
from bisect import bisect_right
from fractions import Fraction
from itertools import accumulate, product
import json
from pathlib import Path

PROGRAMS = ((), ("text", "text", "text"))
OPTIONS = tuple((gain_audio, gain_text, program)
                for gain_audio, gain_text, program in product((1., .875), (.5, 1., 2.), PROGRAMS))
DENOMINATOR = 1 << 48

def select(risk_cap, uniform_48_bits, result_dir):
    """Select once before the first innovation. The caller owns an independent uniform 48-bit integer."""
    caps = {Fraction(13, 20): "CAP-13-20.json", Fraction(7, 10): "CAP-7-10.json"}
    cap = Fraction(str(risk_cap))
    if cap not in caps or type(uniform_48_bits) is not int or not 0 <= uniform_48_bits < DENOMINATOR:
        raise ValueError("A qualified cap and an integer in [0,2**48) are required")
    spec = json.loads((Path(result_dir)/caps[cap]).read_bytes())
    mass = spec["coin_numerators"]
    if (spec["rho"] != str(cap) or spec["coin_denominator"] != DENOMINATOR
            or len(mass) != 12 or any(type(n) is not int or n < 0 for n in mass)
            or sum(mass) != DENOMINATOR):
        raise ValueError("Invalid frozen mixture table")
    column = bisect_right(tuple(accumulate(mass)), uniform_48_bits)
    gain_audio, gain_text, actions = OPTIONS[column]
    return {"column": column, "gain": {"image": 1., "audio": gain_audio, "video": 1., "text": gain_text},
            "actions_in_order": (*actions, "stop")}
