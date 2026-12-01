"""Independent multiprecision replay of the largest observed path-likelihood discrepancy."""
import sys,json,gzip
import numpy as np
from pathlib import Path
from study import HERE,ROOT,sha,read,save
from model import components,coordinates,clock
from firing_clocks import map_states
from rolling_scores import log_kernel
from scipy.special import log_ndtr

def analyze():
    path=HERE/'paths.json.gz';sample=json.load(gzip.open(path));w=read(path,sha(path));mid=np.array([row for d in sorted(sample) for row in sample[d]['mid']],float)
    hg=json.loads((ROOT/'fractional-telemetry/results.json').read_bytes())['native_prices']['fits'];b,e=[np.array(hg[k]['parameters']) for k in ('0.0','1.0')]
    tr,jac=geom=coordinates('native_prices');ja,ta,_,_=components(w,mid,geom,[b,e],False);jb,tb,_,_=components(w,mid,geom,[b,e],True)
    gaps=ja-jb;row,k=map(int,np.unravel_index(np.argmax(gaps),gaps.shape));ages=[5*k,5*(k+1)]
    assert k>=1 and w.t[row]>=ages[1]
    xs=[mid[row,k-1],mid[row,k] if k<3 else w.y[row]]
    a=float(b[0]*tr(w.x[row]));ae=float(e[0]*tr(w.x[row]));mu=float(w.design[row]@b[1:]);me=float(w.design[row]@e[1:]);ys=[float(e[0]*tr(s)) for s in xs]
    inputs=dict(a=a,ae=ae,mu=mu,me=me,ages=ages,e_voltages=ys,endpoint_log_jacobian=float(np.log(e[0]*jac(xs[-1]))))
    ds=np.unique(w.donor);donorgaps=np.array([gaps[w.donor==d].sum(1).mean() for d in ds]);worst=int(np.argmax(donorgaps))
    summary=dict(donor=str(w.donor[row]),window_index_in_donor=int((w.donor[:row]==w.donor[row]).sum()),largest_negative_log_score_difference=float(gaps[row,k]),interval_ms=ages,voltage_margin_x=xs,exact_event_time=float(w.t[row]),event=int(w.hit[row]),input_coefficients_for_mp=inputs,scipy_log_joint_A=float(ja[row,k]),scipy_log_joint_B=float(jb[row,k]),largest_donor_effect=dict(id=str(ds[worst]),mean=float(donorgaps[worst])),equal_donor_mean_without_largest=float(np.delete(donorgaps,worst).mean()),median_donor_effect=float(np.median(donorgaps)),donor_effects={str(d):float(v) for d,v in zip(ds,donorgaps)})
    save(HERE/'tail-replay.json',summary)
    print(summary)
if __name__=='__main__':analyze()
