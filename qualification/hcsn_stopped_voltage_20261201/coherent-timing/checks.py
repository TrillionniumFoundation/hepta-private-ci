"""Auxiliary training robustness and pooled late-event calibration arithmetic."""
from pathlib import Path
from types import SimpleNamespace
import json,sys
import numpy as np
from study import fit,raw,sources,HERE,save

def training():
    fr=json.loads((HERE/'frozen-fit.json').read_bytes());w,mid,_=raw('train');out={}
    for geom,J,T,P,a in sources(w,mid):
        loo=[]
        for donor in np.unique(w.donor):
            k=w.donor!=donor;v=SimpleNamespace(t=w.t[k],hit=w.hit[k],donor=w.donor[k])
            f=fit(J[:,k],T[:,k],v)
            loo.append(dict(omitted=str(donor),pi=f['pi'],gap=f['absolute_global_gap']))
        out[geom]=dict(leave_one_train_donor_out=loo,original=fr['geometries'][geom]['pi'])
    save(HERE/'training-checks.json',out);print({k:[q['pi'] for q in v['leave_one_train_donor_out']] for k,v in out.items()})
def calibration():
    d=json.loads((HERE/'result.json').read_bytes());ds=sorted(d['donors']);n=len(ds)
    draw=np.random.default_rng(60712026).integers(n,size=(20000,n));out={}
    for g,arms in d['methods'].items():
        def quantities(a):
            e=np.asarray([a['donors'][h]['expected'][1:] for h in ds]).sum(1)
            o=np.asarray([a['donors'][h]['observed'][1:] for h in ds]).sum(1)
            return e,o
        e,o=quantities(arms['time_fitted']);r,o2=quantities(arms['path_fitted']);assert np.array_equal(o,o2)
        dsobs=o[draw].sum(1);e1=e[draw].sum(1);e0=r[draw].sum(1)
        effect=abs(e1-dsobs)-abs(e0-dsobs)
        late_obs=int(o.sum());improvement=abs(e.sum()-late_obs)-abs(r.sum()-late_obs)
        q=lambda x:np.quantile(x,[.025,.975]).tolist()
        out[g]=dict(observed=late_obs,timing_fit_expected=float(e.sum()),path_fit_expected=float(r.sum()),pooled_absolute_count_error_change=float(improvement),pooled_absolute_count_error_change_95=q(effect),time_fit_over_observed=float(e.sum()/late_obs),time_fit_over_observed_95=q((e1/dsobs)[np.isfinite(e1/dsobs)]),path_fit_over_observed=float(r.sum()/late_obs),path_fit_over_observed_95=q((e0/dsobs)[np.isfinite(e0/dsobs)]),donors_with_improved_absolute_count_error=int((abs(e-o)<abs(r-o)).sum()),donors_with_worse_absolute_count_error=int((abs(e-o)>abs(r-o)).sum()))
    save(HERE/'late-calibration.json',out);print(out)
if __name__=='__main__':
    if sys.argv[1]=='training':training()
    else:calibration()
