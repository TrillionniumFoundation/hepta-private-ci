"""Independent speaker-held-out class addition, conditional on published MFCCs."""
import gzip
import hashlib
import json
from pathlib import Path
import re

import numpy as np
from cpu_replay import ROOT, SEEDS
from quadratic import trial


def read(name,count):
    p=ROOT/name
    data=p.read_bytes()
    blocks=re.split(rb"\r?\n[ \t]*\r?\n(?:[ \t]*\r?\n)*",data.strip())
    assert len(blocks)==count,(len(blocks),count)
    recordings=[]
    for b in blocks:
        v=np.fromstring(b.decode("ascii"),sep=" ")
        assert v.size%13==0 and v.size>=4*13
        frames=v.reshape(-1,13)
        assert np.isfinite(frames).all()
        recordings.append(frames)
    return recordings,np.repeat(np.arange(10),count//10),hashlib.sha256(data).hexdigest()


def vectorize(recordings,mode,stream):
    feats=[]
    for i,rows in enumerate(recordings):
        n=len(rows); xx=rows
        if mode=="shuffled":
            rng=np.random.default_rng(np.random.SeedSequence([28019,stream,i]))
            xx=rows[rng.permutation(n)]
        bins=np.arange(4)*n/4
        px=np.arange(n)
        weights=np.maximum(0,np.minimum(bins[:,None]+n/4,px+1)-np.maximum(bins[:,None],px))/(n/4)
        order=weights@xx
        std=np.std(xx[:,:12],axis=0)
        assert np.allclose(weights@xx[::-1],order[::-1],atol=1e-12)
        feats.append(np.r_[order.ravel(),std])
    return np.array(feats)


def main():
    tr,y,h=read("Train_Arabic_Digit.txt",6600)
    te,t,g=read("Test_Arabic_Digit.txt",2200)
    out={"hashes":{"Train_Arabic_Digit.txt":h,"Test_Arabic_Digit.txt":g},
         "train_speakers":66,"test_speakers":22,"train_utterances":6600,"test_utterances":2200,"protocols":{}}
    summ={}
    for mode in ("chronological","shuffled"):
        train=(vectorize(tr,mode,1),y)
        test=(vectorize(te,mode,2),t)
        records=[trial(train,test,s,rv) for s in SEEDS for rv in (False,True)]
        out["protocols"][mode]=records
        summary={}
        for method in ("lda","half","cv","joint"):
            a=[r["methods"][method] for r in records]
            comp=[r["methods"]["joint"] for r in records]
            summary[method]={k:float(np.mean([v[k] for v in a])) for k in ("new","old")}
            summary[method]["median_fit_ms"]=float(np.median([v["fit_ms"] for v in a]))
            if method!="joint":
                summary[method]["within_1pp_both"]=sum(all(v[k]>=c[k]-.01 for k in ("new","old")) for v,c in zip(a,comp))
                summary[method]["max_abs_centered_error"]=max(v["max_centered_score_difference"] for v in a)
        summ[mode]=summary
        print(mode,json.dumps(summary),flush=True)
    raw=json.dumps(out,allow_nan=False,separators=(",",":")).encode()
    Path("speech_trials.json.gz").write_bytes(gzip.compress(raw,mtime=0))
    Path("speech_summary.json").write_text(json.dumps(summ,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
