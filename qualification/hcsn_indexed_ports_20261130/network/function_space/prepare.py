"""Verify original PhysioNet BIDMC signals and construct a fixed subject-disjoint waveform panel."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import re
import time
import urllib.request

import numpy as np

BASE='https://physionet.org/files/bidmc/1.0.0/'

def sha(raw):return hashlib.sha256(raw).hexdigest()
def acquire(url):
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url,timeout=30) as response:return response.read()
        except Exception:
            if attempt==4:raise
            time.sleep(1+attempt)

def prepare(out):
    out.mkdir(exist_ok=True,parents=True);cache=out/'source';cache.mkdir(exist_ok=True)
    manifest=acquire(BASE+'SHA256SUMS.txt');hashes={}
    for row in manifest.decode().splitlines():
        if row.strip():
            h,p=row.split(None,1);hashes[p.lstrip('*').removeprefix('./')]=h
    def fetch(name,top=False):
        key=name if top else 'bidmc_csv/'+name;file=cache/name
        if file.exists() and sha(file.read_bytes())==hashes[key]:return file.read_bytes()
        raw=acquire(BASE+key)
        if sha(raw)!=hashes[key]:raise ValueError((name,sha(raw),hashes[key]))
        file.write_bytes(raw);return raw
    def read_record(i):
        tag=f'bidmc_{i:02d}';header=fetch(tag+'_Fix.txt')
        sid=re.search(r'/matched/(s[0-9]+)/',header.decode(errors='replace'))
        if sid is None:raise ValueError('missing source subject '+tag)
        raw=fetch(tag+'_Signals.csv')
        line=raw.split(b'\n',1)[0].decode().strip();columns=[x.strip().upper() for x in line.split(',')]
        info=dict(record=tag,subject=sid[1],signals_sha256=sha(raw),fix_sha256=sha(header),bytes=len(raw),columns=columns)
        if any(k not in columns for k in ('TIME [S]','II','PLETH')):
            info['excluded']='required channel absent';return info,[],[]
        arr=np.loadtxt(io.BytesIO(raw),delimiter=',',skiprows=1,usecols=[columns.index(k) for k in ('TIME [S]','II','PLETH')])
        tag_raw=f'bidmc{i:02d}'
        hea=fetch(tag_raw+'.hea',top=True);native=fetch(tag_raw+'.dat',top=True)
        lines=hea.decode().splitlines();head=lines[0].split()
        channels=int(head[1]);fs=float(head[2]);n=int(head[3])
        clock_error=np.max(abs(arr[:,0]-np.arange(len(arr))/fs))
        info.update(native_header_sha256=sha(hea),native_data_sha256=sha(native),clock_hz=fs,max_display_clock_error_s=clock_error)
        if fs!=125 or n!=len(arr) or clock_error>.005000001 or np.any(np.diff(arr[:,0])<0):
            info['excluded']='native sample clock or printed timestamps do not agree';return info,[],[]
        if len(native)!=2*n*channels:raise ValueError('unexpected WFDB binary size '+tag)
        adc=np.frombuffer(native,dtype='<i2').reshape(n,channels)
        descriptions=[row.split() for row in lines[1:1+channels]]
        for j,channel in enumerate(['II','PLETH'],1):
            channel_k=next(k for k,c in enumerate(descriptions) if c[-1].rstrip(',').upper()==channel)
            spec=descriptions[channel_k]
            if spec[1]!='16':raise ValueError('unsupported WFDB format '+tag)
            scale=spec[2].split('/')[0]
            gain_text,sep,base_text=scale.partition('(')
            gain=float(gain_text);base=float(base_text.rstrip(')') if sep else spec[4]);rawsig=adc[:,channel_k]
            valid=np.isfinite(arr[:,j])&(rawsig!=-32768)
            discrepancy=np.max(abs((rawsig[valid].astype(float)-base)/gain-arr[valid,j])) if np.any(valid) else 0.
            info[channel+'_native_max_channel_difference']=float(discrepancy)
            if discrepancy>.001:raise ValueError((tag,channel,'inconsistent native ECG/PPG channel',discrepancy))
        starts=np.linspace(0,len(arr)-256,64).round().astype(int)
        if np.min(np.diff(starts))<256:raise ValueError('overlapping windows '+tag)
        windows=np.stack([arr[j:j+256,1:] for j in starts])
        good=np.isfinite(windows).all(axis=(1,2));info['excluded_windows_nonfinite']=int((~good).sum())
        info['retained_windows']=int(good.sum());info['rows']=len(arr)
        return info,windows[good],starts[good]
    with ThreadPoolExecutor(max_workers=5) as pool:items=list(pool.map(read_record,range(1,54)))
    subjects=sorted({m['subject'] for m,w,s in items if len(w)},key=lambda s:sha(s.encode()))
    n=len(subjects);cuts=(int(.6*n),int(.8*n))
    order={name:i for i,name in enumerate(subjects)}
    rows=[];labels=[];parts=[];starts=[];recs=[]
    for m,w,s in items:
        if not len(w):continue
        j=order[m['subject']];part=0 if j<cuts[0] else (1 if j<cuts[1] else 2)
        rows.extend(w);labels.extend([m['subject']]*len(w));parts.extend([part]*len(w));recs.extend([m['record']]*len(w));starts.extend(s)
    w=np.stack(rows).astype('f4');np.savez_compressed(out/'panel.npz',ecg=w[:,:,0],ppg=w[:,:,1],subject=labels,partition=parts,start=starts,record=recs)
    report=dict(source=BASE,official_manifest_sha256=sha(manifest),records=[m for m,w,s in items],
                subjects=[subjects[:cuts[0]],subjects[cuts[0]:cuts[1]],subjects[cuts[1]:]],window_counts=np.bincount(parts).tolist(),
                total_source_signal_bytes=sum(m['bytes'] for m,w,s in items),panel_sha256=sha((out/'panel.npz').read_bytes()))
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(subjects),np.bincount(parts),report['total_source_signal_bytes'],flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('out',type=Path);prepare(a.parse_args().out)