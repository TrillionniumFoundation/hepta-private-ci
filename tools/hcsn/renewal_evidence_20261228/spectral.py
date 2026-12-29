"""Fast, approximate CPU consumer for the exact analytic initialization only.

Arbitrary dense body changes invalidate these formulas. Do not substitute this
path for a measured materialized F32 execution. No stored wide matrices read.
"""
import argparse
import json
import math
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.fft import dct, idct

from .evaluate import scenarios, real_metrics, route
from .program import FAST, SLOW, AMPLITUDE, CONTRAST, roles
from .runtime import config_for, FAMILIES, scan, linear


def synthesis(x):
    return idct(x, type=2, norm="ortho", workers=1)


def analysis(x):
    return dct(x, type=2, norm="ortho", workers=1)


def permute(z, row, col):
    return np.roll(synthesis(np.roll(z,col,axis=-1)), -row, axis=-1)


def columns(d):
    i = np.arange(d)[:,None]
    j = np.arange(40)[None,:]
    c = np.cos((math.pi/d)*(i+.5)*j)*math.sqrt(2./d)
    c[((2*i+1)*j)%(2*d)==d] = 0
    c[:,0] = 1/math.sqrt(d)
    return c


def forward(size, x, reset=False):
    cfg = config_for(size)
    if x.dtype != np.float32 or x.ndim!=3 or x.shape[2]!=32 or not (abs(x)<=1).all():
        raise ValueError("invalid event")
    d = cfg.width
    s = math.sqrt(d)/8
    c = columns(d)
    h = linear(x,(s*c[:,:32]).astype(np.float32),0.)
    idx = np.arange(d)%16
    lanes = (idx//2)%4
    sign = np.float32(1-2*(idx%2))
    dt = np.where(idx<8,FAST,SLOW)
    t0 = (np.log((dt-.05)/(1-dt))-4).astype(np.float32)
    factor = s/(math.sqrt(cfg.layers)*(d//16)*CONTRAST)
    for j in range(cfg.layers):
        norm = h/np.sqrt(np.mean(h*h,axis=-1,keepdims=True)+cfg.rms_eps)
        proj = analysis(norm)[...,:8] * (4/math.sqrt(d))
        drive = .02*permute(norm,17*j+1,31*j+3)+AMPLITUDE*sign*proj[...,lanes]
        clock = .02*permute(norm[...,::-1],29*j+5,11*j)+4*proj[...,4+lanes]+t0
        gate = .025*permute(norm,37*j+7,23*j+9)
        z,_ = scan(drive,clock,reset=reset)
        mixed = z/(1+np.exp(-gate))
        v = mixed.reshape(*mixed.shape[:-1],d//16,8,2)
        modes = (v[...,0]-v[...,1]).sum(axis=-2)
        carry = linear(modes,c[:,32:40].astype(np.float32),0.)
        h += (.001*analysis(mixed)+factor*carry)*cfg.effective_residual_scale
    return {k:linear(h,*roles(c,k)) for k in FAMILIES}


def evaluate(root, size):
    panel, x, y = scenarios()
    n = len(panel)
    cost = x[n:,:,8:12]
    allowed = x[n:,:,12:16].astype(bool)
    t = perf_counter()
    # Process one stream at a time to bound temporary arrays.
    records = [forward(size,a[None]) for a in x]
    outputs = {k:np.concatenate([r[k] for r in records]) for k in FAMILIES}
    seconds = perf_counter()-t
    with np.load(root/size/"predictions.npz",allow_pickle=False) as data:
        if not np.array_equal(data["x"],x):
            raise ValueError("event mismatch")
        maximum = {k:float(abs(outputs[k]-data[k]).max()) for k in outputs}
        def choose(v):
            scores = np.where(allowed,v[n:],-np.inf)
            return np.argmax(np.concatenate([np.zeros_like(scores[...,:1]),scores],axis=-1),axis=-1)
        changes = int(np.sum(choose(outputs["ACT"])!=choose(data["ACT"])))
    actual = real_metrics(panel,outputs["PRED"])
    synthetic = route(outputs["ACT"][n:],allowed,cost,y)
    return dict(size=size, seconds=seconds, cpu_streams=len(x), events_per_stream=x.shape[1],
                maximum=maximum, changed_actions=changes, brier=actual["brier"],
                mean_gain=synthetic["average"], within_2e_minus5=max(maximum.values())<2e-5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replays", type=Path)
    parser.add_argument("sizes",nargs="+")
    args = parser.parse_args()
    for size in args.sizes:
        print(json.dumps(evaluate(args.replays,size)),flush=True)
