"""Repeatable, offline, entirely synthetic development checks. Prints aggregate JSON."""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import receipt_audio as r


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def reference_dtw(d):
    n,m = d.shape
    v = np.full((n+1,m+1),np.inf)
    v[0,0] = 0
    for i in range(1,n+1):
        for j in range(1,m+1):
            x = d[i-1,j-1]
            v[i,j] = min(v[i-1,j-1]+2*x, v[i-1,j]+x+r.GAP, v[i,j-1]+x+r.GAP)
    return v[n,m]/(n+m)


def contracts():
    checked = 0
    for n in range(1,8):
        for m in range(1,8):
            a = (np.arange(n*m*3).reshape(3,n,m)*13 % 59)/59
            expect = [reference_dtw(d) for d in a]
            require(np.allclose(expect,r._dtw(a),rtol=0,atol=1e-12),"alignment")
            checked += len(a)
    for buf in (b"",bytes(32000),b"\x12\x01"*1000):
        out = r.score(buf)
        require(out["digit"] is None and out["reason"]=="no_signal","silence")
        require(r.recognize(buf)==(None,1.0),"confidence")
    try:
        r.recognize(b"x")
    except ValueError:
        pass
    else:
        raise AssertionError("broken sample")
    tie = r._result([0.1,0.1]+[1.0]*16)
    require(tie["digit"] is None and tie["reason"]=="ambiguous","tie")
    high = r._result([1.0]+[2.0]*17)
    require(high["digit"] is None and high["reason"]=="distance","distance")
    neg = r._result([0.2]*10+[0.05]*8)
    require(neg["digit"] is None and neg["reason"]=="negative","denial")
    return checked


def empty():
    return dict(digit_correct=0,digit_wrong=0,digit_declined=0,
                negative_accepted=0,negative_declined=0)


def collect(row,index,prediction):
    if index<10:
        name = "digit_declined" if prediction is None else (
            "digit_correct" if prediction==index else "digit_wrong")
    else:
        name = "negative_declined" if prediction is None else "negative_accepted"
    row[name] += 1


def nearest(costs):
    k = int(np.argmin(costs))
    return k if k<10 else None


def orderless(pcm):
    x = r._features(pcm,r.WARP).mean(axis=1)
    penalty = r.WARP_REG*np.abs(np.log(np.array(r.WARP)))
    return nearest([np.min(np.sum((x-y.mean(axis=0))**2,axis=1)+penalty)
                    for y in r._dictionary()])


def evaluate(voice):
    summary = {k:empty() for k in ("mean_nearest","dtw_nearest","final","padded_half_gain")}
    template = hashlib.sha256()
    for i,w in enumerate(r.WORDS):
        pcm = r._synthesize(w,voice)
        template.update(len(pcm).to_bytes(8,"big"))
        template.update(pcm)
        out = r.score(pcm)
        require(len(out["costs"])==10 and list(out["negative_costs"])==list(r.NEGATIVES),
                "class list")
        require((out["digit"] is None)==(out["reject_score"]>=0),"gate")
        require(0<=out["confidence"]<=1 and out["confidence"]==abs(out["reject_score"]),
                "confidence")
        all_dist = out["costs"]+list(out["negative_costs"].values())
        require(np.isfinite(all_dist).all() and min(all_dist)>=0,"finite costs")
        if voice=="slt":
            require(all_dist[i]<1e-10,"reference should match itself")
        if i==1:
            require(r.recognize(pcm)==(out["digit"],out["confidence"]),"API consistency")
        collect(summary["mean_nearest"],i,orderless(pcm))
        collect(summary["dtw_nearest"],i,nearest(all_dist))
        collect(summary["final"],i,out["digit"])
        half = (np.frombuffer(pcm,dtype="<i2")//2).astype("<i2").tobytes()
        changed = bytes(2*1216)+half+bytes(2*848)
        collect(summary["padded_half_gain"],i,r.recognize(changed)[0])
    return dict(concatenated_length_prefixed_pcm_sha256=template.hexdigest(),counts=summary)


def run():
    return {"alignments":contracts(),"reference":"slt","development":"rms",
            "vocabulary":len(r.WORDS),"voices":{v:evaluate(v) for v in ("slt","rms")}}


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
