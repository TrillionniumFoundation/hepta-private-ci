"""Conditional binary64 proof for the locked implicit branch in sequence/root.cuh."""
from dataclasses import dataclass
from fractions import Fraction as Q
import hashlib
import json
from math import ceil
from pathlib import Path
import sys

from implicit import tube
from implicit.certify import bern, derivative
from implicit.cell import TABLE

ROOT = Path(__file__).resolve().parent.parent/"sequence"
SOURCE = ROOT/"root.cuh"
UNIT = Q(1,2**53)
PAD = Q(1,10**25)  # absolute allowance, also dominates underflow
LOCAL = Q(1,10**11)
S_BOUND,H_BOUND,U_BOUND = Q(61,100),Q(45,100),Q(53,100)
X_BOUND = Q(5)
LO,HI = Q(895,1000),Q(1291,1000)


def up(x):
    return ceil(x/PAD)*PAD


@dataclass(frozen=True)
class Bound:
    """Upper bounds for magnitude of exact quantity and absolute evaluation error."""
    value: Q
    error: Q = Q(0)

    def rounded(self):
        return Bound(up(self.value),up((1+UNIT)*self.error+UNIT*self.value+PAD))

    def __add__(self,b):  # covers either sign
        return Bound(self.value+b.value,self.error+b.error).rounded()

    def __mul__(self,b):
        err = self.value*b.error+self.error*(b.value+b.error)
        return Bound(self.value*b.value,err).rounded()

    def over(self,b):
        # Denominator has known exact positive value b.value, not only an upper bound.
        assert b.value>b.error
        v = self.value/b.value
        return Bound(v,(self.error+v*b.error)/(b.value-b.error)).rounded()


def literal(s):
    v = Q(s)
    return Bound(v,abs(Q(float(s))-v))


def arithmetic():
    # Exact effective table coordinate is shifted by the two rounded additions.
    x = Bound(X_BOUND)
    coord = (x+literal(".05"))+Bound(8)
    dz = coord.error
    assert dz<Q(3,10**15)
    # Scaling by 256 and local subtraction t - floor(t) are exact in this range.
    # Also check Bernstein derivative bounds over every cell before using them.
    for k,r,dc,dr in tube.POLY:
        for p,limit in zip((k,r,dc,dr),(Q(2,10),Q(1443,1000),Q(1,2),10)):
            assert max(map(abs,bern(derivative(p))))<limit
        assert max(map(abs,bern(r))) < Q(172,100)
        assert max(map(abs,bern(dc))) < Q(1287,1000)
        assert LO<1+tube.A*min(bern(dc))+tube.MU*min(bern(dr))
        assert 1+tube.A*max(bern(dc))+tube.MU*max(bern(dr))<HI
    coeff = [Bound(Q(float(v))) for v in abs(TABLE).max(axis=0)]
    t = Bound(1)

    def horner(a,b,c,d):
        y = a+t*(b+t*(c+t*d))
        dy = b+t*(Bound(2)*c+(Bound(3)*t)*d)
        return y,dy

    k,dk = horner(*coeff[:4])
    r,dr = horner(*coeff[4:])
    # Compare the implemented C=x*K(shifted) and C'=K(shifted)+x*K'(shifted) at x.
    cost = Bound(X_BOUND*Q(5,4),(x*k).error+X_BOUND*Q(2,10)*dz)
    risk = Bound(Q(172,100),(Bound(Q(3,2))*r).error+Q(1443,1000)*dz)
    dc = Bound(Q(1287,1000),(k+(x*Bound(256))*dk).error+Q(7,10)*dz)
    dr = Bound(Q(1443,1000),(Bound(384)*dr).error+10*dz)
    a = Bound(Q(1,2))*literal(".45")
    b = Bound(Q(1,2))*literal(".0135")
    den = Bound(1)+b
    s,h,u = Bound(S_BOUND),Bound(H_BOUND),Bound(U_BOUND)
    # Multiplication by rho=1 is exact.
    term = (risk+h).over(den)
    gap = (x+s)+a*(cost+term+u)
    slope = Bound(1)+a*(dc+dr.over(den))
    assert slope.error<LOCAL and gap.error<Q(7,10**15)
    tol = Q(float("3.e-14"))
    assert gap.error<tol
    # Induction: |root|<1, |trial|<=5. A Newton correction stays in |x|<5.
    assert S_BOUND+tube.A*(U_BOUND+H_BOUND+Q(172,100)) < 1+tube.A
    factor = max(HI/(LO-slope.error)-1,1-LO/(HI+slope.error))
    assert factor<Q(45,100)
    step_max = (6*HI+gap.error)/(LO-slope.error)
    round_newton = (x+Bound(step_max).rounded()).error
    assert 1+6*factor+gap.error/(LO-slope.error)+round_newton<X_BOUND
    # After x=s, at most one endpoint remains external. Every subsequent midpoint
    # is within (8.051+1)/2 of zero. There are 49 forced bisection trials, k=11..59.
    end = Q(8051,1000)
    assert max(abs(Q(-8.05)),abs(Q(7.95)))<end
    midpoint_round = UNIT*end+PAD
    assert (end+1)/2+midpoint_round<X_BOUND
    last = (end+S_BOUND)/2**49+2*midpoint_round
    final_gap = HI*last+gap.error
    assert final_gap<tol
    # root returns x and h+b*term. Final recurrence reflects both coordinates.
    miderr = (tol+gap.error)/LO
    slow_mid = h+b*term
    s1 = Bound(2)*x+s
    h1 = Bound(2)*slow_mid+h
    fast_error = s1.error+2*miderr
    slow_error = h1.error+tube.NU*Q(1443,1000)*miderr
    assert max(fast_error,slow_error,risk.error)<LOCAL
    record = dict(grid_shift=dz, C=cost.error, r=risk.error, dc=dc.error, dr=dr.error,
                  term=term.error, gap=gap.error, slope=slope.error, last_gap=final_gap,
                  root=miderr, fast=fast_error,slow=slow_error)
    # Upward-rounded display with scale 1e-18. Decisions above use rationals.
    return {key:ceil(value*10**18) for key,value in record.items()}


