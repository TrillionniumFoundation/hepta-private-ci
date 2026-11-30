"""Prepare LibriSpeech first-word features from official unmodified archives.

Usage: python speech_inputs.py DIR_CONTAINING_AUDIO_ARCHIVES speech.npz
No audio/text passages are written into the feature file or manifest.
"""
import argparse
import collections
import ctypes
import ctypes.util
import hashlib
import json
from pathlib import Path
import tarfile
import tempfile

import numpy as np
from scipy.fft import rfft
from scipy.signal import butter, sosfilt


class SoundInfo(ctypes.Structure):
    _fields_ = [("frames",ctypes.c_longlong),("samplerate",ctypes.c_int),
                ("channels",ctypes.c_int),("format",ctypes.c_int),
                ("sections",ctypes.c_int),("seekable",ctypes.c_int)]


def decode(path):
    lib = ctypes.CDLL(ctypes.util.find_library("sndfile"))
    lib.sf_open.argtypes = [ctypes.c_char_p,ctypes.c_int,ctypes.POINTER(SoundInfo)]
    lib.sf_open.restype = ctypes.c_void_p
    lib.sf_readf_float.argtypes = [ctypes.c_void_p,ctypes.POINTER(ctypes.c_float),ctypes.c_longlong]
    lib.sf_readf_float.restype = ctypes.c_longlong
    lib.sf_close.argtypes = [ctypes.c_void_p]
    info = SoundInfo()
    file = lib.sf_open(str(path).encode(), 0x10, ctypes.byref(info))
    if not file:
        raise ValueError("unreadable FLAC")
    try:
        assert info.samplerate == 16000 and info.channels == 1
        audio = np.empty(min(32000,info.frames),np.float32)
        read = lib.sf_readf_float(file, audio.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),len(audio))
        assert read == len(audio)
        return audio
    finally:
        lib.sf_close(file)


def fingerprint(path):
    with open(path,"rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def inventory(path):
    rows={}
    with tarfile.open(path,"r|gz") as archive:
        for member in archive:
            if member.name.endswith(".trans.txt"):
                for row in archive.extractfile(member):
                    uid,first,*_ = row.decode().strip().split()
                    assert uid not in rows
                    rows[uid] = first
    return rows


def logmel(x):
    if len(x)<16400: x=np.pad(x,(0,16400-len(x)))
    windows=np.lib.stride_tricks.sliding_window_view(x,400)[::160]
    power=(windows**2).mean(1)
    floor=max(np.quantile(power[:90],.9)*.01,1e-10)
    starts=np.flatnonzero(power[:60]>floor)
    start=int(starts[0]) if len(starts) else 0
    wav=np.pad(x[start*160:start*160+7920],(0,7920))[:7920]
    slices=np.lib.stride_tricks.sliding_window_view(wav,400)[::160]
    frequencies=np.fft.rfftfreq(512,1/16000)
    mel=lambda f:2595*np.log10(1+f/700)
    hz=lambda m:700*(10**(m/2595)-1)
    cuts=hz(np.linspace(mel(100),mel(7400),14))
    bank=np.stack([np.maximum(0,np.minimum((frequencies-a)/(b-a),(c-frequencies)/(c-b)))
                   for a,b,c in zip(cuts,cuts[1:],cuts[2:])])
    spectrum=np.abs(rfft(slices*np.hanning(400),512,axis=1))**2
    return np.log(np.maximum(spectrum@bank.T,1e-8)).reshape(16,3,12).mean(1).astype(np.float32)


def telephone(x,uid):
    key=int.from_bytes(hashlib.sha256(("audio-channel:"+uid).encode()).digest()[:8],"little")
    filt=sosfilt(butter(4,[350,2700],fs=16000,btype="bandpass",output="sos"),x)
    gen=np.random.default_rng(key)
    noise=sosfilt(butter(3,[350,2700],fs=16000,btype="bandpass",output="sos"),gen.normal(size=len(x)))
    noise*=np.sqrt(np.mean(filt**2)/(np.mean(noise**2)*10**.8+1e-15))
    scaled=np.clip((filt+noise)/max(np.max(np.abs(filt+noise)),1e-8),-1.,1.)
    comp=np.sign(scaled)*np.log1p(255.*np.abs(scaled))/np.log(256.)
    quant=np.round((comp+1.)*127.5)/127.5-1.
    return np.sign(quant)*np.expm1(np.abs(quant)*np.log(256.))/255.


def prepare(source, out):
    names={"train":"train-clean-5.tar.gz","dev":"dev-clean-2.tar.gz","test":"test-clean.tar.gz"}
    rows={key:inventory(source/f) for key,f in names.items()}
    counts=collections.Counter(rows["train"].values())
    lexemes=sorted(counts,key=lambda w:(-counts[w],w))[:4]
    accum,manifest={},{"words":lexemes,"archives":{},"speakers":{},"samples":{}}
    used=set()
    with tempfile.TemporaryDirectory() as scratch:
        codec_file=Path(scratch)/"clip.flac"
        for key,name in names.items():
            wanted={uid:word for uid,word in rows[key].items() if word in lexemes}
            tokens=sorted(wanted)
            ix={uid:i for i,uid in enumerate(tokens)}
            speakers=set(uid.split('-')[0] for uid in tokens)
            assert not speakers & used
            used|=speakers
            xs=np.empty((len(tokens),16,12),np.float32)
            xn=np.empty_like(xs)
            seen=set()
            file=source/name
            manifest["archives"][name]=fingerprint(file)
            manifest["speakers"][key]=sorted(speakers)
            manifest["samples"][key]=dict(collections.Counter(wanted.values()))
            with tarfile.open(file,"r|gz") as archive:
                for member in archive:
                    if not member.name.endswith(".flac"):continue
                    uid=Path(member.name).stem
                    if uid not in wanted:continue
                    assert uid not in seen
                    seen.add(uid)
                    codec_file.write_bytes(archive.extractfile(member).read())
                    audio=decode(codec_file)
                    xs[ix[uid]]=logmel(audio)
                    xn[ix[uid]]=logmel(telephone(audio,uid))
            assert seen == set(tokens)
            accum.update({key+"_old":xs,key+"_new":xn,key+"_ids":np.array(tokens),
                          key+"_y":np.array([lexemes.index(wanted[i]) for i in tokens])})
    np.savez_compressed(out,**accum)
    manifest["features_sha256"]=fingerprint(out)
    out.with_suffix(".manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(manifest["samples"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("out",type=Path)
    a=parser.parse_args()
    prepare(a.source,a.out)
