"""Recover donor-held sufficient statistics from Allen current-clamp NWB waveforms."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import urllib.parse
import urllib.request

import h5py
import numpy as np

BASE='https://api.brain-map.org'
LAGS=(1,2,5)


def query(specimen):
    expr=f'model::Specimen,rma::criteria,[id$eq{specimen}],rma::include,ephys_result(well_known_files(well_known_file_type))'
    url=BASE+'/api/v2/data/query.json?'+urllib.parse.urlencode({'criteria':expr})
    with urllib.request.urlopen(url,timeout=70) as r:
        obj=json.load(r)
    if not obj['success']:
        raise ValueError('Specimen metadata query failed')
    files=[f for f in obj['msg'][0]['ephys_result']['well_known_files']
           if f['well_known_file_type']['name']=='NWBDownload']
    if len(files)!=1: raise ValueError('ambiguous NWB file')
    return files[0]


def as_text(x):
    return x.decode() if isinstance(x,(bytes,np.bytes_)) else str(x)


def pipeline_version(h):
    if 'general/generated_by' not in h: return (0,0)
    keys=[as_text(x) for x in h['general/generated_by'][()]]
    if 'version' not in keys:return (0,0)
    return tuple(int(v) for v in keys[keys.index('version')+1].split('.')[:2])


def span(mask):
    edges=np.flatnonzero(np.diff(np.r_[False,mask,False]))
    if not len(edges):return 0,0
    a,b=edges[::2],edges[1::2]
    best=np.argmax(b-a)
    return int(a[best]),int(b[best])


def bin_scan(h,sw,ver,continuous=False):
    key,number,amp=sw
    ing=h['stimulus/presentation'][key]
    out=h['acquisition/timeseries'][key]
    cur,vol=ing['data'],out['data']
    fs=float(ing['starting_time'].attrs['rate'])
    if abs(float(out['starting_time'].attrs['rate'])-fs)>1e-6:raise ValueError('rates differ')
    # Match the official AllenSDK get_sweep pipeline convention: old files store SI,
    # while 1.1+ apply the NWB conversion to obtain SI.
    fac_i=float(cur.attrs.get('conversion',1.)) if ver>=(1,1) else 1.
    fac_v=float(vol.attrs.get('conversion',1.)) if ver>=(1,1) else 1.
    if as_text(cur.attrs.get('unit','')).lower() not in ('amps','a','ampere','amperes'):
        raise ValueError('undocumented noncurrent stimulus')
    if as_text(vol.attrs.get('unit','')).lower() not in ('volts','v','volt'):
        raise ValueError('undocumented nonvoltage response')
    v=np.asarray(vol,dtype=float)*fac_v*1e3
    current=np.asarray(cur,dtype=float)*fac_i*1e12
    if len(v)!=len(current) or not -120<np.median(v)<0:raise ValueError('voltage units check')
    plateau=abs(current-amp)<=max(.5,.005*abs(amp))
    start,end=span(plateau)
    if end-start<.45*fs:return None
    a,b=start+round(.05*fs),end-round(.05*fs)
    iamp=float(np.mean(current[a:b]))
    if abs(iamp-amp)>max(.6,.01*abs(amp)):raise ValueError('current units check')
    spikes=h['analysis/spike_times'][key][:]
    invalid=(v> -45)|(v< -85)|~np.isfinite(v)
    for t in spikes:
        ix=round(t*fs)
        invalid[max(0,ix-round(.005*fs)):min(len(v),ix+round(.015*fs)+1)]=True
    bad=np.r_[0,np.cumsum(invalid,dtype=np.int64)]
    total=np.r_[0.,np.cumsum(v)]
    smooth=max(1,round(.0002*fs))
    arrays={}
    for lag in LAGS:
        stride=round(.001*fs*lag)
        if abs(.001*fs*lag-stride)>1e-6:raise ValueError('noninteger sampling interval')
        first=np.arange(a+smooth-1,b-stride,stride)
        last=first+stride
        keep=(bad[last+1]==bad[first+1-smooth])
        first,last=first[keep],last[keep]
        v0=(total[first+1]-total[first+1-smooth])/smooth
        v1=(total[last+1]-total[last+1-smooth])/smooth
        x=(-40.-v0)/20.
        y=(v0-v1)/20.
        # Bin centers q=x-1, i=I/100pA, phase in [-1,1].
        xi=np.clip(np.floor((x-.25)/.025).astype(int),0,79)
        ii=round(iamp/10.)
        si=np.clip(((first-a)/(b-a)*4).astype(int),0,3)
        if continuous:
            arrays[lag]=np.c_[x,(-40.-v1)/20.,np.full(len(xi),ii),si]
        else:
            arrays[lag]=np.c_[xi,np.full(len(xi),ii),si,y]
    meta=dict(sweep=number,nominal_pA=amp,measured_pA=iamp,rate_hz=fs,raw_samples=len(v),
              steady_start_rel_s=a/fs,steady_end_rel_s=b/fs,spikes_sweep=len(spikes),
              retained={str(k):len(rows) for k,rows in arrays.items()},
              nwb_voltage_to_mV=fac_v*1e3,nwb_current_to_pA=fac_i*1e12)
    return arrays,meta


def aggregate(chunks,lag):
    vals=np.concatenate([ex[0][lag] for ex in chunks],axis=0)
    if len(vals)==0:return []
    bins,idx=np.unique(vals[:,:3].astype(int),axis=0,return_inverse=True)
    y=vals[:,3]
    return np.c_[bins,np.bincount(idx),np.bincount(idx,weights=y),
                 np.bincount(idx,weights=y*y)].tolist()


def extract(path):
    with h5py.File(path) as h:
        ver=pipeline_version(h)
        candidates=[]
        for key,s in h['stimulus/presentation'].items():
            if 'aibs_stimulus_name' not in s or as_text(s['aibs_stimulus_name'][()])!='Long Square':continue
            if key not in h['analysis/spike_times'] or 'aibs_stimulus_amplitude_pa' not in s:continue
            amp=float(s['aibs_stimulus_amplitude_pa'][()])
            if not 9.9999<=abs(amp)<=200.0001:continue
            candidates.append((key,int(key.split('_')[-1]),amp))
        candidates.sort(key=lambda s:(round(s[2],3),s[1]))
        ix=np.rint(np.linspace(0,len(candidates)-1,min(len(candidates),12))).astype(int)
        selected=[candidates[i] for i in ix]
        chunks=[c for sw in selected if (c:=bin_scan(h,sw,ver)) is not None]
    meta=[c[1] for c in chunks]
    data={str(k):aggregate(chunks,k) if chunks else [] for k in LAGS}
    counts={k:round(sum(row[3] for row in rows)) for k,rows in data.items()}
    ok=len(chunks)>=4 and counts['1']>=1200 and counts['5']>=150
    return dict(pipeline_version=list(ver),sweeps=meta,rows_by_lag=counts,
                eligible=ok,reason='qualified' if ok else 'insufficient prespecified clean sweeps or increments'),data


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--candidates',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--panel',choices=['original','price'],default='original')
    args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    allrows=json.loads(args.candidates.read_text())['ordered_candidates']
    if args.panel=='price':
        byrole={'held-price':[dict(r,role='held-price') for r in allrows[24:40]]}
    else:
        byrole={k:[d for d in allrows if d['role']==k] for k in ('train','held')}
    accepted={k:0 for k in byrole}
    manifest=[]
    def obtain(r):
        spec=r['specimen']
        dest=args.output/f'{spec}.json'
        if dest.exists():
            return json.loads(dest.read_text())['manifest']
        rec=dict(r)
        for attempt in range(3):
            try:
                info=query(spec)
                url=BASE+info['download_link']
                with TemporaryDirectory(dir=args.output) as temp:
                    cached=args.output.parent/f'raw-{spec}.nwb'
                    p=cached if cached.is_file() else Path(temp)/'record.nwb'
                    if not p.is_file():
                        with urllib.request.urlopen(url,timeout=100) as inp,p.open('wb') as out:
                            while block:=inp.read(1<<20):out.write(block)
                    rec.update(nwb_file_id=info['id'],url=url,bytes=p.stat().st_size)
                    with p.open('rb') as raw:rec['sha256']=hashlib.file_digest(raw,'sha256').hexdigest()
                    details,data=extract(p)
                    rec.update(details)
                dest.write_text(json.dumps(dict(manifest=rec,data=data),separators=(',',':'))+'\n')
                print(spec,r['role'],rec['eligible'],rec['rows_by_lag'],flush=True)
                return rec
            except Exception as exc:
                reason=f'{type(exc).__name__}: {exc}'
                if attempt<2:time.sleep(1)
        rec.update(eligible=False,reason=reason)
        print(spec,reason,flush=True)
        return rec
    with ThreadPoolExecutor(4) as ex:
        for pos in range(0,max(map(len,byrole.values())),2):
            candidates=[r for role in byrole if accepted[role]<12 for r in byrole[role][pos:pos+2]]
            if not candidates:break
            for row in ex.map(obtain,candidates):
                role=row['role']
                use=bool(row.get('eligible') and accepted[role]<12)
                row['selected']=use
                accepted[role]+=int(use)
                manifest.append(row)
    out=dict(selected=accepted,records=manifest)
    (args.output/'waveform_manifest.json').write_text(json.dumps(out,separators=(',',':'))+'\n')
    print(accepted,flush=True)


if __name__=='__main__':
    main()
