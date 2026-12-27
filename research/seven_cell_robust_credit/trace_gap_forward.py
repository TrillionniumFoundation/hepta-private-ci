"""Exercise a single signed difference after two writes, preserving all coefficients."""
import gc
import json
from pathlib import Path
import time
import numpy as np
import torch

from fork_forward import restore
from fork_panel import A,BLOCKS,SCALES,check,decode,label,sha
from frozen.direct_stem_20261227.upstream.model import affine_coefficients
from trace_gap_panel import GAPS,H,LIMIT,Q,design,panel


def prepare(model,x):
    block=model.blocks[0]
    h=block.normalize(model.input_projection(x))
    q=affine_coefficients(block.drive(h),block.time(h),.05,1.)
    w=tuple(q[k] for k in ("db","g","rb","da","ra"))
    check(all(z.dtype==torch.float32 and z.is_cuda for z in w))
    check(all(torch.isfinite(z).all().item() for z in w))
    return w


def coeffs(q,i):
    return tuple(t[:,i] for t in q)


def advance(state,c,dtype):
    x,y=state
    p,g,u,z,v=(t.to(dtype) for t in c)
    return (p*x+g*y+u,z*y+v)


def start(w,dtype):
    h=torch.full_like(w[0][:,0],.5,dtype=dtype)
    first=advance((h,h),coeffs(w,0),dtype)
    return advance(first,coeffs(w,1),dtype)


def gap(x,y):
    return tuple(a-b for a,b in zip(x,y,strict=True))


def vector(pair):
    return torch.cat(pair,dim=1)


def norm(pair):
    v=vector(pair).double()
    peak=v.abs().amax(dim=1,keepdim=True)
    return v/torch.where(peak==0,1.,peak)


def integer(pair,rows):
    # Signed expression independent of the HIA unsigned offsets.
    x,y=pair
    p,g,z=rows
    return ((p*x+g*y+H)>>31,(z*y+H)>>31)


def summary(pair):
    return pair[0].abs().maximum(pair[1].abs()).amax(dim=1,keepdim=True)


def initial(c,d):
    return tuple(torch.floor(v*H+.5).long() for v in gap(c,d))


