"""Exact rational enclosure of the discrete oscillating and quiet modes at unit gain."""
from fractions import Fraction as Q
from math import ceil, floor, lcm
import json
from pathlib import Path
import sys

from implicit.cell import TABLE, step
from implicit.certify import bern, certificate, derivative, evaluate, forms, grid, pack, rest

A, B = Q(9,40), Q(27,4000)
MU, NU = A/(1+B), 2*B/(1+B)
NOISE = Q(5,10**7)
SCALE = 10**18
I0 = Q(1365366,10**7)
SLOPE = Q(44888,10**5)
WIDTH = Q(2,10**5)
CENTER, RADIUS = Q(8,100), Q(2,1000)
STRIPS = 20
LAGS = range(34,39)
REST_S, REST_H = Q(3,10000),Q(55,10**6)
PULSE_WIDTH = Q(2,100)
READ_ERROR, WRITE_ERROR = Q(7,1000),Q(4,10**7)
LEVEL = Q(145,10000)

POLY = [forms(i,row[:4],row[4:]) for i,row in enumerate(pack(TABLE))]
R0, C1, R1 = rest(POLY[2060])


def field(x):
    j = floor((x+Q(1,20)+8)*256)
    assert 0 <= j < len(POLY)
    t = (x-grid(j))*256
    k,r,dc,dr = (evaluate(row,t) for row in POLY[j])
    return x*k,r,dc,dr


def smooth():
    for i,(_,_,dc,dr) in enumerate(POLY):
        assert 1+A*min(bern(dc))+MU*min(bern(dr))>Q(895,1000)
        if grid(i+1)<-Q(6,10) or grid(i)>Q(3,10):
            continue
        left = grid(i+1)<=-Q(1,20)
        assert max(map(abs,bern(derivative(dc)))) <= (0 if left else Q(1,2))
        assert max(map(abs,bern(derivative(dr)))) <= (Q(14,10) if left else 10)


def quiet():
    # M makes the traceless part of DJ skew adjoint. Normalize so that |s| <= ||z||.
    a,b,c,d = -2*A*(C1+R1),2*A,2*B*R1,-2*B
    mid = (a-d)/2
    normalizer = -c-mid**2/b
    assert normalizer>0 and b>0
    norm2 = lambda x,y: (-c*x*x+2*mid*x*y+b*y*y)/normalizer
    det = (1-a/2)*(1-d/2)-b*c/4
    def inv(x,y):
        return ((1-d/2)*x+b*y/2)/det, (c*x/2+(1-a/2)*y)/det
    def mapped(x,y):
        return inv((1+a/2)*x+b*y/2,(1+d/2)*y+c*x/2)
    rate2 = ((1+a/2)*(1+d/2)-b*c/4)/det
    for x,y in ((1,0),(0,1),(1,1)):
        assert norm2(*mapped(x,y))==rate2*norm2(x,y)
    rate = Q(99839,100000)
    assert 0 < rate2 < rate**2
    coeff = Q(455,1000)
    for vector in ((2*A,0),(-2*A,2*B)):
        assert norm2(*inv(*vector)) < coeff**2
    # Coordinate projections of the normalized ellipse.
    radius = REST_S
    assert (-c/b)*radius**2 < REST_H**2
    upper = rate*radius+coeff*(NOISE+Q(21,4)*radius**2)
    assert upper<radius
    return dict(radius=float(radius), successor_upper=float(upper))


def integer(x):
    v = x*SCALE
    assert v.denominator==1
    return v.numerator


def linear(xx,xy):
    den = lcm(xx.denominator,xy.denominator)
    return int(xx*den),int(xy*den),den


