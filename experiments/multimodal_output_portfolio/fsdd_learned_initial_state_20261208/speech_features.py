"""Train-set spectral normalization and speaker-excluded acoustic templates."""
import hashlib
import json
from pathlib import Path
import wave

import numpy as np


def read(path):
    return json.loads(Path(path).read_bytes())


def check(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def utterance(path):
    with wave.open(str(path),"rb") as wav:
        check((wav.getnchannels(),wav.getsampwidth(),wav.getframerate(),wav.getcomptype())==(1,2,8000,"NONE"),"Input PCM")
        signal=np.frombuffer(wav.readframes(wav.getnframes()),dtype="<i2").astype(np.float64)/32768
    emphasized=np.r_[signal[0],signal[1:]-.97*signal[:-1]]
    # 25 ms frames, 10 ms hop; pad both edges by half the window.
    padded=np.pad(emphasized,100)
    windows=np.lib.stride_tricks.sliding_window_view(padded,200)[::80]
    power=np.abs(np.fft.rfft(windows*np.hanning(200),n=256))**2
    freq=np.arange(129)*8000/256
    mel=lambda f:2595*np.log10(1+f/700)
    centers=700*(10**(np.linspace(mel(40),mel(3950),34)/2595)-1)
    filters=np.maximum(0,np.minimum((freq[:,None]-centers[:-2])/(centers[1:-1]-centers[:-2]),
                                   (centers[2:]-freq[:,None])/(centers[2:]-centers[1:-1])))
    filters/=filters.sum(axis=0).clip(min=1e-12)
    bands=np.log(np.maximum(power@filters,1e-7))
    positions=np.linspace(0,len(bands)-1,32)
    return np.stack([np.interp(positions,np.arange(len(bands)),bands[:,k]) for k in range(32)],axis=1)


def distances(query, templates, width=6):
    # Squared Euclidean per-band cost, scaled by a common 32-time horizon.
    sq=(templates**2).sum(2)[:,:,None]+(query**2).sum(1)[None,None,:]
    sq-=2*(templates@query.T)
    sq=np.maximum(sq,0)/32
    # Only a 6-bin neighborhood of the diagonal is legal.
    prev=np.full((len(templates),33),np.inf)
    prev[:,0]=0
    for t in range(32):
        current=np.full_like(prev,np.inf)
        for j in range(max(0,t-width),min(32,t+width+1)):
            current[:,j+1]=sq[:,t,j]+np.minimum(np.minimum(prev[:,j],prev[:,j+1]),current[:,j])
        prev=current
    return prev[:,-1]/32


def materialize(data_root, out, manifest_sha):
    manifest=Path(data_root)/"DATA_V2.json"
    check(sha(manifest)==manifest_sha,"Frozen data population")
    rows=read(manifest)["cases"]
    rows=sum((sorted([r for r in rows if r["split"]==s],key=lambda r:r["git_blob"]) for s in ("train","evaluation")),[])
    check(len(rows)==420 and sum(r["split"]=="train" for r in rows)==320,"Split")
    tensors=[]
    for row in rows:
        path=Path(data_root)/row["path"]
        check(sha(path)==row["sha256"],"WAV bytes")
        tensors.append(utterance(path))
    bands=np.stack(tensors)
    mean=bands[:320].mean(axis=(0,1))
    scale=bands[:320].std(axis=(0,1)).clip(min=1e-6)
    features=np.tanh((bands-mean)/scale/2)
    labels=np.array([r["digit"] for r in rows])
    speakers=np.array([r["speaker"] for r in rows])
    scores=[];nearest=[]
    for i, row in enumerate(rows):
        # The target digit of this query is never read in computing its evidence.
        legal=np.flatnonzero(speakers[:320]!=row["speaker"])
        check(len(legal)==(240 if i<320 else 320),"Speaker-excluded training templates")
        ds=distances(features[i],features[legal])
        nearest.append(int(labels[legal[ds.argmin()]]))
        by=[np.partition(ds[labels[legal]==digit],2)[:3].mean() for digit in range(10)]
        scores.append(-np.asarray(by)/.015)
    np.savez(out/"ACOUSTIC_TEMPLATES.npz",features=features,template_logits=np.stack(scores),nearest=np.array(nearest),
             labels=labels,train_mean=mean,train_scale=scale)
    write(out/"CASES.json",rows)
    info={"schema":"hepta.fsdd.learned-initial.templates.v1","cases":420,"training":320,"evaluation":100,
          "input_sha256":manifest_sha,"features_sha256":sha(out/"ACOUSTIC_TEMPLATES.npz"),"case_rows_sha256":sha(out/"CASES.json"),
          "query_target_used_in_compute":False,"train_templates_from_other_three_speakers":240,"evaluation_templates_from_four_train_speakers":320,
          "new_neural_calls":0,"new_core_steps":0}
    write(out/"COMPLETE.json",info)
