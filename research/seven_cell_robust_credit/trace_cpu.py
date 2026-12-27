"""Independent NumPy integration of the first layer on retained checkpoints."""
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np

from fork_panel import A,BLOCKS,SCALES,check,decode,label,sha
from trace_gap_panel import GAPS,H,LIMIT,Q,design,panel

ROOT=Path(__file__).resolve().parent


def projections(reader,pins):
    spec=reader.manifest["metadata"]["config"]
    check(spec["dt_min"]==.05 and spec["dt_max"]==1 and spec["rms_eps"]==1e-6)
    check(spec["initial_boundary"]==spec["initial_ready"]==.5)
    check(spec["width"]==pins["width"] and len(reader.tensors)==pins["count"])
    subset={}
    seen={}
    count=0
    for k,t in reader.tensors.items():
        a=reader.read_slice(k,0,t["numel"])
        check(sha(a.tobytes())==t["payload_sha256"])
        seen[k]=t["payload_sha256"]
        count+=len(a)
        if k.rsplit(".",1)[0] in ("input_projection","blocks.0.drive","blocks.0.time"):
            subset[k]=a.reshape(t["shape"]).copy()
    digest=sha(json.dumps(sorted(seen.items()),separators=(",",":")).encode())
    check(digest==pins["payloads"] and len(subset)==6 and count==pins["scalars"])
    return subset,digest,count


def coefficients(w,rows):
    def project(x,k):
        return x@w[k+".weight"].T+w[k+".bias"]
    a=project(rows,"input_projection")
    a/=np.sqrt((a*a).mean(axis=1,keepdims=True)+np.float32(1e-6))
    u,v=(project(a,"blocks.0."+k) for k in ("drive","time"))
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
    # Evaluate the centered variation-of-constants expression before
    # converting the five coefficients to the common F32 channel.
    values=(decay,coupling,b0*(1-decay)-coupling*a0,other,a0*(1-other))
    p,g,r,s,t=[v.astype("<f4") for v in values]
    check(all(np.isfinite(z).all() for z in (p,g,r,s,t)))
    check(min(p.min(),g.min(),s.min())>=0 and max((p.astype(float)+g).max(),s.max())<=.976)
    return p,g,r,s,t


def advance(z,c):
    x,y=z
    p,g,r,s,t=(v.astype(x.dtype,copy=False) for v in c)
    return np.stack((p*x+g*y+r,s*y+t))


def initial(w,rows):
    shadow=rows.copy()
    shadow[:,:,4]=0
    # Use the same batch shape for both writes.
    real,zero=[coefficients(w,x.reshape(-1,32)) for x in (rows,shadow)]
    def start(c,dt):
        h=np.full((2,len(rows),c[0].shape[1]),.5,dtype=dt)
        for i in range(2):
            h=advance(h,[v[i::2] for v in c])
        return h
    return tuple(start(c,d) for d in ("<f4","<f8") for c in (real,zero))


def normalized(x):
    a=x.transpose(1,0,2).reshape(x.shape[1],-1).astype(float)
    scale=np.abs(a).max(axis=1,keepdims=True)
    return a/np.where(scale>0,scale,1.)


def recurrence(z,weights):
    p,g,s=weights
    return np.stack(((p*z[0]+g*z[1]+H)>>31,(s*z[1]+H)>>31))


