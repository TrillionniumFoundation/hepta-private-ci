"""Finite bound on the explicit 12-state observer, conditional on its two F64 core features."""
from fractions import Fraction as R
def budget(bits,n):
    if bits not in (10,28) or n not in (64,96,128):raise ValueError
    Q=1<<48
    u=R(1,1<<53)
    # Dynamic minimum component before truncation at the worst shift.
    m=R(20*(Q-1),1<<14)
    assert m>(1<<38)
    # Common exponents for nonzero switching. Independent for zero switching.
    integer=n*R(1,1<<38)+R(24,Q//2-1)
    rounded=2*integer/(1-integer)
    # Binary64, positive paths up to a common normalization. Also include
    # the final normalization sum over 24 terms and terminal subtraction.
    rel=R(1+0)+64*u
    error=rel**n-1
    binary=2*error/(1-error)+128*u
    denom=R(1<<14,Q//2-(1<<14)) if bits==28 else R(0)
    half=R(1,1<<(bits+1))
    delta=rounded+binary+denom+half
    # R rounds once after the two feature factors. A_F64 may be a few ulps >1.
    column=delta+half*(2+binary)+4*u
    # Upper bound on the F32 coefficient L1 is checked during binding.
    # Include binary64 products, two 60-wide dots, and subtraction.
    total=35*column+35*256*u
    cap=R(1,1<<(21 if bits==28 else 4))
    assert total<cap
    return dict(horizon=n,fraction=bits,observer_bound=float(rounded+binary),
                real_bound=float(total),upper=float(cap),
                margin_integer=int(cap*(1<<(bits+29))))
if __name__=="__main__":
    for n in (64,128):
        for bits in (28,10):print(budget(bits,n))
