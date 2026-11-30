"""Independent likelihood and provenance checks on the released Allen analysis panel.

Optional raw NWB verification uses locally supplied files named <nwb_file_id>.nwb.
"""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr
from scipy.stats import kstest
from allen_fit import barrier

HERE=Path(__file__).resolve().parent


def verify_raw(rows,directory):
    import h5py
    grouped=defaultdict(list)
    for r in rows:
        grouped[r["nwb_file_id"]].append(r)
    for fid,records in grouped.items():
        path=directory/f"{fid}.nwb"
        with path.open("rb") as src:
            assert hashlib.file_digest(src,"sha256").hexdigest()==records[0]["nwb_sha256"]
        with h5py.File(path) as h:
            for r in records:
                key=f"Sweep_{r['sweep']}"
                stim=h["stimulus/presentation"][key]
                fs=float(stim["starting_time"].attrs["rate"])
                amp=float(stim["aibs_stimulus_amplitude_pa"][()])
                assert fs==r["sample_rate"] and abs(amp-r["current_pA"])<1e-9
                signal=stim["data"][:].astype(float)
                peak=max(signal[min(round(.5*fs),len(signal)//3):])
                scales=np.array([1.,1e3,1e6,1e9,1e12])
                scale=scales[np.argmin(abs(np.log(np.maximum(peak*scales,1e-70)/amp)))]
                width=round(.005*fs)
                current=(signal[:len(signal)//width*width].reshape(-1,width).mean(1)*scale).astype("f4")
                on=current>.8*amp
                on[:100]=False
                sections=np.flatnonzero(np.diff(np.r_[False,on,False])).reshape(-1,2)
                k,j=max(sections,key=lambda a:a[1]-a[0])
                assert (j-k)>=100 and np.max(abs(current[k+1:j-1]-amp))<=.02*amp
                onset=.005*k
                assert onset==r["onset"]
                t=h["analysis/spike_times"][key][:]
                assert np.array_equal(t[(t>=onset)&(t<=onset+.5)]-onset,r["spikes"])


def short_record(r,fit):
    a=r['current_pA']/100
    b=fit['parameters']
    arm=fit['arm']
    wb=arm=='weibull_current'
    y0=1-math.log(barrier(a)/barrier(0.)) if arm=='HX_initial_wall' else 1.
    if wb:
        rate,shape=math.exp(b[0]+b[1]*a),math.exp(b[2])
    else:
        drift=b[0]+(0. if arm=='homogeneous_renewal' else b[1]*a)
        sigma=math.exp(b[-1])
    def density(t,x):
        if t<=0:return 0.
        if wb:
            return shape*rate*(rate*t)**(shape-1)*math.exp(-(rate*t)**shape)
        return x/(sigma*math.sqrt(2*math.pi*t**3))*math.exp(-(x+drift*t)**2/(2*sigma*sigma*t))
    def survival(t,x):
        if t<=0:return 1.
        if wb:return math.exp(-(rate*t)**shape)
        d=sigma*math.sqrt(t)
        return ndtr((x+drift*t)/d)-math.exp(-2*drift*x/sigma**2)*ndtr((-x+drift*t)/d)
    times=r['spikes']
    def recurse(t0,i,x):
        if i==len(times):
            return survival(.5-t0,x)
        half=.5/r['sample_rate']
        l,h=max(0.,times[i]-half),min(.5,times[i]+half)
        return quad(lambda time:density(time-t0,x)*recurse(time+.001,i+1,1.),
                    l,h,epsabs=1e-20,epsrel=1e-11)[0]
    return math.log(recurse(0.,0,y0))


def main():
    panel=HERE/'allen_panel.json'
    results=json.loads((HERE/'allen_results.json').read_text())
    assert hashlib.sha256(panel.read_bytes()).hexdigest()==results['panel_sha256']
    assert hashlib.sha256((HERE/'ALLEN_PROTOCOL.md').read_bytes()).hexdigest()==results['protocol_sha256']
    rows=json.loads(panel.read_text())['rows']
    if len(sys.argv)>1:
        verify_raw(rows,Path(sys.argv[1]))
    lookup={(r['donor'],r['sweep']):r for r in rows}
    assert len(lookup)==len(rows)
    fd={int(k):v for k,v in results['folds'].items()}
    model={(f['fold'],f['arm']):f for f in results['fits']}
    observed=results['observations']
    tested=[]
    for x in observed:
        assert fd[x['donor']]==x['fold']
        r=lookup[x['donor'],x['sweep']]
        assert len(r['spikes'])==x['events']
        if len(r['spikes'])<=2:
            tested.append(abs(short_record(r,model[x['fold'],x['arm']])-x['logmass']))
    assert max(tested)<1e-9
    arms=list(results['summary'])
    keys=sorted(lookup)
    uniforms=np.random.default_rng(66137).random((512,len(keys)))
    def pits(arm):
        bounds={(x['donor'],x['sweep']):x['first_pit_bounds'] for x in observed if x['arm']==arm}
        l,h=np.array([bounds[k] for k in keys]).T
        out=l+uniforms*(h-l)
        return np.quantile([kstest(p,'uniform').statistic for p in out],[.05,.5,.95]).tolist()
    delta=np.array([results['summary']['HX_initial_wall']['per_donor_nll'][str(d)]-
                    results['summary']['current_renewal']['per_donor_nll'][str(d)] for d in fd])
    margin=np.array([1-math.log(barrier(r['current_pA']/100)/barrier(0)) for r in rows])
    grid=max((abs((t+r['onset'])*r['sample_rate']-round((t+r['onset'])*r['sample_rate']))
              for r in rows for t in r['spikes']),default=0)
    out=dict(independent_adaptive_time_quadrature_observations=len(tested),
        maximum_independent_log_mass_error=max(tested),
        fixed_HX_initial_margin_range=[float(margin.min()),float(margin.max())],
        sample_rates_Hz=sorted({r['sample_rate'] for r in rows}),
        maximum_recorded_event_clock_residual_in_samples=grid,
        donors_by_fold=[sum(v==f for v in fd.values()) for f in range(3)],
        distinct_specimens=len({r['specimen'] for r in rows}),
        HX_minus_current_donor_paired=dict(mean=delta.mean(),improved=int((delta<0).sum()),
        leave_one_donor_out_range=[min((delta.sum()-delta)/14),max((delta.sum()-delta)/14)]),
        randomized_censoring_sensitivity=dict(repetitions=512,seed=66137,
        KS_D_quantiles_p05_p50_p95={a:pits(a) for a in arms}))
    (HERE/'allen_validation.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps(out,indent=2))


if __name__=='__main__':
    main()
