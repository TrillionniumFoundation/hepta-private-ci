"""Verify actual threshold crossings against independent official spike times on every selected Allen sweep."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import urllib.request
import h5py
import numpy as np
from coarsened_data import scan
from force_acquire import pipeline_version


def verify(h,sw,ver):
    name='Sweep_'+str(sw['sweep']);r=h['acquisition/timeseries'][name];fs=float(r['starting_time'].attrs['rate'])
    v=np.asarray(r['data'],float)*1000*(float(r['data'].attrs['conversion']) if ver>=(1,1) else 1.)
    spikes=h['analysis/spike_times'][name][:]
    a,b=[round(sw[k]*fs) for k in ('steady_start_rel_s','steady_end_rel_s')]
    width=round(.02*fs);smooth=max(1,round(.0002*fs));result=[]
    check,_=scan(h,sw,ver,True);idx=0
    for start in np.arange(a+smooth-1,b-width,width):
        end=start+width
        if min(3,int(4*(start-a)/(b-a)))!=min(3,int(4*(end-1-a)/(b-a))):continue
        if np.any((spikes>start/fs-.015)&(spikes<=start/fs)) or not -85<=v[start]<=-45:continue
        row=check[idx];idx+=1
        assert row[6]==sw['sweep'] and abs(row[0]-(-40-v[start])/20)<1e-12
        nearest=None
        if row[4] and len(spikes):
            cross=start/fs+row[3]/1000;nearest=float(1000*(spikes[np.argmin(abs(spikes-cross))]-cross))
        official=spikes[(spikes>start/fs)&(spikes<=end/fs)]
        first=float(1000*(official[0]-start/fs)) if len(official) else None
        result.append([int(sw['sweep']),start/fs,first,nearest,len(official)])
    assert len(result)==len(check)
    return result,check


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--sources',nargs='+',required=True,help='tag,manifest,observation file[,role]')
    ap.add_argument('--cache',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();a.cache.mkdir(exist_ok=True)
    rows=[];obs={};final={}
    for spec in a.sources:
        tag,man,f,*roles=spec.split(',');recs=json.loads(Path(man).read_text())['records']
        ob=json.loads(Path(f).read_text());obs[tag]=ob;final[tag]={}
        selected=[r for r in recs if r['selected'] and str(r['donor']) in ob and (not roles or r.get('role') in roles)]
        assert len(ob)==len(selected)
        rows.extend((tag,r) for r in selected)
    def read_one(item):
        tag,r=item;donor=str(r['donor']);cache=a.cache/(tag+'_'+donor+'.json')
        if cache.is_file():return tag,donor,json.loads(cache.read_text())
        with TemporaryDirectory(dir=a.cache) as td:
            f=Path(td)/'raw.nwb'
            for num in range(3):
                try:
                    with urllib.request.urlopen(r['url'],timeout=100) as resp,f.open('wb') as out:
                        while d:=resp.read(1<<20):out.write(d)
                    with f.open('rb') as fd:assert hashlib.file_digest(fd,'sha256').hexdigest()==r['sha256']
                    break
                except (OSError,AssertionError):
                    if num==2:raise
            by=[];allrows=[]
            with h5py.File(f) as ff:
                ver=pipeline_version(ff)
                for sw in r['sweeps']:
                    arr,rr=verify(ff,sw,ver);by.extend(arr);allrows.extend(rr)
            assert np.array_equal(np.asarray(allrows),np.asarray(obs[tag][donor]['rows']))
        data=dict(sha256=r['sha256'],observations=by)
        cache.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        return tag,donor,data
    with ThreadPoolExecutor(4) as pool:
        for i,(tag,d,v) in enumerate(pool.map(read_one,rows),1):
            final[tag][d]=v
            if i%5==0:print('verified',i,flush=True)
    a.output.write_text(json.dumps(final,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