def evaluate(w,blocks,idx):
    # The common distractors need a single projection per background and
    # the last question needs two. Re-expand before state updates.
    n=len(blocks)
    check((blocks[:,:,:,-1]==blocks[:,:,:1,-1]).all())
    check((blocks[:,:,:,2:-1]==blocks[:,:1,:1,2:-1]).all())
    tail=np.concatenate((blocks[:,0,0,2:-1],blocks[:,:,0,-1]),axis=1)
    data=[v.reshape(n,130,-1) for v in coefficients(w,tail.reshape(-1,32))]
    def at(j):
        if j==128:
            return tuple(v[:,128:].reshape(2*n,-1).repeat(4,axis=0) for v in data)
        return tuple(v[:,j].repeat(8,axis=0) for v in data)
    a,b,c,d=initial(w,blocks[:,:,:,:2].reshape(-1,2,32))
    direct=fixed=c-d
    check(np.abs(fixed).max()<=1)
    raw=scaled=np.floor(H*fixed+.5).astype(np.int64)
    exponent=np.zeros(8*n,dtype=np.int32)
    entries={}
    track=[]
    for j in range(129):
        for k in ((128,j) if j in GAPS and j<128 else (j,)):
            row=at(k)
            first,second,left,right=[advance(z,row) for z in (a,b,c,d)]
            p,g,s=[row[t].astype(float) for t in (0,1,3)]
            ahead=np.stack((p*direct[0]+g*direct[1],s*direct[1]))
            grid=[np.floor(v*Q).astype(np.int64) for v in (p,g,s)]
            check((grid[0]+grid[1]).max()<=LIMIT and grid[2].max()<=LIMIT)
            plain=recurrence(raw,grid)
            moved=recurrence(scaled,grid)
            shift=(np.abs(moved).max(axis=(0,2))<=H//2).astype(np.int32)
            adjusted=moved<<shift[None,:,None]
            power=exponent+shift
            if k==j and idx:
                slot=np.broadcast_to(shift[:,None],p.shape)
                track.append(np.stack([v[idx,::v.shape[1]//8] for v in
                                       (*scaled,*grid,*moved,slot)],axis=-1))
            if k==128:
                restored=np.ldexp(adjusted.astype(float)/H,-power[None,:,None])
                features=[v.transpose(1,0,2).reshape(8*n,-1) for v in (first,second)]
                features.extend(normalized(v) for v in
                                (first-second,left-right,ahead,plain,adjusted,fixed))
                entries[j]=(features,dict(
                    max_error=float(np.abs(restored-ahead).max()),
                    plain_error=float(np.abs(plain/H-ahead).max()),
                    cancellation64=float(np.abs((left-right)-ahead).max()),
                    scaled_zero=int((np.abs(adjusted).max(axis=(0,2))==0).sum()),
                    subtract_zero=int((np.abs(first-second).max(axis=(0,2))==0).sum()),
                    min_exp=int(power.min()),max_exp=int(power.max()),
                    direction_error=float(np.abs(features[6]-features[4]).max())))
            else:
                a,b,c,d=first,second,left,right
                direct,raw,scaled,exponent=ahead,plain,adjusted,power
    path=np.stack(track,axis=1) if idx else None
    return entries,path


def run_scale(w,x,indices):
    keep={k:[] for k in GAPS}
    paths=[]
    for i in range(0,BLOCKS,4):
        local=[v-8*i for v in indices if 8*i<=v<8*(i+4)]
        result,path=evaluate(w,x[i:i+4],local)
        if path is not None:
            paths.append(path)
        for k in GAPS:
            keep[k].append(result[k])
    path=np.concatenate(paths)
    check(path.shape==(4,129,8,8) and -H<=path.min() and path.max()<=LIMIT)
    train=label(x[:A])
    parts=[]
    probes=[]
    for k in GAPS:
        feature=[np.concatenate(rows).reshape(BLOCKS,2,4,-1)
                 for rows in zip(*(p[0] for p in keep[k]),strict=True)]
        check((feature[1]==feature[1][:,:,:1]).all())
        raw=np.stack([decode(v,train) for v in feature]).astype("<f4").tobytes()
        stats={}
        for key in keep[k][0][1]:
            op=sum if key.endswith("_zero") else min if key=="min_exp" else max
            stats[key]=op(row[1][key] for row in keep[k])
        stats.update(gap=k,sha256=sha(raw),features=[sha(z.tobytes()) for z in feature])
        probes.append(stats)
        parts.append(raw)
    return b"".join(parts),path.astype("<i4").tobytes(),probes


def main(source,models,output):
    cfg=json.loads((ROOT/"trace_gap_lock.json").read_bytes())
    check(panel()==cfg["panel"])
    name="foundation_20261227/artifacts.py"
    check(sha((source/name).read_bytes())==cfg["dependencies"][name])
    spec=importlib.util.spec_from_file_location("trace_artifacts",source/name)
    api=importlib.util.module_from_spec(spec)
    sys.modules["trace_artifacts"]=api
    spec.loader.exec_module(api)
    output.mkdir()
    x,_=design()
    card=dict(device="cpu",timing_unit="ns",numpy=np.__version__,inputs=panel(),models={},
              code=sha(Path(__file__).read_bytes()))
    raw=[]
    paths=[]
    for key in SCALES:
        pins=cfg["models"][key]
        folder=models/key
        check(sha((folder/"manifest.json").read_bytes())==pins["manifest"])
        t=time.monotonic_ns()
        with api.CheckpointReader(folder) as reader:
            w,h,n=projections(reader,pins)
        s=time.monotonic_ns()
        y,v,probes=run_scale(w,x,cfg["panel"]["indices"])
        end=time.monotonic_ns()
        card["models"][key]=dict(device="cpu",payloads=h,parameters=n,setup_ns=s-t,
                                measure_ns=end-s,path_sha256=sha(v),probes=probes)
        raw.append(y)
        paths.append(v)
        print(key,sha(y),sha(v),end-s,flush=True)
    data=b"".join(raw)
    path=b"".join(paths)
    card.update(bytes=len(data),sha256=sha(data),path_bytes=len(path),path_sha256=sha(path))
    for name,value in (("scores.bin",data),("steps.bin",path),("device.json",
                       (json.dumps(card,sort_keys=True,allow_nan=False)+"\n").encode())):
        with (output/name).open("xb") as f:
            f.write(value)
        print(name,len(value),sha(value),flush=True)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
