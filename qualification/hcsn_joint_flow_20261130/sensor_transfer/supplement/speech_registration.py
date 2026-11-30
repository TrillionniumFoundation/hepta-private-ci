"""Acquire clean, original-auto, noise-aware-auto and clean-aligned telephone features."""
import argparse
from pathlib import Path
import sys
import tarfile
import tempfile
import numpy as np
from scipy.fft import rfft

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from speech_inputs import decode, telephone


def onset(x, robust):
    x=np.pad(x,(0,max(16400-len(x),0)))
    w=np.lib.stride_tricks.sliding_window_view(x,400)[::160]
    power=np.mean(w*w,1)
    a,b=np.quantile(power[:90],[.2,.9])
    floor=max(1e-10, .01*b, a+.12*(b-a) if robust else 0.)
    good=np.flatnonzero(power[:60]>floor)
    return int(good[0]) if len(good) else 0


def encode(x,offset):
    y=np.pad(x[offset*160:offset*160+7920],(0,7920))[:7920]
    w=np.lib.stride_tricks.sliding_window_view(y,400)[::160]
    h=np.fft.rfftfreq(512,1/16000)
    cuts=700*(10**(np.linspace(np.log10(1+100/700),np.log10(1+7400/700),14))-1.)
    bank=np.stack([np.clip(np.minimum((h-a)/(b-a),(c-h)/(c-b)),0,1) for a,b,c in zip(cuts,cuts[1:],cuts[2:])])
    pow=np.abs(rfft(w*np.hanning(400),512,axis=1))**2
    return np.log(np.maximum(pow@bank.T,1e-8)).reshape(16,3,12).mean(1).astype('f')


def main(archives,base,out):
    names={"train":"train-clean-5.tar.gz","dev":"dev-clean-2.tar.gz","test":"test-clean.tar.gz"}
    record={}
    with np.load(base) as ds,tempfile.TemporaryDirectory() as scratch:
        for s,name in names.items():
            ix={v:i for i,v in enumerate(ds[s+"_ids"])}
            frames={k:np.empty_like(ds[s+"_old"]) for k in ["robust_old","robust_new","oracle_new"]}
            shifts=np.empty((len(ix),4),int)
            with tarfile.open(archives/name,"r|gz") as ar:
                for m in ar:
                    i=Path(m.name).stem
                    if not m.name.endswith(".flac") or i not in ix:continue
                    j=ix[i]
                    tmp=Path(scratch)/"wave.flac";tmp.write_bytes(ar.extractfile(m).read())
                    x=decode(tmp);y=telephone(x,i)
                    co,no,cr,nr=[onset(a,r) for a,r in [(x,False),(y,False),(x,True),(y,True)]]
                    assert np.max(abs(encode(x,co)-ds[s+"_old"][j]))<1e-4
                    assert np.max(abs(encode(y,no)-ds[s+"_new"][j]))<1e-4
                    frames["robust_old"][j]=encode(x,cr)
                    frames["robust_new"][j]=encode(y,nr)
                    frames["oracle_new"][j]=encode(y,co)
                    shifts[j]=[co,no,cr,nr]
            record.update({s+"_"+k:v for k,v in frames.items()})
            record[s+"_shifts"]=shifts
    np.savez_compressed(out,**record)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("archives","base","out"):p.add_argument(n,type=Path)
    a=p.parse_args();main(a.archives,a.base,a.out)
