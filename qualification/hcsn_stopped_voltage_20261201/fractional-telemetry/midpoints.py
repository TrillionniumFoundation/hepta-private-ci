"""Recover observed intermediate voltages while reproducing every published landmark."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import time
import urllib.request
import zipfile
import numpy as np

AGES=(5,10,15)
PIN="978549db24bf0a352466b4b0bd95b0e50ec051f8"
PREFIX=f"https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/{PIN}/qualification/hcsn_indexed_ports_20261130/lamperti/ephys/"
EPFL="https://lcnwww.epfl.ch/gerstner/QuantNeuronMod2007/Challenge_BBPdataset.zip"

def grab(url,path,digest=None):
    def valid():
        if not path.is_file():
            return False
        if digest is None:
            return True
        with path.open("rb") as f:
            return hashlib.file_digest(f,"sha256").hexdigest()==digest
    if valid():
        return
    for i in range(3):
        try:
            tmp=path.with_suffix(".part")
            with urllib.request.urlopen(url,timeout=90) as src,tmp.open("wb") as out:
                shutil.copyfileobj(src,out,length=1<<20)
            if digest:
                with tmp.open("rb") as f:
                    assert hashlib.file_digest(f,"sha256").hexdigest()==digest
            tmp.replace(path)
            return
        except (OSError,AssertionError):
            if i==2: raise
            time.sleep(1+i)

def sweep(v,fs,a,b,p,num,spikes):
    n=round(.020*fs)
    smooth=max(1,round(.0002*fs))
    rows=[]
    mid=[]
    for j in range(a+smooth-1,b-n,n):
        end=j+n
        phase=min(3,int(4*(j-a)/(b-a)))
        if phase!=min(3,int(4*(end-1-a)/(b-a))): continue
        if not -85<=v[j]<=-45 or np.any((spikes>j/fs-.015)&(spikes<=j/fs)): continue
        path=v[j:end+1]
        cross=np.where((path[:-1]<-40)&(path[1:]>=-40))[0]
        has=len(cross)>0
        t=20.
        if has:
            k=cross[0]
            t=1000/fs*(k+(-40-path[k])/(path[k+1]-path[k]))
        x=(-40-v[j])/20.
        row=[x,round(p/10.)/10.,-1+(phase+.5)/2,t,int(has),0. if has else (-40-v[end])/20., num]
        level=v[j-smooth+1:j+1].mean()
        for ms in (2,8):
            k=j-round(ms*.001*fs)
            row.append(np.arcsinh((level-v[k-smooth+1:k+1].mean())/ms))
        rows.append(row)
        mid.append([(-40-v[j+round(ms*.001*fs)])/20 if ms<t else None for ms in AGES])
    return rows,mid

def exact(new,old):
    new=np.asarray(new)
    old=np.asarray(old)
    assert new.shape==old.shape,(new.shape,old.shape)
    if len(old):
        error=float(np.max(abs(new-old)))
        if error>1e-8: raise ValueError(("landmark mismatch",error))
    else: error=0.
    return error

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("data",type=Path)
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    d=args.data
    d.mkdir(parents=True,exist_ok=True)
    for name in ("history_epfl.json.gz","hazard_external.json.gz","hazard_external_manifest.json.gz"):
        grab(PREFIX+name,d/name)
    with gzip.open(d/"hazard_external_manifest.json.gz") as fs: manifest=json.load(fs)
    mouse=json.load(gzip.open(d/"hazard_external.json.gz"))
    rat=json.load(gzip.open(d/"history_epfl.json.gz"))
    rawdir=d/"mouse"
    rawdir.mkdir(exist_ok=True)
    def mouse_one(rec):
        import h5py
        identity=str(rec["donor"])
        raw=rawdir/(identity+".nwb")
        grab(rec["url"],raw,rec["sha256"])
        rows,mid=[],[]
        with h5py.File(raw) as f:
            for sw in rec["sweeps"]:
                key="Sweep_"+str(sw["sweep"])
                g=f["acquisition/timeseries"][key]
                fs=float(g["starting_time"].attrs["rate"])
                v=np.asarray(g["data"],float)*sw["nwb_voltage_to_mV"]
                sp=f["analysis/spike_times"][key][:]
                rr,mm=sweep(v,fs,round(sw["steady_start_rel_s"]*fs),round(sw["steady_end_rel_s"]*fs),sw["measured_pA"],sw["sweep"],sp)
                rows.extend(rr)
                mid.extend(mm)
        return identity,dict(mid=mid,error=exact(rows,mouse[identity]["rows"]),raw_sha256=rec["sha256"])
    ratzip=d/"epfl-b.zip"
    grab(EPFL,ratzip,"5620feec68952003e8e9ea7358241f8f865ddad9627ce896fe954f9fcd6b8946")
    rats={}
    with zipfile.ZipFile(ratzip) as z:
        for cell,old in rat.items():
            rows,mid=[],[]
            files=sorted(s for s in z.namelist() if re.fullmatch('Challenge_BBPdataset/'+cell+'/train/train3/[^/]+[.]asc',s))
            for trace in old["traces"]:
                t,i,v=np.loadtxt(io.BytesIO(z.read(trace["file"])),skiprows=3).T
                fs=trace["rate_hz"]; a,b=[round(s*fs) for s in trace["interval_seconds"]]
                spikes=(np.where((v[:-1]<-20)&(v[1:]>=-20))[0]+1)/fs
                rr,mm=sweep(v,fs,a,b,trace["current_pA"],files.index(trace["file"]),spikes)
                rows.extend(rr)
                mid.extend(mm)
            rats[cell]=dict(mid=mid,error=exact(rows,old["rows"]),raw_sha256=old["archive_sha256"])
    print("rat landmarks verified",sum(len(r["mid"]) for r in rats.values()),flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        mice={}
        for identity,result in pool.map(mouse_one,manifest["records"]):
            mice[identity]=result
            print("verified",identity,len(result["mid"]),result["error"],flush=True)
    assert set(mouse)==set(mice)
    args.output.write_text(json.dumps({"sixth":mice,"rat":rats},separators=(",",":"),allow_nan=False)+"\n")

if __name__=="__main__":
    main()
