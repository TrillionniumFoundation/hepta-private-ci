"""Independent matrix/ODE forward on retained F32 checkpoint chunks, without Torch."""
import base64
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np

from scope_panel import SCALES,check,design,inputs_record,panel,sha


def independent_flow(u,v,gate):
    # Integrate the scalar ready component first. Integrate the driven
    # boundary by variation of constants. Only retain the gated output.
    x = .825-u.astype(float)
    dt = .05+.95/(1+np.exp(-v.astype(float)))
    y = np.maximum(x,0)
    z = np.exp(-y)
    j = 1-z
    call = j*j*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))+(640/3711)*(y*z**4-j)
    put = (1+3*y)*z**3
    hit = np.where(x>=0,(.625+.5*y)*z*z,1-.375*np.exp(2*np.minimum(x,0)))
    call,put,hit = [np.clip(item,0,1) for item in (call,put,hit)]
    rate = hit+.5
    a0 = .5/rate
    b0 = (3*call+9*put+4*hit*a0)/16
    decay = np.exp(-.75*dt)
    other = np.exp(-rate*dt)
    # For q -> 0 the centered divided difference is 1 + O(q^2).
    q = (rate-.75)*dt/2
    ratio = np.sinh(q)/np.where(abs(q)<1e-8,1,q)
    f = np.where(abs(q)<1e-8,1.,ratio)
    coupling = (.75/4)*hit*dt*np.sqrt(decay*other)*f
    a = b = .5
    out = np.empty_like(u)
    for i in range(v.shape[1]):
        b = b0[:,i]+(b-b0[:,i])*decay[:,i]+coupling[:,i]*(a-a0[:,i])
        a = a0[:,i]+(a-a0[:,i])*other[:,i]
        check(np.min(b)>=0 and np.max(b)<=1 and np.min(a)>=0 and np.max(a)<=1)
        out[:,i] = 6*(b-.375)/(1+np.exp(-gate[:,i].astype(float)))
    return out


def run(reader,inputs,pins,row):
    spec = reader.manifest["metadata"]["config"]
    check(spec["dt_min"]==.05 and spec["dt_max"]==1 and spec["rms_eps"]==1e-6)
    check(spec["initial_boundary"]==spec["initial_ready"]==.5 and spec["residual_scale"] is None)
    check(pins["width"]==spec["width"] and len(reader.tensors)==pins["count"])
    seen = {}
    def value(k):
        t = reader.tensors[k]
        a = reader.read_slice(k,0,t["numel"])
        check(sha(a.tobytes())==t["payload_sha256"] and k not in seen)
        seen[k] = t["payload_sha256"]
        return a.reshape(t["shape"])
    def apply(x,key):
        w,b = value(key+".weight"),value(key+".bias")
        return (x.reshape(-1,x.shape[-1])@w.T+b).reshape(*x.shape[:-1],-1)
    h = apply(inputs,"input_projection")
    layers = spec["layers"]
    for i in range(layers):
        key = "blocks."+str(i)+"."
        u = h/np.sqrt(np.mean(h*h,axis=-1,keepdims=True)+1e-6)
        a,b,c = (apply(u,key+k) for k in ("drive","time","gate"))
        y = np.empty_like(u)
        for j in range(0,len(y),32):
            part = slice(j,j+32)
            y[part] = independent_flow(a[part],b[part],c[part])
        h += apply(y,key+"out")*np.float32(layers**-.5)
    check(np.isfinite(h).all())
    heads = {}
    for k in spec["heads"]:
        w,b = value("heads."+k+".weight"),value("heads."+k+".bias")
        heads[k] = h@w.T+b
        if k=="ACT":
            check(sha(row)==pins["row"])
            delta = np.frombuffer(row,dtype="<f4").astype(float)-np.r_[w[0],b[:1]].astype(float)
    check(set(seen)==set(reader.tensors) and len(heads)==7)
    payloads = sha(json.dumps(sorted(seen.items()),separators=(",",":")).encode())
    check(payloads==pins["payloads"])
    check(all(np.isfinite(v).all() for v in heads.values()))
    raw = inputs_record(h[1:],heads["ACT"][1:],delta,h[0])
    return raw.tobytes(),dict(payloads=payloads,rows_sha256=sha(raw.tobytes()),
                             reference_edit=float(h[0,-1].astype(float) @ delta[:-1]+delta[-1]),
                             output_hashes={k:sha(v.tobytes()) for k,v in {"hidden":h,**heads}.items()})


if __name__=="__main__":
    _,source,models,folder=sys.argv
    pins=json.loads(Path("scope_lock.json").read_bytes())
    edits=json.loads(Path("scope_rows.json").read_bytes())
    check(panel()==pins["panel"])
    file="foundation_20261227/artifacts.py"
    p=Path(source)/file
    check(sha(p.read_bytes())==pins["dependencies"][file])
    spec=importlib.util.spec_from_file_location("scope_artifacts",p)
    api=importlib.util.module_from_spec(spec)
    sys.modules["scope_artifacts"]=api
    spec.loader.exec_module(api)
    root=Path(folder)
    root.mkdir()
    ref,x=design()
    inputs=np.concatenate((ref[None],x))
    for k in SCALES:
        meta=pins["models"][k]
        path=Path(models)/k
        check(sha((path/"manifest.json").read_bytes())==meta["manifest"])
        start=time.monotonic_ns()
        with api.CheckpointReader(path) as reader:
            raw,info=run(reader,inputs,meta,base64.b64decode(edits[k],validate=True))
        info.update(wall_ns=time.monotonic_ns()-start,numpy=np.__version__,scale=k)
        with (root/(k+".bin")).open("xb") as f:
            f.write(raw)
        with (root/(k+".json")).open("x") as f:
            f.write(json.dumps(info,sort_keys=True,allow_nan=False)+"\n")
        print(k,info["wall_ns"],info["rows_sha256"],flush=True)
