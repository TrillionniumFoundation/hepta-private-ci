"""Recover non-overlapping 80-ms physical and official repeated-spike observations."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import urllib.request
import numpy as np
import h5py
from force_acquire import pipeline_version


def count_scan(h,sw,ver):
    key='Sweep_'+str(sw['sweep']);g=h['acquisition/timeseries'][key]
    fs=float(g['starting_time'].attrs['rate']);assert fs==sw['rate_hz']
    v=np.asarray(g['data'],float)*1000*(float(g['data'].attrs['conversion']) if ver>=(1,1) else 1.)
    sp=h['analysis/spike_times'][key][:]
    a,b=[round(sw[k]*fs) for k in ('steady_start_rel_s','steady_end_rel_s')]
    width=round(.08*fs);n0=max(1,round(.0002*fs));out=[]
    for z in np.arange(a+n0-1,b-width,width):
        end=z+width
        pc=min(3,int(4*(z-a)/(b-a)))
        if pc!=min(3,int(4*(end-1-a)/(b-a))):continue
        if not -85<=v[z]<=-45 or np.any((sp>z/fs-.015)&(sp<=z/fs)):continue
        seg=v[z:end+1];assert np.isfinite(seg).all()
        start=v[z+1-n0:z+1].mean();vv=[]
        for ms in (2,8):
            j=z-round(.001*ms*fs)
            vv.append(float(np.arcsinh((start-v[j+1-n0:j+1].mean())/ms)))
        ix=np.flatnonzero((seg[:-1]<-40)&(seg[1:]>=-40))
        hits=[]
        for at in ix:
            t=float(1000/fs*(at+(-40-seg[at])/(seg[at+1]-seg[at])))
            if not hits or t-hits[-1]>=2.:hits.append(t)
        official=(1000*(sp[(sp>z/fs)&(sp<=end/fs)]-z/fs)).tolist()
        out.append([(-40.-v[z])/20,round(sw['measured_pA']/10.)/10.,-1+(pc+.5)/2,*vv,hits,official,int(sw['sweep'])])
    return out,[len(out),sum(len(r[5]) for r in out),sum(len(r[6]) for r in out)]


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--manifest',type=Path,required=True)
    ap.add_argument('--role');ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    recs=[r for r in json.loads(a.manifest.read_text())['records'] if r['selected'] and (a.role is None or r.get('role')==a.role)]
    def get(r):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/'raw.nwb'
            for i in range(3):
                try:
                    with urllib.request.urlopen(r['url'],timeout=110) as inp,p.open('wb') as out:
                        while b:=inp.read(1<<20):out.write(b)
                    with p.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==r['sha256']
                    break
                except (OSError,AssertionError):
                    if i==2:raise
            rows=[];cnt=np.zeros(3,int)
            with h5py.File(p) as h:
                ver=pipeline_version(h)
                for sw in r['sweeps']:
                    rr,n=count_scan(h,sw,ver);rows.extend(rr);cnt+=n
        return str(r['donor']),dict(rows=rows,count_totals=cnt.tolist(),specimen=r['specimen'],nwb_sha256=r['sha256'])
    with ThreadPoolExecutor(3) as pool:out=dict(pool.map(get,recs))
    a.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
