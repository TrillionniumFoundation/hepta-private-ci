"""An exact information bound for the unrestricted digital-output problem.

No natural-image or CREMA-D realization is presumed. Binary stills and videos
are mathematical alternatives at identical non-target inputs. Audio stays fixed.
"""
from fractions import Fraction as F
from math import comb
import sys
import json
from pathlib import Path

LIMIT = F("0.2595760995175796")


def static_code():
    """Construct and directly check a 100 by 100 sign matrix, then add opposites."""
    # Index coordinates by pairs in F7^2. Form the conference construction using
    # the character of the norm a^2+b^2 in F7. Orthogonality is checked below.
    def character(i,j):
        if i==j:
            return 0
        if i==49 or j==49:
            return 1
        x = ((i//7-j//7)**2+(i%7-j%7)**2)%7
        return 1 if x in (1,2,4) else -1
    words = []
    for side in (0,1):
        for i in range(50):
            row = []
            for half in (0,1):
                for j in range(50):
                    a = character(i,j)
                    if half==side:
                        x = (a+int(i==j))*(1-2*side)
                    else:
                        x = a-int(i==j)
                    assert x in (-1,1)
                    row.append(x>0)
            word = sum(1<<k for k,val in enumerate(row) if val)
            words.extend([word,word^((1<<100)-1)])
    assert len(set(words))==200
    assert min((x^y).bit_count() for i,x in enumerate(words) for y in words[:i])==50
    return words


def constants():
    # Taylor with alternating remainder at -1/4. Use e^1 >= 65/24.
    x = F(1,4)
    base = (1+3*(1-x+x*x/2-x**3/6))/4
    factor = 1-F(24,65)
    floor = base*factor/2
    assert floor>LIMIT
    return dict(radius_sq_lower=str(floor), limit=str(LIMIT),
                margin=str(floor-LIMIT), decimal=float(floor))


def packing(dim, volume, examples=1):
    # A maximal packing covers the cube by the excluded *open* balls.
    n = max(examples,((1<<dim)+volume-1)//volume)
    return dict(dimension=dim,volume=str(volume),number_lower=str(n),
                fixed_width_bits=(n-1).bit_length())


def certificate(image,video):
    assert 0<image<=F(1,4) and 0<video<=F(1,4)
    # Weighted Hamming exponents of the still and the 6-frame trajectory.
    u,v = 1/(400*image),1/(2400*video)
    still = len(static_code())
    assert 50*(u+6*v)>=1
    fixed = sum(comb(100,k) for k in range(101) if k*(u+6*v)<1)
    partial = [1]
    for k in range(1,601):
        partial.append(partial[-1]+comb(600,k))
    sphere = 0
    for i in range(101):
        if i*u>=1:
            break
        a = (1-i*u)/v
        k = min(600,(a.numerator-1)//a.denominator)
        sphere += comb(100,i)*partial[k]
    return dict(variance=[str(image),str(video)],explicit_code=still,
                same_still_all_frames=packing(100,fixed,still),
                separate_binary_frames=packing(700,sphere,still))


def run(cache=None):
    report = dict(proof=constants(), variance_cap=certificate(F(1,4),F(1,4)))
    if cache:
        from history import m,c
        from bounds import scales,LEVEL
        assert LEVEL==LIMIT
        inputs,_ = m.load_cache(cache)
        raw = scales(c.groups(inputs[0])[2])
        # V10 exact scales are in byte-squared units.
        report["training_scales"] = certificate(raw[2]/(255**2), raw[3]/(255**2))
    return report


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("enable checks")
    print(json.dumps(run(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
