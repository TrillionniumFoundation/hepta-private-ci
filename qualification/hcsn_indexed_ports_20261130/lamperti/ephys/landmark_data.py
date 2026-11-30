"""Recover prospectively defined landmark first crossings and administrative right-censoring."""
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


def windows(h,sw,ver):
    name='Sweep_'+str(sw['sweep'])
    g=h['acquisition/timeseries'][name]
    fs=float(g['starting_time'].attrs['rate'])
    assert fs==sw['rate_hz']
    raw=g['data'];fac=float(raw.attrs['conversion']) if ver>=(1,1) else 1.
    v=np.asarray(raw,dtype=float)*fac*1e3
    assert -120<np.median(v)<0
    spikes=h['analysis/spike_times'][name][:]
    a,b=round(sw['steady_start_rel_s']*fs),round(sw['steady_end_rel_s']*fs)
    width=round(.02*fs);smooth=max(1,round(.0002*fs))
    starts=np.arange(a+smooth-1,b-width,width)
    ii=round(sw['measured_pA']/10.)/10.
    rows={k:[] for k in ['40','45']}
    for lo in starts:
        hi=lo+width
        phase=min(3,int(4*(lo-a)/(b-a)))
        phase2=min(3,int(4*(hi-1-a)/(b-a)))
        if phase!=phase2:continue
        if np.any((spikes>lo/fs-.015)&(spikes<=lo/fs)):continue
        x=(-40.-v[lo+1-smooth:lo+1].mean())/20
        if not .25<=x<=2.25:continue
        section=v[lo:hi+1]
        if not np.isfinite(section).all():continue
        after=spikes[(spikes>lo/fs)&(spikes<=hi/fs)]
        official=float(1000*(after[0]-lo/fs)) if len(after) else -1.
        for key in rows:
            limit=-float(key)
            if section[0]>=limit:continue
            pos=np.flatnonzero((section[:-1]<limit)&(section[1:]>=limit))
            dt=20.
            if len(pos):
                j=pos[0]
                dt=1000*(j+(limit-section[j])/(section[j+1]-section[j]))/fs
            rows[key].append([x,ii,-1+(phase+.5)/2,dt,int(len(pos)>0),official,sw['sweep']])
    return rows


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--manifest',type=Path,required=True)
    ap.add_argument('--role',required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args()
    data=json.loads(a.manifest.read_text())
    def each(rec):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'record.nwb'
            for trial in range(3):
                try:
                    with urllib.request.urlopen(rec['url'],timeout=100) as inp,path.open('wb') as dest:
                        while block:=inp.read(1<<20):dest.write(block)
                    with path.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==rec['sha256']
                    break
                except (AssertionError,OSError):
                    if trial==2:raise
            by={'40':[],'45':[]}
            with h5py.File(path) as h:
                ver=pipeline_version(h)
                for sw in rec['sweeps']:
                    ww=windows(h,sw,ver)
                    for k,v in ww.items():by[k].extend(v)
        return str(rec['donor']),dict(specimen=rec['specimen'],nwb_sha=rec['sha256'],rows=by)
    with ThreadPoolExecutor(3) as ex:
        out=dict(ex.map(each,[r for r in data['records'] if r['selected'] and r['role']==a.role]))
    assert len(out)==12
    a.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')
    print(a.role,len(out),'donors recovered',flush=True)


if __name__=='__main__':main()
