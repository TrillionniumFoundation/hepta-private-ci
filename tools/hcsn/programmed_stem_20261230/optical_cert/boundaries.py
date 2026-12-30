"""Synthetic tie, quantization and out-of-domain controls. Existing classifier unchanged."""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np
from fixed import Q, D, HERE, consumer, quant
from verify import args, load, pin, sha, stable_top13, transfer


def example(cpu, kind):
    # All templates are identical, one per class. Field rows 0..5 vote class 0,
    # rows 6..12 class 1. The only difference is which support row falls outside k=12.
    unit = np.zeros((1,D))
    unit[0,0] = 1
    c = np.repeat(unit,10,axis=0)
    x = np.repeat(unit,13,axis=0)
    field = np.eye(10)[[0]*6+[1]*7]
    if kind == "permuted":
        field = field[::-1].copy()
    if kind == "near":
        x[:12,0], x[:12,1] = np.cos(2e-5), np.sin(2e-5)
    assert abs(np.linalg.norm(x,axis=1)-1).max() < 1e-14
    ids = np.arange(10)
    real = transfer.readout(unit,c,ids,x,field,field)[2]
    d = unit@x.T
    fq = stable_top13(d)[0]
    q, _, integer, _, _, z, pred = cpu.scores(unit,x,c,ids,field)
    return dict(real_top12=fq[:12].tolist(), q24_top12=integer[0,:12].tolist(),
                f64_prediction=int(real.argmax(1)[0]), q24_prediction=int(pred[0]),
                f64_class_0_1=real[0,:2].tolist(), q24_class_0_1=(z[0,:2]/(4*Q*Q)).tolist(),
                f64_13th_minus_first_dot=float(d[0,12]-d[0,0]),
                q24_13th_minus_first_dot=int(q[0,12]-q[0,0]))


def checked_images(images):
    # Separate proposed ingress validation. Does not change any published prediction.
    if (not isinstance(images,np.ndarray) or images.ndim!=3 or images.shape[1:]!=(8,8)
            or not images.size or images.dtype.kind not in "iu" or images.min()<0 or images.max()>16
            or (np.ptp(images.astype(np.int64),axis=(1,2))==0).any()):
        raise ValueError("expected nonconstant integer 8x8 pixel-count arrays")
    return transfer.embed(images, "clock")


def rejection():
    count=0
    for k in range(17):
        try:
            transfer.embed(np.full((1,8,8),k), "clock")
        except ValueError:
            count+=1
    assert count==17
    base=np.arange(64).reshape(1,8,8)%17
    cases=[base-1,base+1,base*.5,base.astype(bool),base[:0],base[:,1:],base.reshape(-1,64),
           np.full((1,8,8),np.nan),np.full((1,8,8),np.inf),np.zeros((1,8,8),int)]
    for x in cases:
        try:
            checked_images(x)
        except ValueError:
            continue
        raise AssertionError("invalid image accepted")
    for val in (float("nan"), float("inf"), 1.1, -1.1):
        try:
            quant([val])
        except ValueError:
            continue
        raise AssertionError("fixed-point input outside declared interval")
    return dict(original_constant_rejections=count, proposed_ingress_rejections=len(cases),
                q24_nonfinite_or_outside_rejections=4)


def unknowns(cpu,x,c,y,v):
    # These pixel arrays have no digit labels. Quantify compulsory outputs, not accuracy.
    impulse = (16*np.eye(64,dtype=np.int32)).reshape(-1,8,8)
    checker = 16*(np.indices((8,8)).sum(0)%2)
    cases=dict(single=impulse, single_hole=16-impulse, checker=np.stack([checker,16-checker]),
               binary_noise=16*np.random.default_rng(271828).integers(0,2,size=(256,8,8)))
    rows={}
    for key, pixels in cases.items():
        a=checked_images(pixels)
        scores=transfer.readout(a,c,y,x,v,v)[2]
        q=cpu.scores(a,x,c,y,v)
        confidence=scores.max(1)
        rows[key]=dict(n=len(a), forced_outputs=len(a), max_score=float(confidence.max()),
                       repeated_digit_scores_above_half=int((confidence>.5).sum()),
                       class_counts=np.bincount(scores.argmax(1),minlength=10).tolist(),
                       class_changes_q24=int((scores.argmax(1)!=q[-1]).sum()))
    return rows


def run(data,heads,child):
    report=pin()
    _,x,c,y,v,_ = load(data,heads,child,report)
    with consumer(json.loads((HERE/"EXP_Q56.json").read_text())) as cpu:
        ties={k:example(cpu,k) for k in ("exact","permuted","near")}
        assert [(q["f64_prediction"],q["q24_prediction"]) for q in ties.values()] == [(0,0),(1,1),(1,0)]
        ood=unknowns(cpu,x,c,y,v)
    return dict(scope="Post hoc synthetic diagnostics, no new selection or threshold",
                ties=ties, invalid=rejection(), unlabeled=ood,
                sources={p:sha(HERE/p) for p in ("boundaries.py","RESULTS.json","consumer.cpp")})


if __name__ == "__main__":
    print(json.dumps(run(**args()),sort_keys=True,indent=2,allow_nan=False))
