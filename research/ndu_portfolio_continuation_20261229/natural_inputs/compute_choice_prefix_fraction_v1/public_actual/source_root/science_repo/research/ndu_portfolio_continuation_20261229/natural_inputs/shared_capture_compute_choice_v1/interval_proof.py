"""Shared exact inequality algebra. Callers must prove the stated coupled bounds."""
from fractions import Fraction
from .choice_contract import Unsupported,exact_profile

def difference_bounds(delta_lower,delta_upper,fee_changes):
    profile=exact_profile()
    d,c=profile["d"],profile["C"]
    if (type(delta_lower) is not Fraction or type(delta_upper) is not Fraction
            or not 0 <= delta_lower <= delta_upper <= profile["M"]
            or type(fee_changes) is not tuple or len(fee_changes)!=8
            or any(type(a) is not Fraction or abs(a)>profile["R"] for a in fee_changes)):
        raise Unsupported("coupled nonnegative terminal bound and eight exact fee differences")
    lower=d**8*delta_lower
    upper=c**8*delta_upper
    for slot,change in enumerate(fee_changes):
        lower+=d**(slot+1)*max(-change,0)-c**(slot+1)*max(change,0)
        upper+=c**(slot+1)*max(-change,0)-d**(slot+1)*max(change,0)
    if lower>upper:raise Unsupported("ordered inequality endpoints")
    return lower,upper
