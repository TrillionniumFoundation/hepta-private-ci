"""First observed wall passage or raw surviving endpoint, sampled at identical causal landmarks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import urllib.request
import h5py
import numpy as np
from force_acquire import pipeline_version


def scan(h,sw,ver,history=False):
    key='Sweep_'+str(sw['sweep']);g=h['acquisition/timeseries'][key]
    fs=float(g['starting_time'].attrs['rate']);assert fs==sw['rate_hz']
    v=np.asarray(g['data'],float)*1000*(float(g['data'].attrs['conversion']) if ver>=(1,1) else 1.)
    assert -120<np.median(v)<0
    spikes=h['analysis/spike_times'][key][:]
    a,b=[round(sw[k]*fs) for k in ('steady_start_rel_s','steady_end_rel_s')]
    width=round(.020*fs);smooth=max(1,round(.0002*fs))
    i=round(sw['measured_pA']/10.)/10.
    out=[];prefix=np.zeros(3,int)
    for start in np.arange(a+smooth-1,b-width,width):
        end=start+width
        pc=min(3,int(4*(start-a)/(b-a)))
        if pc!=min(3,int(4*(end-1-a)/(b-a))):continue
        if np.any((spikes>start/fs-.015)&(spikes<=start/fs)) or not -85<=v[start]<=-45:continue
        path=v[start:end+1]
        if not np.isfinite(path).all():raise ValueError('missing future voltage in selected window')
        pos=np.flatnonzero((path[:-1]<-40)&(path[1:]>=-40))
        t=20.;ev=bool(len(pos))
        if ev:
            j=pos[0];t=1000/fs*(j+(-40-path[j])/(path[j+1]-path[j]))
            assert 0<t<=20+1e-8
            prefix+=(t<=np.array([1.,5.,20.])+1e-9)
        y=0. if ev else (-40.-path[-1])/20
        assert ev or y>0
        row=[(-40.-path[0])/20,i,-1+(pc+.5)/2,t,int(ev),y,int(sw['sweep'])]
        if history:
            level=v[start-smooth+1:start+1].mean()
            for ms in (2,8):
                old=start-round(ms*.001*fs)
                prior=v[old-smooth+1:old+1].mean()
                if not np.isfinite(prior):raise ValueError('missing causal voltage')
                row.append(float(np.arcsinh((level-prior)/ms)))
        out.append(row)
    return out,prefix


def main():
    ap=argparse.ArgumentParser()
    for k in ['manifest','role','output']:ap.add_argument('--'+k,required=True)
    ap.add_argument('--history',action='store_true')
    a=ap.parse_args();catalog=json.loads(Path(a.manifest).read_text())['records']
    def recover(s):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/'raw.nwb'
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(s['url'],timeout=100) as inp,p.open('wb') as f:
                        while chunk:=inp.read(1<<20):f.write(chunk)
                    with p.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==s['sha256']
                    break
                except (AssertionError,OSError):
                    if attempt==2:raise
            with h5py.File(p) as h:
                ver=pipeline_version(h);rows=[];freq=np.zeros(3,int)
                for sw in s['sweeps']:
                    data,prefix=scan(h,sw,ver,history=a.history);rows.extend(data);freq+=prefix
        return str(s['donor']),dict(specimen=s['specimen'],nwb_sha256=s['sha256'],rows=rows,prefix_hits=freq.tolist())
    targets=[s for s in catalog if s['selected'] and s['role']==a.role]
    with ThreadPoolExecutor(3) as workers:out=dict(workers.map(recover,targets))
    assert len(out)==12
    Path(a.output).write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
