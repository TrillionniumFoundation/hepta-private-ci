"""Exact nested binary decoders with integer polynomial replacement."""
from bisect import bisect_right
from itertools import accumulate, product
import json, math, sys, time
from pathlib import Path

D = 32
PRICES = list(product((16,24,32),(0,1,2,4,8,16))) + [(0,2)]
DIMS = [1,2,3,4,5,6,7,8,9,12,16,24,32,48,64,96,128]


def replace_factor(coeff, old, new):
    """Replace (1+z^old) by (1+z^new) without interpolation or rounding."""
    assert old>0 and 0<=new<=old
    n=len(coeff)-old
    div=[]
    for i in range(n):
        div.append(coeff[i]-(div[i-old] if i>=old else 0))
    for i in range(n,len(coeff)):
        assert coeff[i]==(div[i-old] if 0<=i-old<n else 0)
    assert min(div)>=0
    after=div+[0]*new
    for i,x in enumerate(div):after[i+new]+=x
    return after


def scan(d,p,fees):
    w0,w1,w2=2*D,2*D-p,2*D-2*p
    g=math.gcd(w0,math.gcd(w1,w2))
    h0,h1,h2=w0//g,w1//g,w2//g
    n=2**d
    base=[0]*(h0*d+1)
    for i in range(d+1):base[h0*i]=math.comb(d,i)
    best={};number=0
    for b in range(d+1):
        if b:base=replace_factor(base,h0,h1)
        poly=base
        for a in range(b+1):
            if a:poly=replace_factor(poly,h1,h2)
            total=(d-b)*h0+(b-a)*h1+a*h2
            assert len(poly)==total+1
            mass=list(accumulate(poly))
            first=list(accumulate(i*m for i,m in enumerate(poly)))
            assert mass[-1]==n and 2*first[-1]==n*total
            for fee in fees:
                shift=(2*fee-p)*(a-b)
                end=(g*total-shift)//(2*g)
                if end<0:m=h=0
                else:
                    j=min(end,total);m=mass[j];h=first[j]
                abs_sum=shift*n-2*((shift-g*total)*m+2*g*h)
                num=(2*D*d+(2*fee-p)*(a+b))*n-abs_sum
                assert num%4==0 and num>=0
                risk=num//4; reads=a*m+b*(n-m)
                row=(risk,reads,a,b,n-m)
                if fee not in best or row[:4]<best[fee][:4]:best[fee]=row
            number+=1
    assert number==(d+1)*(d+2)//2
    return [dict(d=d,availability=p,fee=f,total_risk=x[0],total_attempts=x[1],
                 smaller_read=x[2],larger_read=x[3],message1_words=x[4],pairs=number)
            for f,x in best.items()]


def main():
    start,cpu=time.monotonic(),time.process_time();rows=[]
    for d in DIMS:
        for p in [16,24,32,0]:rows+=scan(d,p,[f for a,f in PRICES if a==p])
    assert len(rows)==len(DIMS)*len(PRICES)
    out=dict(dims=DIMS,price_grid=PRICES,rows=rows,distinct_masks_evaluated=sum((d+1)*(d+2)//2 for d in DIMS),
             risk_and_read_price_evaluations=sum(r["pairs"] for r in rows),
             wall=time.monotonic()-start,cpu=time.process_time()-cpu,python=sys.version)
    Path("nested-spectrum.json").write_text(json.dumps(out,separators=(",",":"),sort_keys=True)+"\n")
    print("nested",len(rows),out["risk_and_read_price_evaluations"],out["wall"],flush=True)


if __name__=="__main__":main()
