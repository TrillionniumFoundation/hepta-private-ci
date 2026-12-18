"""A reversible, spiking wire. Only m crosses the layer boundary.

All feedback is from the clean sender state, quantization is on the receiver
link. Projection and recurrent weights are programmed before seeing any data.
"""
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.linalg import cho_solve, cholesky
from experiment import load_data
from direct_readout import kernel
import flow

H = 16
Q = .05
R = 3.


def params(d, scale):
    p = flow.init("excitable",d,H,10,np.random.default_rng(142857))
    p["win"] = scale*np.linalg.qr(p["win"].T)[0].T
    p["w"] = Q*np.roll(np.eye(H),1,axis=1)
    p["b"][:] = 0
    return p


def encode(data,p):
    u = data / np.sqrt(R**2 + np.sum(data**2,axis=2,keepdims=True))
    return flow.run("excitable",p,u)[3]


def decode(wire,p,scale):
    m0 = np.pad(wire[:,:-1],((0,0),(1,0),(0,0)))
    x1 = .32+(.25/.65)*(wire-.35*m0)
    x0 = np.pad(x1[:,:-1],((0,0),(1,0),(0,0)),constant_values=.32)
    c,panic,_,_ = flow.forces(x0)
    regen = 1.8*(panic-flow.P0)
    a = np.zeros_like(wire)
    for t in range(1,wire.shape[1]):
        a[:,t] = .848*a[:,t-1] + .152*regen[:,t-1]
    v = ((x1-x0)/.38+(x0-.32)+.8*(c-flow.C0)+regen-a)/.45
    unsafe = np.any(abs(v)>=1,axis=(1,2))
    # Continuation only for reporting invalid cases, never count these as decoded.
    logits = np.arctanh(np.clip(v,-1+1e-12,1-1e-12)) - m0@p["w"]
    z = (logits @ p["win"].T) / scale**2
    rad = 1-np.sum(z**2,axis=2,keepdims=True)
    unsafe |= (rad<=0).any(axis=(1,2))
    out = R*z/np.sqrt(np.maximum(rad,1e-14))
    return out,unsafe,float(abs(v).max()),float(rad.min())


def fit_eval(features,data):
    f, dev, test = [x.reshape(len(x),-1) for x in features]
    y = np.eye(10)[data[0][1]]
    scale = 2*np.var(f,axis=0).sum()
    L = cholesky(kernel(f,f,scale)+.05*np.eye(len(y)),lower=True)
    coef = cho_solve((L,True),y)
    return kernel(dev,f,scale)@coef,kernel(test,f,scale)@coef


def test(task, scale):
    data = load_data(task)
    xs = [u[0] for u in data]
    ref = fit_eval(xs,data)
    result = dict(raw_hits=int((ref[1].argmax(1)==data[-1][1]).sum()),n=len(xs[-1]),cases=[])
    for bits in (None,24,16,12,8):
        start = perf_counter()
        p = params(xs[0].shape[2], scale)
        feats = []
        splits = []
        ok = True
        for u in xs:
            s = encode(u,p)
            m = s["wire"]
            if bits is not None:
                m = np.rint(m*(2**bits))/(2**bits)
            restored,bad,vpeak,minrad = decode(m,p,scale)
            ok &= not bad.any()
            error = (restored-u)[~bad]
            feats.append(restored)
            splits.append(dict(n=len(u), domain_failures=int(bad.sum()),
                               peak_tanh=vpeak, min_rad=minrad,
                               max_error=float(abs(error).max()) if error.size else None,
                               rms=float(np.sqrt(np.mean(error**2))) if error.size else None,
                               down_per_cell_step=s["down_per_cell_step"], repeat=s["repeat"]))
        d = dict(fractional_bits=bits,panels=splits)
        if ok:
            scores = fit_eval(feats,data)
            d["total_s"] = perf_counter()-start
            d.update(test_hits=int((scores[1].argmax(1)==data[-1][1]).sum()),
                     changed=int((scores[1].argmax(1)!=ref[1].argmax(1)).sum()),
                     max_test_score_error=float(abs(scores[1]-ref[1]).max()))
        else:
            d["rejected"] = True
        if bits is None:
            assert ok and d["changed"] == 0 and max(k["max_error"] for k in splits)<1e-9
        result["cases"].append(d)
    return result


if __name__ == "__main__":
    out = {f"{t}_{a}":test(t,a) for t in ("audio","digits") for a in (.8,3.2)}
    Path("lossless.json").write_text(json.dumps(out,allow_nan=False,indent=2)+"\n")
    for t,r in out.items():
        print(t, r["raw_hits"], [(a["fractional_bits"], a.get("changed"),a.get("test_hits"),
                                   a["panels"][-1]["down_per_cell_step"]) for a in r["cases"]])
