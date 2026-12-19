"""Independent NumPy arithmetic inherited from the audited factor-probe replay.

Adapted without scientific-model changes from Git blob
9e727d51577048956047991eee040d66d1cf9331.
The root simplification uses c=h,v=a=e=0; it audits values, not training cost.
"""
import hashlib
import itertools
import json
import math
from pathlib import Path
import numpy as np

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()



def exact(a, b, label):
    # NumPy array_equal returns False for identical ragged Python paths in 2.3.
    # Compare JSON/Python containers directly; numeric arrays retain exact equality.
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        equal = a == b
    else:
        equal = np.array_equal(a, b)
    if not equal:
        raise AssertionError(label)



def members(folder, expected=None):
    manifest = folder / "artifact-manifest.json"
    if expected and sha(manifest) != expected:
        raise AssertionError("manifest identity")
    values = json.loads(manifest.read_text())["files"]
    if len({v["path"] for v in values}) != len(values) or any(Path(v["path"]).name != v["path"] for v in values):
        raise AssertionError("manifest geometry")
    return {v["path"]: v for v in values}



def bind(folder, name, table):
    p = folder / name
    if name not in table or p.stat().st_size != table[name]["bytes"] or sha(p) != table[name]["sha256"]:
        raise AssertionError("artifact binding: " + name)
    return p



def archive(path):
    with np.load(path, allow_pickle=False) as value:
        return {k: value[k] for k in value.files}



def templates():
    factor = np.asarray(list(itertools.product(range(4), repeat=3)))
    a, b, c = factor.T
    amplitude, phase = .4 + .15 * c, b / 4
    tokens = np.stack([a, b, c, (a + b + c) % 8], -1)
    text = np.eye(8, dtype="float32")[tokens].reshape(64, 32)
    t = np.arange(32) / 32
    audio = amplitude[:, None] * np.sin(2 * np.pi * ((a[:, None] + 1) * t + phase[:, None]))
    yy, xx = np.mgrid[-1:1:6j, -1:1:6j]
    cx, cy = (a - 1.5) / 2, (b - 1.5) / 2
    image = amplitude[:, None, None] * np.exp(-((xx - cx[:, None, None]) ** 2 + (yy - cy[:, None, None]) ** 2) / .25)
    video = np.stack([amplitude[:, None, None] * np.exp(-((xx - cx[:, None, None] - .15 * k * (c[:, None, None] - 1.5)) ** 2 + (yy - cy[:, None, None]) ** 2) / .25) for k in range(3)], 1)
    return tokens, [text, audio, image.reshape(64, 36), video.reshape(64, 108)]



def regenerate(n, seed, ood, clean):
    rng = np.random.default_rng(seed)
    ids = []
    while len(ids) < n:
        a, b, c = rng.integers(0, 4, size=3)
        if bool(a == 3 and b == 3) == ood:
            ids.append(a * 16 + b * 4 + c)
    ids = np.asarray(ids, dtype="uint8")
    target = [v[ids] for v in clean]
    inputs = [v + rng.normal(size=v.shape) * rng.uniform(.03, .45, size=(n, 1)) for v in target]
    for v in inputs:
        v *= rng.uniform(size=(n, 1)) > .15
    return ids, [v.astype("float32") for v in inputs], [v.astype("float32") for v in target]




def descriptor(path):
    return {"file":Path(path).name,"bytes":Path(path).stat().st_size,"sha256":sha(path)}



def close(a,b,label,atol=2e-6,rtol=2e-6):
    a,b=np.asarray(a),np.asarray(b)
    if a.shape!=b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise AssertionError(label+": geometry/nonfinite")
    error=float(np.max(np.abs(a-b),initial=0))
    if not np.allclose(a,b,atol=atol,rtol=rtol): raise AssertionError(label+": "+str(error))
    return error



