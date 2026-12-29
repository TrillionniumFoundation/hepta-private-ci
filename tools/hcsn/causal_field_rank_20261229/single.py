"""Post-hoc odd-field projection. Compare real tangent, finite impulse and Q24 paths."""
from pathlib import Path
import argparse
import json
import sys
import tempfile
import numpy as np

from increment import HERE, Native, PINS, digest, load, tests, targets, score, check
from tangent import coefficients


def linear(model,x,weights):
    # One real state pair per coordinate, with the equilibrium coefficients fixed.
    # A batched forward evaluation, not a throughput benchmark.
    n,t,_ = x.shape
    d = model.d
    h = x.astype("d")@model.input.astype("d").T
    for layer in range(model.layers):
        db,g,da,kb,ka,out,_ = coefficients(model,layer)
        raw = (h.reshape(-1,d)@model.matrix(layer,0).astype("d").T).reshape(n,t,d)
        mix = np.empty_like(raw)
        b,a = np.zeros((2,n,d))
        for clock in range(t):
            b,a = db*b+g*a+kb*raw[:,clock],da*a+ka*raw[:,clock]
            mix[:,clock] = out*b
        h += (mix.reshape(-1,d)@model.matrix(layer,3).astype("d").T).reshape(n,t,d)
    return h@weights[:,:-1].astype("d").T


def run(size,folder,op):
    model = load(size)
    w = np.load(folder/(size+"-odd.npy"),allow_pickle=False)
    pins = json.loads((HERE/"AUXILIARY.json").read_bytes())
    check(digest(w)==pins[size+"-odd.npy"]["array_sha256"],"odd weights")
    x,groups = tests()
    i,t,j = np.indices((16,6,32))
    pattern = ((((29*i+19*t+23*j+7*i*t+13*j*t+11*i*j)%43)-21)/32).astype("f")
    pattern[:,2,4:] = 0
    pattern[:,5] = 0
    x = np.concatenate((x,pattern))
    groups["delayed_combination"] = slice(80,96)
    y = targets(x)
    features,states = model.run(np.concatenate((x,-x)),native=op)
    del states
    both = features@w.T
    dual = (both[:len(x)]-both[len(x):])*.5
    del features,both
    single = linear(model,x,w)
    impulses = np.zeros((32,24,32))
    impulses[:,0] = np.eye(32)
    mark = linear(model,impulses,w)
    convolution = np.zeros_like(single)
    for i in range(6):
        for j in range(i+1):
            convolution[:,i] += x[:,j]@mark[:,i-j]
    drift = float(abs(convolution-single).max())
    check(drift<1e-10,"linear convolution")
    result = {}
    for name,idx in groups.items():
        mass = abs(y[idx]).sum()
        result[name] = dict(single=score(y[idx],single[idx]),dual=score(y[idx],dual[idx]),
                            discrepancy_over_target=float(abs(single[idx]-dual[idx]).sum()/mass))
    # Diagnostic only, no recalibration. Held drive is zero after the first pulse.
    ref = targets(impulses)
    delayed = score(ref,mark)
    return dict(size=size,groups=result,convolution_gap=drift,lag24=delayed,
                peak_lag_error=float(abs(ref-mark).max()),
                taps_sha256=digest(mark),precision="fixed real coefficients and binary64")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    args = parser.parse_args()
    records = []
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        op = Native(tmp)
        for size in PINS:
            records.append(run(size,args.folder,op))
            print(size,file=sys.stderr,flush=True)
    print(json.dumps(dict(results=records,native=op.report),indent=2,sort_keys=True,allow_nan=False))
