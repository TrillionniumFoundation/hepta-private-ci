"""Exact balanced accuracy ceilings on matched stationary / final reversal experiments."""
from fractions import Fraction as F
from math import comb
import json

def oracle(p,k,retain):
    # Grant the original hidden sign to the classifier. The only informative samples are the last k.
    rows=[(F(comb(k,i))*(1-p)**i*p**(k-i),F(comb(k,i))*p**i*(1-p)**(k-i)) for i in range(k+1)]
    assert sum(w for w,_ in rows)==sum(w for _,w in rows)==1 and F(0)<=retain<=1
    # i counts agreements with the flipped sign. Under stationarity this has prob. 1-p per trial.
    cap=1-retain
    power=F(0)
    for cost,gain in reversed(rows):
        used=min(cap,cost)
        power+=gain*used/cost
        cap-=used
    assert cap==0
    joint=sum(max(a,b) for a,b in rows)/2
    assert joint==sum(b for _,b in rows[k//2+1:])+(0 if k%2 else rows[k//2][1]/2)
    return dict(balanced=str(joint),maximum=float(joint),reversal=str(power),reversal_limit=float(power))
def table():
    return {str(p):{str(k):oracle(p,k,F(9,10)) for k in [1,2,4,8,12,16,24]}
            for p in (F(3,5),F(13,20),F(7,10),F(4,5))}
if __name__=='__main__':print(json.dumps(table(),indent=1,sort_keys=True))