def segment(model,x,emit,picks):
    stream=torch.from_numpy(x).to("cuda")
    shadow=stream[:,:2].clone()
    shadow[:,:,4]=0
    w=prepare(model,stream)
    k=prepare(model,shadow)
    single=(start(w,torch.float32),start(k,torch.float32))
    double=(start(w,torch.float64),start(k,torch.float64))
    held=gap(*double)
    check(summary(held).amax().item()<=1.)
    direct=held
    plain=scaled=initial(*double)
    exponents=torch.zeros_like(plain[0][:,:1])
    trace=[]
    record={}
    for i in range(2,131):
        length=i-2
        if length in GAPS:
            # Branch off once for the final query. Do not put that query
            # back into the state transmitted to a longer horizon.
            steps=(130,i) if length!=128 else (130,)
        else:
            steps=(i,)
        for j in steps:
            c=coeffs(w,j)
            a,b=(advance(v,c,torch.float32) for v in single)
            d,e=(advance(v,c,torch.float64) for v in double)
            p,g,z=(c[q].double() for q in (0,1,3))
            fast=(p*direct[0]+g*direct[1],z*direct[1])
            rows=tuple(torch.floor(v*Q).long() for v in (p,g,z))
            raw=integer(plain,rows)
            next_pair=integer(scaled,rows)
            factor=summary(next_pair).le(H//2).long()
            scaled_out=tuple(v<<factor for v in next_pair)
            powers=exponents+factor
            if j==i and len(picks):
                selected=torch.stack((*scaled,*rows,*next_pair,factor.expand_as(next_pair[0])),dim=-1)
                trace.append(selected[picks,::model.config.width//8])
            if j==130:
                pieces=(vector(a),vector(b),norm(gap(a,b)),norm(gap(d,e)),norm(fast),
                        norm(raw),norm(scaled_out),norm(held))
                emit[length].append([v.cpu().numpy() for v in pieces])
                recovered=torch.ldexp(vector(scaled_out).double()/H,-powers.int())
                f=vector(fast)
                record[length]=dict(
                    max_error=float((recovered-f).abs().amax().item()),
                    plain_error=float((vector(raw).double()/H-f).abs().amax().item()),
                    cancellation64=float((vector(gap(d,e))-f).abs().amax().item()),
                    scaled_zero=int((summary(scaled_out)==0).sum().item()),
                    subtract_zero=int((summary(gap(a,b))==0).sum().item()),
                    min_exp=int(powers.min().item()),max_exp=int(powers.max().item()),
                    direction_error=float((pieces[6]-pieces[4]).abs().amax().item()))
            else:
                single=(a,b)
                double=(d,e)
                direct=fast
                plain,scaled,exponents=raw,scaled_out,powers
    # Test the row assumptions across the entire batch, including ignored prefixes.
    check(min(float(w[i].min()) for i in (0,1,3))>=0.)
    check(torch.maximum(w[0].double()+w[1].double(),w[3].double()).max().item()<=.976)
    path=None if not trace else torch.stack(trace,dim=1).cpu().numpy()
    return record,path


def combined(rows):
    return {key:((sum if key.endswith("_zero") else min if key=="min_exp" else max)
                 (r[key] for r in rows)) for key in rows[0]}


def measure(model,x,indices):
    rows=x.reshape(-1,131,32)
    emit={t:[] for t in GAPS}
    snapshots=[]
    samples=[]
    for i in range(0,len(rows),16):
        picks=[k-i for k in indices if i<=k<i+16]
        batch,logs=segment(model,rows[i:i+16],emit,picks)
        snapshots.append(batch)
        if logs is not None:
            samples.append(logs)
    trace=np.concatenate(samples)
    check(trace.shape==(4,129,8,8) and trace.min()>=-H and trace.max()<=LIMIT)
    path=trace.astype("<i4").tobytes()
    train=label(x[:A])
    out=[]
    results=[]
    for t in GAPS:
        features=[np.concatenate(m).reshape(BLOCKS,2,4,-1) for m in zip(*emit[t],strict=True)]
        check((features[1]==features[1][:,:,:1]).all())
        raw=np.stack([decode(f,train) for f in features]).astype("<f4").tobytes()
        stats=combined([q[t] for q in snapshots])
        stats.update(gap=t,sha256=sha(raw),features=[sha(f.tobytes()) for f in features])
        results.append(stats)
        out.append(raw)
    return b"".join(out),path,results


def main(cfg):
    check(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name())
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    torch.set_float32_matmul_precision("highest")
    torch.set_num_threads(1)
    check(cfg["panel"]==panel())
    card=dict(gpu=torch.cuda.get_device_name(),cuda=str(torch.version.cuda),
              torch=str(torch.__version__),numpy=np.__version__,inputs=panel(),
              tf32=torch.backends.cuda.matmul.allow_tf32,models={})
    runs=[]
    paths=[]
    x,_=design()
    for key in SCALES:
        gc.collect()
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        start=time.monotonic_ns()
        pins=cfg["models"][key]
        model,ident,n=restore(key,pins)
        check(ident==pins["payloads"] and model.config.width==pins["width"])
        model.input_projection.to("cuda")
        model.blocks[0].to("cuda")
        torch.cuda.synchronize()
        setup=time.monotonic_ns()
        with torch.inference_mode():
            raw,path,probes=measure(model,x,cfg["panel"]["indices"])
        torch.cuda.synchronize()
        finish=time.monotonic_ns()
        runs.append(raw)
        paths.append(path)
        card["models"][key]=dict(device=str(model.blocks[0].drive.weight.device),
            payloads=ident,parameters=n,setup_ns=setup-start,measure_ns=finish-setup,
            path_sha256=sha(path),peak_bytes=torch.cuda.max_memory_allocated(),probes=probes)
        print(key,len(raw),len(path),flush=True)
        del model
    data=b"".join(runs)
    path=b"".join(paths)
    card.update(bytes=len(data),sha256=sha(data),path_bytes=len(path),path_sha256=sha(path))
    for name,value in (("trace_gap_scores.bin",data),("trace_gap_steps.bin",path)):
        with Path(name).open("xb") as f:
            f.write(value)
    with Path("trace_gap_device.json").open("x") as f:
        f.write(json.dumps(card,sort_keys=True,allow_nan=False)+"\n")
