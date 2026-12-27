"""A tight 99-bit static theorem and explicit 671-bit unrestricted construction.

These are target-informed encoders for an artificial binary-output subproblem.
Do not call them from a deployed historical predictor.
"""
from fractions import Fraction as F
from math import comb, factorial
from pathlib import Path
import json
import sys
from packing import LIMIT


def exp_bounds(x):
    if not F(0)<=x<=F(1):
        raise ValueError("Taylor argument outside [0,1]")
    lo = sum((-x)**i/factorial(i) for i in range(16))
    return lo,lo+x**16/factorial(16)


def bits(n, k):
    if type(n)!=int or not 0<=n<(1<<k):
        raise ValueError("invalid unsigned codeword")
    return n


def static_code(frame):
    return bits(frame,100)>>1


def static_draw(code,coin):
    image = 2*bits(code,99)+bits(coin,1)
    return image,sum(image<<(100*i) for i in range(6))


# Positions 1,2,4,...,64 supply the seven parity bits in a 127-position block.
DATA = tuple(k for k in range(1,128) if k&(k-1))
assert len(DATA)==120


def syndrome(word):
    value = 0
    while word:
        value ^= (word & -word).bit_length()
        word &= word-1
    return value


def encode_block(word):
    s = syndrome(bits(word,127))
    if s:
        word ^= 1<<(s-1)
    assert syndrome(word)==0
    return sum(((word>>(k-1))&1)<<j for j,k in enumerate(DATA))


def decode_block(code):
    bits(code,120)
    word = sum(((code>>j)&1)<<(k-1) for j,k in enumerate(DATA))
    s = syndrome(word)
    for j in range(7):
        if (s>>j)&1:
            word |= 1<<((1<<j)-1)
    assert syndrome(word)==0
    return word


def encode(still, video):
    code = bits(still,100)
    bits(video,600)
    for k in range(4):
        word = (video>>(127*k))&((1<<127)-1)
        code |= encode_block(word)<<(100+120*k)
    # The final video bit has no representation in the message.
    code |= ((video>>508)&((1<<91)-1))<<580
    return bits(code,671)


def draw(code,coin):
    bits(code,671)
    still = code & ((1<<100)-1)
    video = ((code>>580)<<508)|(bits(coin,1)<<599)
    for k in range(4):
        block = (code>>(100+120*k))&((1<<120)-1)
        video |= decode_block(block)<<(127*k)
    return still,video


def certificate(image,motion):
    u,v = 1/(400*image),1/(2400*motion)
    a,b = exp_bounds(F(1,4))
    k0,k1 = (1+3*a)/4,(1+3*b)/4
    z = u+6*v
    one = exp_bounds(z)
    two = exp_bounds(2*z)
    d1 = 2*k0*(1-one[1])
    d2 = 2*k0*(1-two[1])
    alpha = F(21,50)
    # Place weight alpha at the two far endpoints of any triple.
    triple = 2*alpha*(1-2*alpha)*d1+alpha*alpha*d2
    cover = k1*(1-one[0])/2
    assert triple>LIMIT and cover<=LIMIT
    # Any two sufficiently distant words force radius above threshold.
    assert u>=v
    pair = k0*(1-exp_bounds(25*v)[1])/2
    assert pair>LIMIT
    # Parity split and polynomial dimension bound, explained in channel.md.
    size = 2*sum(comb(700,j) for j in range(13))
    lower = (((1<<700)+size-1)//size-1).bit_length()
    # Uniform on any successful fiber, the mean weighted Hamming distance
    # is small. See channel.md for the tangent entropy bound.
    assert u>=6*v
    mean_bound = LIMIT*24/(k0*(1-exp_bounds(24*v)[1]))
    p0 = F(103,10_000)
    assert mean_bound<1200*p0*(1-p0) and (1-p0)/p0>64
    # H(video) <= 600 h_2(p0) - 18 sum q_image < 49.9 - 18 sum q_image.
    # 600/10000 = 3/50. Clear the log inequality using integers.
    numerator = 10_000**10_000
    denominator = 103**103*9897**9897
    assert numerator**3 < (1<<2495)*denominator**3
    assert F(499,10)+F(200,1<<18) < 50
    # Each successful fiber contains strictly fewer than 2^50 targets.
    fiber_lower = 651
    # A posterior row sum bound for arbitrary stochastic encoders. The
    # threshold ten times v includes distances of up to nine video pixels.
    t0,t1 = exp_bounds(10*v)
    width = F(0)
    for j in range(101):
        for k in range(10):
            h = j*u+k*v
            if h<10*v:
                width += comb(100,j)*comb(600,k)*(exp_bounds(h)[1]-t0)
    coefficient = (1-t1-LIMIT/k0)/width
    assert coefficient>0
    needed = coefficient*(1<<700)
    mean_bits = ((needed.numerator-1)//needed.denominator).bit_length()
    t = (1+exp_bounds(v)[0])/2
    g = 2*exp_bounds(4*v)[0]-1
    assert g>0
    guarantee = k1*(1-t*g)
    assert guarantee<=LIMIT
    return dict(limit=str(LIMIT),static=dict(triple_lower=float(triple),
                two_upper=float(cover),exact_bits=99),free=dict(
                hamming_25_lower=float(pair),max_targets_per_prediction=str(size),
                rank_bits_lower=lower, mean_distance_upper=float(mean_bound),
                mean_bits_lower=mean_bits,bits_lower=fiber_lower,bits_upper=671,H_upper=float(guarantee)),
                taylor_orders=[15,16])


def main():
    p = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name("packing_bounds.json")
    raw = json.loads(p.read_text())["training_scales"]["variance"]
    return certificate(*map(F,raw))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("enable checks")
    print(json.dumps(main(),indent=2))
