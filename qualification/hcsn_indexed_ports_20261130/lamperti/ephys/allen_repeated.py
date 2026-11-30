"""Conditional repeatability of subthreshold increments in recorded Allen Noise 1/2 repeats."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import urllib.request

import h5py
import numpy as np

from force_acquire import as_text,pipeline_version


def trace(h,name,ver):
    s=h['stimulus/presentation'][name]
    r=h['acquisition/timeseries'][name]
    fs=float(s['starting_time'].attrs['rate'])
    assert fs==float(r['starting_time'].attrs['rate'])
    i=s['data'];v=r['data']
    si=float(i.attrs['conversion']) if ver>=(1,1) else 1.
    sv=float(v.attrs['conversion']) if ver>=(1,1) else 1.
    current=np.asarray(i,dtype=float)*si*1e12
    voltage=np.asarray(v,dtype=float)*sv*1e3
    bad=(voltage< -85)|(voltage> -45)|~np.isfinite(voltage)
    for t in h['analysis/spike_times'][name][:]:
        k=round(t*fs)
        bad[max(0,k-round(.005*fs)):min(len(bad),k+round(.015*fs)+1)]=True
    return fs,current,voltage,bad


def pair(A,B):
    fs,i1,v1,b1=A
    fr,i2,v2,b2=B
    assert fs==fr
    n=min(len(i1),len(i2),len(v1),len(v2))
    c1,c2=i1[:n],i2[:n]
    smooth=max(1,round(.0002*fs))
    invalid=np.r_[0,(b1[:n]|b2[:n]).cumsum()]
    a1=np.r_[0.,v1[:n].cumsum()]
    a2=np.r_[0.,v2[:n].cumsum()]
    drive=np.r_[0.,(.5*(abs(c1)+abs(c2))).cumsum()]
    gap=abs(c1-c2)
    defects={q:np.r_[0,(gap>q).cumsum()] for q in [0,2,5]}
    out={}
    for lag in [1,2,5]:
        h=round(.001*fs*lag)
        assert abs(h-.001*fs*lag)<1e-7
        lo=np.arange(round(.5*fs)+smooth-1,n-round(.05*fs)-h,h)
        hi=lo+h
        ok=(invalid[hi+1]==invalid[lo+1-smooth])&((drive[hi+1]-drive[lo])/(h+1)>5)
        init1=(a1[lo+1]-a1[lo+1-smooth])/smooth
        init2=(a2[lo+1]-a2[lo+1-smooth])/smooth
        d1=(init1-(a1[hi+1]-a1[hi+1-smooth])/smooth)/20
        d2=(init2-(a2[hi+1]-a2[hi+1-smooth])/smooth)/20
        T=(d1*d1+d2*d2)/(2*lag)
        W=(d1-d2)**2/(2*lag)
        S=d1*d2/lag
        assert np.max(abs(T-W-S))<1e-12
        for q in defects:
            matched=defects[q][hi+1]==defects[q][lo+1-smooth]
            for label,good in [('all',np.ones(len(lo),bool)),('initial_1mV',abs(init1-init2)<=1)]:
                use=ok&matched&good
                out[f'{lag}_{q}_{label}']=[int(use.sum()),float(T[use].sum()),
                                          float(W[use].sum()),float(S[use].sum())]
    return dict(raw_rate=fs,shared_length=n,raw_samples_exact_current=float(np.mean(gap==0)),
                current_max_gap_pA=float(gap.max()),pair_sums=out)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--manifest',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    population=[r for r in json.loads(args.manifest.read_text())['records'] if r['role']=='held' and r['selected']]
    def each(rec):
        with TemporaryDirectory() as tmp:
            raw=Path(tmp)/'voltage.nwb'
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(rec['url'],timeout=90) as stream,raw.open('wb') as dest:
                        while block:=stream.read(1<<20):dest.write(block)
                    with raw.open('rb') as f:
                        if hashlib.file_digest(f,'sha256').hexdigest()!=rec['sha256']:raise ValueError('NWB identity')
                    break
                except (OSError,ValueError):
                    if attempt==2:raise
            with h5py.File(raw) as h:
                groups=defaultdict(list)
                ver=pipeline_version(h)
                for name,g in h['stimulus/presentation'].items():
                    if 'aibs_stimulus_name' not in g or name not in h['analysis/spike_times']:continue
                    kind=as_text(g['aibs_stimulus_name'][()])
                    if kind not in ('Noise 1','Noise 2') or 'aibs_stimulus_amplitude_pa' not in g:continue
                    amp=round(float(g['aibs_stimulus_amplitude_pa'][()]),1)
                    groups[(kind,amp,float(g['starting_time'].attrs['rate']))].append(name)
                arr=[]
                for (kind,amp,fr),items in sorted(groups.items()):
                    names=sorted(items,key=lambda n:int(n.split('_')[-1]))
                    if len(names)<2:continue
                    p=pair(trace(h,names[0],ver),trace(h,names[1],ver))
                    arr.append(dict(stimulus=kind,nominal_pA=amp,sweeps=names[:2],**p))
        print(rec['donor'],len(arr),flush=True)
        return str(rec['donor']),dict(specimen=rec['specimen'],nwb_sha=rec['sha256'],pairs=arr)
    with ThreadPoolExecutor(3) as ex:
        records=dict(ex.map(each,population))
    summaries={}
    for lag in [1,2,5]:
        for q in [0,2,5]:
            for label in ['all','initial_1mV']:
                key=f'{lag}_{q}_{label}'
                samples=[]
                counts=0
                for d in records.values():
                    if not d['pairs']:continue
                    acc=np.sum([w['pair_sums'][key] for w in d['pairs']],axis=0)
                    if acc[0]<=0:continue
                    samples.append(acc[1:]/acc[0])
                    counts+=int(acc[0])
                if not samples:
                    summaries[key]=dict(donors=0,intervals=0)
                    continue
                vals=np.array(samples)
                total,within,shared=vals.mean(0)
                idx=np.random.default_rng(813079).integers(0,len(vals),(4000,len(vals)))
                rep=vals[idx].mean(1)
                summaries[key]=dict(donors=len(vals),intervals=counts,total=total,within=within,shared=shared,
                                    shared_fraction=shared/total,within_fraction=within/total,
                                    shared_fraction_ci95=np.quantile(rep[:,2]/rep[:,0],[.025,.975]).tolist())
    args.output.write_text(json.dumps(dict(donors=records,summary=summaries),separators=(',',':'),allow_nan=False)+'\n')
    for lag in [1,2,5]:print(lag,summaries[f'{lag}_2_all'],summaries[f'{lag}_2_initial_1mV'])


if __name__=='__main__':
    main()