def identify():
    digest = hashlib.sha256(TABLE.astype("<f8").tobytes()).hexdigest()
    with (ROOT/"root.jsonl").open() as f:
        assert digest==json.loads(next(f))["table"]
    return dict(training_table=digest,root_cuh=hashlib.sha256(SOURCE.read_bytes()).hexdigest())


def domain(frame):
    s,h,v = frame
    assert abs(s)+Q(sum(abs(x) for x,y in v),tube.SCALE) <= S_BOUND
    assert abs(h)+Q(sum(abs(y) for x,y in v),tube.SCALE) <= H_BOUND


def push(frame, drive=Q(0), noise=tube.NOISE):
    domain(frame)
    assert abs(drive)+noise <= U_BOUND
    s,h,v = tube.push(frame,drive,noise)
    ticks = tube.integer(LOCAL)
    return s,h,v+[(ticks,0),(0,ticks)]


def quiet():
    tube.quiet()  # base real contraction, projection and linear-gain inequalities
    a,b,c,d = -2*tube.A*(tube.C1+tube.R1),2*tube.A,2*tube.B*tube.R1,-2*tube.B
    normalizer = -c-((a-d)/2)**2/b
    assert -c/normalizer < 2**2 and b/normalizer < 6**2
    rad = tube.REST_S
    real = Q(99839,100000)*rad+Q(455,1000)*(tube.NOISE+Q(21,4)*rad**2)
    assert real+8*LOCAL<rad
    assert 6*LOCAL < rad  # initial h=model(0).r is in the ellipse
    assert rad<S_BOUND and abs(tube.R0)+tube.REST_H<H_BOUND
    return float(real+8*LOCAL)


def launch():
    box = (Q(0),tube.R0,[(tube.integer(tube.REST_S),0),(0,tube.integer(tube.REST_H))])
    frame = push(box,-Q(1,2),tube.PULSE_WIDTH)
    assert tube.extent(frame)[1]<-Q(1,20)
    for _ in range(102):
        frame = push(frame)
    x,y = tube.offsets(frame)
    assert x<tube.RADIUS and y<tube.WIDTH
    return [float(x),float(y)]


def strip(index):
    half = tube.RADIUS/tube.STRIPS
    dx = -tube.RADIUS+(2*index+1)*half
    box = [(tube.integer(half),tube.integer(half*tube.SLOPE)),(0,tube.integer(tube.WIDTH))]
    frame = (tube.CENTER+dx,tube.I0+tube.SLOPE*dx,box)
    lows,motions = [],[]
    for t in range(152):
        lo,hi = tube.extent(frame)
        lows.append(max(Q(0),lo,-hi))
        if t<=60 or t>=113:
            assert lo>-Q(1,20)
        if 70<=t<=105:
            assert hi<-Q(1,20)
        if t>=150:
            x,y = tube.offsets(frame)
            if x<tube.RADIUS and y<tube.WIDTH:
                return t,x,y,min(motions),lows
        nxt = push(frame)
        if 60<=t<70 or 105<=t<113:
            pad = frame[2]+[(0,0)]*(len(nxt[2])-len(frame[2]))
            width = Q(sum(abs(a-b) for (a,_),(b,_) in zip(pad,nxt[2])),tube.SCALE)
            signed = (frame[0]-nxt[0])*(1 if t<70 else -1)
            assert signed>width
            motions.append(signed-width)
        frame = nxt
    raise AssertionError("No certified return")


def run():
    meta = identify()
    assert meta["root_cuh"]=="32d95b0f7d4b8dd42e9d3b20a5a0eba1e24839e701dfd2e40d173fccb4c8ff94"
    tube.certificate()
    tube.smooth()
    bounds = arithmetic()
    result = dict(source=meta,upper_in_1e18ths=bounds,local=float(LOCAL),
                  quiet_upper=quiet(),launch=launch())
    rows = [strip(i) for i in range(tube.STRIPS)]
    result.update(steps=[r[0] for r in rows],min_motion=float(min(r[3] for r in rows)),
                  max_s_offset=float(max(r[1] for r in rows)),max_h_offset=float(max(r[2] for r in rows)),
                  transmission=tube.transmission(rows))
    return result


if __name__=="__main__":
    data = run()
    dest = Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        dest.write_text(json.dumps(data,indent=2)+"\n")
    else:
        assert json.loads(dest.read_text())==data
    print(json.dumps(data,sort_keys=True))
