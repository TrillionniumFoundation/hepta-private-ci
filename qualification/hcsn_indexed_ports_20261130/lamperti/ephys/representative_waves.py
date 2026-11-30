"""Recover exact ADC records for small annotated training and historical held-out cases."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import urllib.request
import h5py
import numpy as np
from count_data import count_scan
from force_acquire import pipeline_version


def main():
    a=argparse.ArgumentParser();a.add_argument('--root',type=Path,default=Path('.'));z=a.parse_args()
    read=lambda s:json.loads((z.root/s).read_text());jobs=[]
    for split,mfile in [('train','waveform_manifest.json'),('eighth','eighth_count_manifest.json')]:
        ds=read(split+'_counts.json');recs={str(r['donor']):r for r in read(mfile)['records'] if r['selected']}
        ids=sorted(d for d,v in ds.items() if any(len(r[5])>=2 for r in v['rows']))[:3]
        for d in ids:jobs.append((split,d,ds[d],recs[d]))
    def fetch(job):
        split,d,raw,receipt=job;rows=raw['rows'];selected={}
        for idx,row in sorted(enumerate(rows),key=lambda z:(z[1][7],z[0])):
            tag=min(2,len(row[5]));selected.setdefault(tag,idx)
        result=[];by_sweep={}
        for idx,row in enumerate(rows):by_sweep.setdefault(row[7],[]).append(idx)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'raw.nwb'
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(receipt['url'],timeout=100) as inp,path.open('wb') as out:
                        while piece:=inp.read(1<<20):out.write(piece)
                    with path.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==receipt['sha256']
                    break
                except (OSError,AssertionError):
                    if attempt==2:raise
            with h5py.File(path) as h:
                ver=pipeline_version(h)
                for sw in receipt['sweeps']:
                    number=sw['sweep'];indices=by_sweep.get(number,[])
                    if not set(selected.values())&set(indices):continue
                    key='Sweep_'+str(number);g=h['acquisition/timeseries'][key];ing=h['stimulus/presentation'][key]
                    dv=g['data'];di=ing['data'];fv=sw['nwb_voltage_to_mV'];fi=sw['nwb_current_to_pA'];v=np.asarray(dv,dtype=float)*fv
                    fs=sw['rate_hz'];sp=h['analysis/spike_times'][key][:]
                    aa,bb=[round(sw[s]*fs) for s in ('steady_start_rel_s','steady_end_rel_s')]
                    n0=max(1,round(.0002*fs));win=round(.08*fs);eligible=[]
                    for j in np.arange(aa+n0-1,bb-win,win):
                        phase=lambda at:min(3,int(4*(at-aa)/(bb-aa)))
                        if phase(j)!=phase(j+win-1):continue
                        if -85<=v[j]<=-45 and not np.any((sp>j/fs-.015)&(sp<=j/fs)):eligible.append(j)
                    shadow,_=count_scan(h,sw,ver);assert len(eligible)==len(shadow)==len(indices)
                    for pos,idx in enumerate(indices):
                        if idx not in selected.values():continue
                        row=rows[idx];assert shadow[pos]==row
                        start=int(eligible[pos]);lo=start-round(.012*fs);hi=start+win+round(.020*fs)+1
                        vr=np.asarray(dv[lo:hi]);ir=np.asarray(di[lo:hi]);official=((sp[(sp>=lo/fs)&(sp<hi/fs)]-start/fs)*1000).tolist()
                        result.append(dict(split=split,donor=d,specimen=raw['specimen'],source_url=receipt['url'],nwb_sha256=receipt['sha256'],
                            row=idx,sweep=number,start_index=start,first_recorded_index=lo,rate_hz=fs,window_ms=80.,
                            voltage_dtype=vr.dtype.str,current_dtype=ir.dtype.str,voltage_factor_mV=fv,current_factor_pA=fi,
                            raw_voltage=base64.b64encode(vr.tobytes()).decode(),raw_current=base64.b64encode(ir.tobytes()).decode(),
                            record_samples=len(vr),official_relative_ms=official,count_row=row))
        return result
    with ThreadPoolExecutor(2) as pool:found=[r for arr in pool.map(fetch,jobs) for r in arr]
    out=dict(selection='First three sorted donor IDs with a multi-spike window within each split; earliest chronological 0, 1, and >=2 actual crossing windows per donor if present. Illustrative case-control subset.',records=found)
    body=(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n').encode();blob=gzip.compress(body,mtime=0)
    (z.root/'representative_waves.json.gz').write_bytes(blob);(z.root/'representative_waves.b64').write_bytes(base64.b64encode(blob))
    print(len(found),len(blob),[(r['split'],r['donor'],r['row'],len(r['count_row'][5])) for r in found],flush=True)


if __name__=='__main__':main()
