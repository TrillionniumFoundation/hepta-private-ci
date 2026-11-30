"""A uniform-bias lower bound valid for every statistic of m Bernoulli trials."""
import json
from pathlib import Path
import mpmath as mp
import numpy as np
from scipy.stats import binom

def lower(m):
    n=m+1
    lo,hi=mp.mpf('.015'),mp.mpf('.8')
    p=[(lo+hi)/2+(hi-lo)*mp.cos(mp.pi*j/n)/2 for j in range(n+1)]
    w=[(-1)**j*(mp.mpf('0.5') if j in (0,n) else mp.mpf(1))/n for j in range(n+1)]
    ann=max(abs(mp.fdot(w,[x**k for x in p])) for k in range(m+1))
    # g(p)=-Phi^{-1}(p/2)=sqrt(2)*erfinv(1-p).
    val=abs(mp.fdot(w,[mp.sqrt(2)*mp.erfinv(1-x) for x in p]))
    return val,ann
def main():
    out={}
    for m in (1,4,16,64,256):
        mp.mp.dps=90;a,res=lower(m)
        mp.mp.dps=130;b,res2=lower(m)
        out[m]=dict(lower_bound_numerical=mp.nstr(b,30),precision_change=mp.nstr(abs(a-b),8),
                    annihilation_residual_130digits=mp.nstr(res2,8))
    Path(__file__).with_name('bias_lower_bounds.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
