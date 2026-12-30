"""A uniform binary significant-precision threshold for the 41 fixed readout slots.
Only the terminal 41 coefficients are variable. Arithmetic and gate assumptions
are those in mq_clock_cert. No input examples or measurements used for design.
"""
from pathlib import Path
from fractions import Fraction as F
from math import isqrt
from functools import lru_cache
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_clock_cert as q
from mq_clock_cert import I,COST,SPECS,require,U,gamma

def reciprocal_scale(layers):
    # For these layer counts 1/sqrt(L) belongs to [1/8,1/4), spacing 2^-26.
    n=isqrt((1<<52)//layers)
    if (2*n+1)**2*layers < (1<<54):n+=1
    require((2*n-1)**2*layers < (1<<54) < (2*n+1)**2*layers,'RN scale')
    a=F(n,1<<26)
    require(F(1,8)<a<F(1,4),'exponent')
    return a

def quantize(z,p):
    # Closest point of the unbounded-exponent p-significand-bit binary lattice.
    if z==0:return F(0)
    x=abs(z);e=x.numerator.bit_length()-x.denominator.bit_length()
    if F(2)**e>x:e-=1
    step=F(2)**(e-p+1)
    require(F(2)**e<=x<F(2)**(e+1),'binade')
    answer=round(x/step)*step
    return answer if z>0 else -answer

def design(width,layers):
    q.FP=True
    waves=q.wave(q.block(I(-100,-31)),q.block(I(31,33)))
    nominal=[(f.l+f.h)/2 for f in waves]
    r=nominal[-1]
    d=[s-r for s in nominal[:4] for _ in COST]
    c=COST*4
    a=reciprocal_scale(layers)
    M=max(v.amp() for v in waves)
    radius=max(v.width()/2 for v in waves)
    # Readout scale may differ by <=3u relative to a. Weighted rounding
    # accounts for the 41 active terms and final scale, in arbitrary order.
    eps=radius+M*(3*U+(1+3*U)*gamma(42))
    tiny=F(1,10**28)
    delta=min(d);A=sum(abs(v)/t for t,v in zip(d,c))
    # If all 2^40 round correctly, nominal residual range H<=1+2*(eps*W+tiny).
    # Data-weight norm <=A+H/delta. All-zero test bounds reference magnitude.
    # W includes both data and reference weights, scaled by a.
    gain=eps*(4/delta+1/abs(r))
    require(gain<1,'finite gain')
    cap=(2*(A+(1+2*tiny)/delta)+(F(1,2)+tiny)/abs(r))/(1-gain)
    span_cap=1+2*(eps*cap+tiny)
    slope=[F(v)/(a*t) for t,v in zip(d,c)]
    def spread(data):return sum(abs(a*t*w-v) for w,t,v in zip(data,d,c,strict=True))
    def center(data,ref):
        return a*r*(sum(data)+ref)+sum(a*t*w-v for w,t,v in zip(data,d,c,strict=True))/2
    min8=spread([quantize(x,8) for x in slope])
    require(min8>span_cap,'8-bit impossibility')
    data=[quantize(x,9) for x in slope]
    ref=quantize(-center(data,0)/(a*r),9)
    def error(data):
        W=a*(sum(map(abs,data))+abs(ref))
        return abs(center(data,ref))+spread(data)/2+eps*W+tiny
    uncorrected=error(data)
    # One analytic midpoint adjustment. No iteration, search, or fitting.
    data[0]=quantize(data[0]-center(data,ref)/(a*(r+d[0]/2)),9)
    robust=error(data)
    require(robust<F(1,2),'9-bit sufficiency')
    weights=data+[ref]
    require(all(quantize(x,9)==x and F(1,1000)<abs(x)<2**14 for x in weights),'encodable')
    return dict(width=width,layers=layers,scale=float(a),max_wave_radius=float(radius),
                epsilon=float(eps),necessary_l1_cap=float(cap),necessary_span_cap=float(span_cap),
                minimum_8bit_span=float(min8),infeasibility_gap=float(min8-span_cap),
                uncorrected_9bit_bound=float(uncorrected),corrected_9bit_bound=float(robust),
                corrected_9bit_span=float(spread(data)),corrected_9bit_center=float(center(data,ref)),
                weights=[float(x) for x in weights])

@lru_cache(None)
def fine(x):
    # Alternating Taylor on [-1,0] then exact interval squaring. Used only
    # for the strict all-off counterexample in real arithmetic.
    m=0
    while x<-1:x/=2;m+=1
    require(-1<=x<=0,'Taylor range')
    total=term=F(1)
    for n in range(1,49):
        term=term*x/n;total+=term
    lo,hi=q.down(total+term*x/49),q.up(total)
    for _ in range(m):
        lo,hi=q.down(lo*lo),q.up(hi*hi)
    return lo,hi

def finite_real():
    before,exp=q.FP,q.enclosure
    try:
        q.FP=False;q.enclosure=fine
        off=q.block(I(-32));deep=q.block(I(-96));on=q.block(I(32))
        tap=q.wave(off,on);score=I(0)
        for j in range(4):
            b=r=I(F(1,2))
            for t in range(5):
                db,g,rb,da,ra=off if t==j else deep
                b,r=db*b+g*r+rb,da*r+ra
            delta=tap[j]-tap[-1]
            score+=sum(COST)*(6*(b-F(3,8))-tap[-1])/delta
        require(-F(1,10**9)<score.l<=score.h<0,'nonzero real bias')
        return dict(mask=[0]*4,target=0,error=score.display())
    finally:q.FP=before;q.enclosure=exp

def main():
    return dict(real_finite_drive=finite_real(),precision={str(w):design(w,l) for w,l in SPECS})
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
