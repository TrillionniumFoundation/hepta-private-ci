"""Integer envelope for every incumbent on the upper half of the 1/256 grid."""
import hashlib,json,time


def run():
    import torch as t
    if not t.cuda.is_available():
        raise RuntimeError("CUDA required")
    dev="cuda:0"
    gpu=t.cuda.get_device_name(0)
    t.cuda.synchronize()
    start=time.monotonic()
    q=256
    states=[(a,d-2-a) for d in range(5,126) for a in range(1,d-2)]
    a,b=t.tensor(states,dtype=t.int64,device=dev).T[:,None,:]
    d=a+b+2
    grid=t.arange(q+1,dtype=t.int64,device=dev)[:,None]
    x=grid*d-a*q
    low=b*(b+1)*x.square()
    mid=2*a*b*(x-q).square()
    high=a*(a+1)*(x-2*q).square()
    rows=[]
    digest=hashlib.sha256()
    pairs=uppers=0
    for p in range(q//2,q+1):
        # Direct nearest-to-middle condition, including the parent tie.
        options=[(l,m) for m in range(p+1) for l in range(m+1)
                 if (m==p or abs(2*m-q)<abs(2*p-q)) and abs(2*m-q)<=abs(2*l-q)]
        i,j=t.tensor(options,dtype=t.int64,device=dev).T.contiguous()
        best=high[p:].amin(dim=0)
        lowers=[]
        for start_ix in range(0,len(i),3072):
            r=low.index_select(0,i[start_ix:start_ix+3072])
            r.add_(mid.index_select(0,j[start_ix:start_ix+3072]))
            lowers.append(r.amin(dim=0))
            del r
        scores=best+t.stack(lowers).amin(dim=0)
        if not scores.is_cuda or scores.dtype!=t.int64:
            raise RuntimeError("unexpected scores")
        data=scores.cpu().numpy().astype("<i8").tobytes()
        digest.update(data)
        pairs+=len(i)
        uppers+=q-p+1
        rows.append([p,len(i),q-p+1,hashlib.sha256(data).hexdigest()])
    t.cuda.synchronize()
    report=dict(grid=q,states=len(states),incumbents=len(rows),pairs=pairs,uppers=uppers,
                scores=(pairs+uppers)*len(states),rows=rows,sha256=digest.hexdigest())
    out=dict(device=gpu,torch=str(t.__version__),seconds=time.monotonic()-start,
             peak=t.cuda.max_memory_allocated(),report=report)
    payload=(json.dumps(out,sort_keys=True,separators=(",",":"))+"\n").encode()
    with open("result.json","xb") as f:
        f.write(payload)
    print(gpu,report["sha256"],len(payload),hashlib.sha256(payload).hexdigest())


if __name__=="__main__":
    run()
