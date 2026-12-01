"""Target the noisy mean rate using true recovery with both securities re-priced at each candidate."""
import json
from functools import lru_cache
from pathlib import Path
import sys
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq
from study import HOLD,UC,XMAX,native_time,simulations

D=1e-6

def run(root):
    sys.path.insert(0,str(root/'contract-edit'))
    from contract_edit import prices,smooth_contract
    @lru_cache(maxsize=None)
    def force(alpha,n=2001):
        cell,_=smooth_contract(alpha,premium=.08)
        knots=np.linspace(0,XMAX,n)
        def at(x):
            equity,loss=prices(cell,x)
            return x+.1*equity+.6*loss**2/(loss**2+.03**2)
        H=CubicSpline(knots,[at(x) for x in knots])
        return H,cell
    @lru_cache(maxsize=None)
    def rate(alpha):
        mean,_=native_time(force(alpha)[0],UC,D,16384)
        return 1/(HOLD+mean)
    base=rate(.6)
    upper,lower=rate(.599),rate(.601)
    probes=[]
    for a in [.599,.5995,.6,.6005,.601]:
        h=2e-6
        H,_=force(a)
        up=force(a+h)[0];down=force(a-h)[0]
        g=lambda x:(down(x)-up(x))/(2*h)
        mean,grad=native_time(H,UC,D,16384,g)
        rf=-grad/(HOLD+mean)**2
        rd=(rate(a+h)-rate(a-h))/(2*h)
        probes.append(dict(alpha=a,rate=rate(a),gradient_from_local_force=rf,
             finite_difference_of_full_rate=rd,relative_disagreement=abs(rf-rd)/abs(rf)))
    out=[]
    for k,ratio in enumerate([.90,1.,1.10]):
        desired=base*ratio
        a=brentq(lambda x:rate(x)-desired,.599,.601,xtol=1e-13)
        H,cell=force(a,6001)
        mean,_=native_time(H,UC,D,65536)
        pred=1/(HOLD+mean)
        sim=simulations(H,UC,D,ratio,.02,600,65121+k)
        sample_rate=1/(HOLD+sim['mean_active'])
        # This interval uses a CLT for the sample mean flight time and a monotone map.
        lower_rate=1/(HOLD+sim['mean_active']+1.96*sim['se'])
        upper_rate=1/(HOLD+sim['mean_active']-1.96*sim['se'])
        out.append(dict(target_ratio=ratio,target_rate=desired,recovery=a,coupon=cell.coupon,face=cell.face,boundary=cell.boundary,
            verified_rate=pred,relative_target_error=abs(pred/desired-1),simulation=sim,sample_rate=sample_rate,
            flight_mean_clt95_mapped_rate=[lower_rate,upper_rate]))
    return dict(D=D,u=UC,source_recovery=.6,source_rate=base,endpoint_rates=[upper,lower],sensitivity=probes,edits=out)

if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),indent=2,allow_nan=False))
