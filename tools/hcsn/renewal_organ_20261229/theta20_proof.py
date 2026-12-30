"""Enclose every discrete erfcx tap using directed integers only. No numerical library."""
from pathlib import Path
from math import isqrt
import struct,base64,zlib,json
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
B=1<<240
Q=1<<20
S=1<<38
def check(ok):
    if not ok:raise ArithmeticError('interval')
def up(x,y):return -((-x)//y)
def mul(x,y):
    check(0<=x[0]<=x[1] and 0<=y[0]<=y[1])
    return x[0]*y[0]//B,up(x[1]*y[1],B)
def atan(d):
    lo=hi=0
    for k in range(64):
        n=(2*k+1)*d**(2*k+1)
        f=(-B if k%2 else B)
        lo+=f//n
        hi+=up(f,n)
    return lo,hi+up(B,129*d**129)
def pi():
    a,b=atan(5)
    c,d=atan(239)
    return (16*a-4*d,16*b-4*c)
PI=pi()
def sqrt_pi_ratio(p,q):
    # B sqrt(p / (q pi)).
    lo=isqrt(p*B**3//(q*PI[1]))
    hi=isqrt(p*B**3//(q*PI[0]))+1
    return lo,hi
def series(k,twice):
    # e^(k/4), or the power series for the integral of e^(k(1-t^2)/4).
    a=b=l=h=B
    for j in range(1,321):
        d=(4*j+2) if twice else 4*j
        a=a*k//d
        b=up(b*k,d)
        l+=a
        h+=b
    # Next ratio and all later ratios < 1/4 for k < 256.
    return l,h+up(b,3)
def kernel(k):
    if k==0:return B,B
    if k<256:
        a,b=series(k,False)
        c,d=mul(sqrt_pi_ratio(k,1),series(k,True))
        return a-d,b-c
    # Expand exp(-u^2/k) through term 23 and bracket with term 24.
    a=b=l=h=B
    for j in range(1,25):
        factor=2*(2*j-1)
        a=a*factor//k
        b=up(b*factor,k)
        if j==24:h+=b
        elif j%2:l-=b;h-=a
        else:l+=a;h+=b
    return mul(sqrt_pi_ratio(4,k),(l,h))
def prove():
    table=json.loads((ROOT/'weights'/'film_theta.json').read_bytes())
    raw=zlib.decompress(base64.b64decode(table['data'],validate=True))
    pin=sha256(raw).hexdigest()
    check(pin=='ccb862b7cf470419b12cdf1d50cbbaa473280061ead5d30a21e9d689cc0a80bc')
    w=struct.unpack('<4096q',raw)
    check(min(w)>=0 and sum(w)<S)
    lo=hi=uncertainty=0
    a,b=kernel(0)
    check(3*B<PI[0]<=PI[1]<4*B)
    for i,t in enumerate(w):
        c,d=kernel(i+1)
        check(0<c<=d<a<=b<=B)
        left=(a-d)//2+(B//2 if i==0 else 0)
        right=up(b-c,2)+(B//2 if i==0 else 0)
        f=t*(B//S)
        check(0<=left<=right)
        lo+=max(0,left-f,f-right)
        hi+=max(abs(f-left),abs(f-right))
        uncertainty+=right-left
        a,b=c,d
    # Each quantization introduces at most half a Q20 step. Positive taps sum <1.
    error=3*hi+B//Q
    check(error*10**9<1214*B)
    def enclose(l,h):
        unit=10**20
        return [l*unit//B,up(h*unit,B)]
    return dict(proof=sha256(Path(__file__).read_bytes()).hexdigest(),sha256=pin,precision=240,
          discrete_kernel_samples=4097,taps=4096,mass=sum(w),minimum=min(w),L1_times_1e20=enclose(lo,hi),
          output_upper_times_1e20=up(error*10**20,B),interval_width_times_1e20=up(uncertainty*10**20,B),
          max_accumulator=(1<<61)+(1<<37)+3*Q*sum(w))
if __name__=='__main__':
    print(json.dumps(prove(),sort_keys=True,indent=1))