def push(frame, drive=Q(0), noise=NOISE):
    # State set = (s,h)+sum_i [-1,1]*(X_i,Y_i)/SCALE. All errors rounded out.
    s,h,v = frame
    guess,_ = step(float(s),float(h),float(drive),.45,1.)
    m = Q(round((float(s)+guess)*.5*SCALE),SCALE)
    target = s+MU*h+A*drive
    # Rational correction fixes the proposal to the unique lower mesh point.
    for _ in range(5):
        C,r,dc,dr = field(m)
        gap = m+A*C+MU*r-target
        D = 1+A*dc+MU*dr
        assert D>Q(895,1000)
        if gap<=0:
            n = m+Q(1,SCALE)
            cn,rn,_,_ = field(n)
            if n+A*cn+MU*rn>target:
                break
        m = Q(floor((m-gap/D)*SCALE),SCALE)
    else:
        raise ArithmeticError("Could not certify rational center")
    residual = abs(gap)
    num,den = MU.numerator,MU.denominator
    spread = Q(sum(abs(den*x+num*y) for x,y in v),SCALE*den)
    rad = (spread+A*noise+residual)/Q(895,1000)
    assert m-rad>-Q(6,10) and m+rad<Q(3,10)
    left = m+rad<=-Q(1,20)
    lc,lr = (0,Q(14,10)) if left else (Q(1,2),10)
    err = (residual+(A*lc+MU*lr)*rad**2/2+A*noise)/D
    # Linear image of every old generator. Do not collapse correlations to a box.
    p,q,j = linear(2/D-1,2*MU/D)
    f,g,k = linear(NU*dr/D,1-NU+NU*dr*MU/D)
    w = [((p*x+q*y)//j,(f*x+g*y)//k) for x,y in v]
    # New midpoint error, including the current input and nonlinear Taylor remainder.
    w.append((floor(2*err*SCALE),floor(NU*dr*err*SCALE)))
    s1 = 2*m-s
    center = (1-NU)*h+NU*r
    h1 = Q(floor(center*SCALE),SCALE)
    # Each rounded generator contributes < 1 ulp per coordinate. h1 also rounded.
    w.extend([(len(w),0),(0,len(w)+1+ceil(NU*lr*rad**2*SCALE/2))])
    return s1,h1,w


def extent(frame):
    s,h,v = frame
    r = Q(sum(abs(x) for x,y in v),SCALE)
    return s-r,s+r


def offsets(frame):
    s,h,v = frame
    x = abs(s-CENTER)+Q(sum(abs(x) for x,y in v),SCALE)
    p,q = SLOPE.numerator,SLOPE.denominator
    y = abs(h-I0-SLOPE*(s-CENTER))+Q(sum(abs(q*y-p*x) for x,y in v),SCALE*q)
    return x,y


def verify_strip(i):
    half = RADIUS/STRIPS
    dx = -RADIUS+(2*i+1)*half
    cur = (CENTER+dx,I0+SLOPE*dx,[(integer(half),integer(half*SLOPE)),(0,integer(WIDTH))])
    contact = -Q(1,20)
    margins = []
    samples = []
    for t in range(152):
        lo,hi = extent(cur)
        samples.append(max(lo,-hi,Q(0)))
        if t<=60 or t>=113:
            assert lo>contact
        if 70<=t<=105:
            assert hi<contact
        if t in (150,151):
            x,y = offsets(cur)
            if x<RADIUS and y<WIDTH:
                return t,x,y,min(margins),samples
        nxt = push(cur)
        if 60<=t<70 or 105<=t<113:
            # Increment computed on the SAME noise symbols from one state to the next.
            old = cur[2]+[(0,0)]*(len(nxt[2])-len(cur[2]))
            bound = Q(sum(abs(x-u) for (x,_),(u,_) in zip(old,nxt[2])),SCALE)
            motion = (cur[0]-nxt[0])*(1 if t<70 else -1)
            assert motion>bound
            margins.append(motion-bound)
        cur = nxt
    raise AssertionError(("No validated return",i))


def launch():
    low_box = (Q(0),R0,[(integer(REST_S),0),(0,integer(REST_H))])
    frame = push(low_box,-Q(1,2),PULSE_WIDTH)
    assert extent(frame)[1] < -Q(1,20)
    for _ in range(102):
        frame = push(frame)
    x,y = offsets(frame)
    assert x<RADIUS and y<WIDTH
    return dict(steps=103, offset_s=float(x), offset_h=float(y))


def relay(first, second):
    """Direct analytic control. Both inputs are noisy normalized quotations."""
    power = ((first*first+second*second)/2)**12
    return -power/(2*(power+LEVEL**24))


def transmission(rows):
    pairs = {}
    for lag in LAGS:
        same,across = [],[]
        for *_,samples in rows:
            # If a pair spans two validated segments, its first sample is in
            # the last lag ticks. A pair never spans three segments.
            same.extend(max(x,y) for x,y in zip(samples,samples[lag:]))
            across.extend(samples[-1-lag:])
        assert min(same+across)>Q(32,1000)
        pairs[str(lag)] = [float(min(same)),float(min(across))]
    assert CENTER-RADIUS>Q(32,1000)  # also permits a single read at step 103
    low = REST_S/(1-REST_S)+READ_ERROR
    high = Q(32,1032)-READ_ERROR
    # Low: both magnitudes bounded. High: at least one lower bound.
    low_write = -relay(low,low)
    high_write = -relay(high,Q(0))
    assert low_write+WRITE_ERROR<NOISE
    assert high_write-WRITE_ERROR>Q(1,2)-PULSE_WIDTH and WRITE_ERROR<PULSE_WIDTH
    return dict(same_and_cross_min_abs_s=pairs,
                read_error=float(READ_ERROR),write_error=float(WRITE_ERROR),
                low_write_max=float(low_write),high_write_min=float(high_write))


def run():
    certificate()
    smooth()
    result = dict(noise=float(NOISE), quiet=quiet(), launch=launch())
    rows = [verify_strip(i) for i in range(STRIPS)]
    result.update(transmission=transmission(rows),strips=STRIPS, steps=[r[0] for r in rows],
                  max_offset_s=float(max(r[1] for r in rows)),
                  max_offset_h=float(max(r[2] for r in rows)),
                  min_motion=float(min(r[3] for r in rows)))
    return result


if __name__=="__main__":
    data = run()
    path = Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        path.write_text(json.dumps(data,indent=2)+"\n")
    else:
        assert data==json.loads(path.read_text())
    print(json.dumps(data,sort_keys=True))