def json_equal(a,b,label):
    if isinstance(b,dict):
        if set(a)!=set(b): raise AssertionError(label+" keys")
        for k in b: json_equal(a[k],b[k],label+"/"+k)
    elif isinstance(b,list): close(a,b,label,2e-12,2e-12)
    elif isinstance(b,float): close(a,b,label,2e-12,2e-12)
    elif a!=b: raise AssertionError(label)



def sigmoid(x):
    x=np.asarray(x); out=np.empty_like(x); pos=x>=0
    out[pos]=1/(1+np.exp(-x[pos])); ex=np.exp(x[~pos]); out[~pos]=ex/(1+ex)
    return out



def log_ndtr(x):
    flat=np.asarray(x,dtype="float64").ravel(); out=np.empty_like(flat)
    for i,v in enumerate(flat):
        if v>=-37: out[i]=math.log(.5*math.erfc(-float(v)/math.sqrt(2)))
        else:
            inv=1/(v*v); term=1.; series=1.
            for k in range(1,15): term*=-(2*k-1)*inv; series+=term
            out[i]=-.5*v*v-math.log(-float(v))-.5*math.log(2*math.pi)+math.log(series)
    return out.reshape(np.shape(x))



def root_forward(xs,weights,mode):
    w={k:v.astype("float64") for k,v in weights.items()}
    def affine(x,key,bias=True):
        out=x@w[key+".weight"].T
        return out+w[key+".bias"] if bias else out
    encoded=np.concatenate([np.tanh(affine(x.astype("float64"),f"enc.{m}")) for m,x in enumerate(xs)],1)
    h=np.tanh(affine(encoded,"fuse"))
    centered=h-h.mean(1,keepdims=True)
    signal=centered/np.sqrt(np.square(centered).mean(1,keepdims=True)+1e-5)
    signal=signal*w["core.norm.weight"]+w["core.norm.bias"]
    mu=w["core.bias"]+np.tanh(affine(signal,"core.drift",False))
    sigma=np.logaddexp(0,w["core.diffusion"])+1e-4
    barrier=np.logaddexp(0,w["core.boundary"])+1e-4
    if mode=="hepta":
        scale=sigma*math.sqrt(.5)
        a=(.5*mu-barrier)/scale; b=(-.5*mu-barrier)/scale
        event=np.exp(np.minimum(np.logaddexp(log_ndtr(a),2*mu*barrier/(sigma*sigma)+log_ndtr(b)),0))
    else: event=sigmoid((.5*mu-barrier)/(sigma*math.sqrt(.5)))
    candidate=np.tanh(affine(signal,"core.cin")+affine(h,"core.cs",False))
    write=1-(1-event)*np.exp(-np.logaddexp(0,w["core.rate"])*.5)
    cell=(1-write)*h+write*candidate
    return h+affine(cell,"core.out",False)



def gamma(n):
    eps=np.finfo(np.float32).eps
    return n*eps/(1-n*eps)



def head_replay(z,weights,m):
    z=z.astype("float64")
    w0=weights[f"heads.{m}.0.weight"].astype("float64"); b0=weights[f"heads.{m}.0.bias"].astype("float64")
    w1=weights[f"heads.{m}.2.weight"].astype("float64"); b1=weights[f"heads.{m}.2.bias"].astype("float64")
    hidden=np.tanh(z@w0.T+b0)
    e0=gamma(13)*(np.abs(z)@np.abs(w0).T+np.abs(b0))+8*np.finfo(np.float32).eps
    pre=hidden@w1.T+b1
    e=e0@np.abs(w1).T+gamma(25)*((np.abs(hidden)+e0)@np.abs(w1).T+np.abs(b1))+2*np.finfo(np.float32).eps
    if m==0: return pre,e
    if m==1: return np.tanh(pre),e+8*np.finfo(np.float32).eps
    return sigmoid(pre),.25*e+8*np.finfo(np.float32).eps



def labels_for(ids):
    v=ids.astype("int64")
    return np.stack([v//16,(v//4)%4,v%4],1)




