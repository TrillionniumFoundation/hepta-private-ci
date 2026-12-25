"""Consequences of a separated packing for mean risk and adaptive feedback."""
from fractions import Fraction as F
import json
import sys
from pathlib import Path
from packing import LIMIT, constants


def ceiling(x):
    return (x.numerator+x.denominator-1)//x.denominator


def certificate(n):
    if type(n)!=int or n<2:
        raise ValueError("nontrivial packing required")
    distance = 2*F(constants()["radius_sq_lower"])
    no_signal = distance*F(n-1,n)
    count = ceiling(n*(1-LIMIT/distance))
    reliability = ceiling(F(95,100)*n)
    return dict(count_lower=str(n), no_signal_min_mean=float(no_signal),
                messages_for_mean=str(count), fixed_width_for_mean=(count-1).bit_length(),
                messages_for_95_percent=str(reliability),
                fixed_width_for_95_percent=(reliability-1).bit_length())


def run(data):
    assert data["proof"]==constants()
    out = dict(explicit=certificate(data["variance_cap"]["explicit_code"]))
    if "training_scales" in data:
        for name in ("same_still_all_frames","separate_binary_frames"):
            out[name] = certificate(int(data["training_scales"][name]["number_lower"]))
    return out


if __name__=="__main__":
    src = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name("packing_bounds.json")
    print(json.dumps(run(json.loads(src.read_text())),indent=2))
