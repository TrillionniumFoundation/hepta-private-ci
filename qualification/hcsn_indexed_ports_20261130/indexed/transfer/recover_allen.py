"""Recover only the prespecified Allen binned arrays from public, SHA-bound NWB records."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import h5py
import numpy as np


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def text(value):
    return value.decode() if isinstance(value,bytes) else str(value)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("manifest",type=Path)
    ap.add_argument("destination",type=Path)
    args=ap.parse_args()
    args.destination.mkdir(parents=True,exist_ok=True)
    for rec in json.loads(args.manifest.read_text())["records"]:
        out=args.destination/(str(rec["donor"])+"-"+str(rec["specimen"])+".npz")
        if out.exists() and digest(out)==rec["data_sha256"]:
            continue
        with TemporaryDirectory() as tmp:
            nwb=Path(tmp)/"record.nwb"
            url="https://api.brain-map.org/api/v2/well_known_file_download/"+str(rec["nwb_file_id"])
            with urlopen(url,timeout=120) as response,nwb.open("wb") as f:
                while block:=response.read(1<<20):
                    f.write(block)
            if digest(nwb)!=rec["nwb_sha256"] or nwb.stat().st_size!=rec["nwb_bytes"]:
                raise ValueError("raw NWB identity differs")
            arrays={}
            with h5py.File(nwb,"r") as h:
                for idx,meta in enumerate(rec["sweeps"]):
                    name="Sweep_"+str(meta["sweep"])
                    s=h["stimulus/presentation"][name]
                    g=h["acquisition/timeseries"][name]
                    rate=float(s["starting_time"].attrs["rate"])
                    samples=round(.005*rate)
                    raw=s["data"][:].astype(float)
                    peak=np.max(raw[min(round(.5*rate),len(raw)//3):])
                    scales=np.array([1.,1e3,1e6,1e9,1e12])
                    amp=float(s["aibs_stimulus_amplitude_pa"][()])
                    scale=scales[np.argmin(abs(np.log(np.maximum(peak*scales,1e-70)/amp)))]
                    n=len(raw)//samples
                    assert n==meta["bins"] and rate==meta["sample_rate"]
                    cut=n*samples
                    cur=raw[:cut].reshape(n,samples).mean(1)*scale
                    vv=np.median(g["data"][:cut].astype(float).reshape(n,samples),axis=1)*meta["voltage_factor_to_mV"]
                    times=h["analysis/spike_times"][name][:]
                    loc=np.floor(times/.005+1e-10).astype(int)
                    cnt=np.bincount(loc[loc<n],minlength=n)
                    arrays["v"+str(idx)]=vv.astype("f4")
                    arrays["i"+str(idx)]=cur.astype("f4")
                    arrays["n"+str(idx)]=cnt.astype("u2")
            tmpout=Path(tmp)/"arrays.npz"
            np.savez_compressed(tmpout,**arrays)
            if digest(tmpout)!=rec["data_sha256"]:
                raise ValueError("binned compressed hash differs; compare upstream NumPy/zlib writer")
            out.write_bytes(tmpout.read_bytes())
            print(rec["nwb_file_id"],out.name,digest(out),flush=True)


if __name__=="__main__":
    main()
