"""Reconcile Monte Carlo sample moments with theoretical drifted clocks and censor brackets."""
import json
from pathlib import Path
import numpy as np
from scipy.stats import beta
from serial import S,censored_mass_bounds,exponent,interventions,terminal_times

def run():
    path=Path(__file__).resolve().parent
    main=json.loads((path/'results.json').read_bytes())
    order=json.loads((path/'order.json').read_bytes())
    weight=json.loads((path/'weights.json').read_bytes())
    u=np.array([.48,.62,.55]);w=np.array([.20,.20,-.35]);sig=np.array([.23,.35,.18])
    n=1000000;rng=np.random.default_rng(2704310);v=[]
    for a,b in interventions(u,w,sig,np.eye(3)):
        t=terminal_times(rng,a,b,n);y=np.exp(-t[:,None]*S)
        g=np.exp(-exponent(a,b,S))
        std=np.sqrt((np.exp(-exponent(a,b,2*S))-g*g)/n)
        v.append(float(np.max(abs((y.mean(0)-g)/std))))
        for h in [3.,12.]:
            yh=y*(t[:,None]<=h)
            lo,hi=censored_mass_bounds(a,b,h)
            lo2,hi2=censored_mass_bounds(a,b,h,65536)
            assert np.all(lo2>=lo-1e-10) and np.all(hi2<=hi+1e-10)
            empirical=yh.mean(0);se=yh.std(0)/np.sqrt(n)
            v.append(float(np.max(np.maximum(lo2-empirical,empirical-hi2)/se)))
    assert max(v)<6
    selected={}
    for case in ['mixed','rare']:
        selected[case]={}
        for mask in ['singleton','complement']:
            for budget in [512,32768]:
                row=main[case][f'{mask}/n{budget}/Hinf']
                nrep=row['replicates'];failed=nrep-row['successes']
                cp=[0 if not failed else beta.ppf(.025,failed,nrep-failed+1),
                    1 if failed==nrep else beta.ppf(.975,failed+1,nrep-failed)]
                selected[case][f'{mask}/{budget}']={'failures':failed,'replicates':nrep,'failure_CP95':cp}
    assert all(x['truth']==x['recovery'] for x in order['exact'])
    for x in weight['rows']:
        assert x['measured_paths']==x['paths_per_arm']*48*7
    return dict(independent_MC_paths_per_condition=n,conditions=7,max_standard_errors_against_closed_or_bracketed_values=max(v),
        finite_convolution_resolution_check='32768 to 65536, tighter upper/lower masses; tol 1e-10',
        selected_sampling_failure_intervals=selected)

if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
