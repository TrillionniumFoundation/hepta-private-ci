"""Public E6, four fixed FP64 paired projection and score distillation batches."""
import os
for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[key]='2'
os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG',':4096:8')
import numpy as np
import io,json,base64,lzma,hashlib,math,time
from pathlib import Path

EMBEDDED=''
PIN='52e5a145099fe1c055f8f0b0be4f68386ed6219671a160c27f00cd2e3e2a0ee9'
N=672
GROUPS=('threshold','clock','drive','clean')
COLUMNS=(list(range(76,85)),[8]+list(range(43,85)),list(range(43,85)),list(range(43,85)))
METHODS=('solve','nag64','nag4096','adam64','adam4096','score64','score1024')

def check(b,msg):
    if not b:
        raise ValueError(msg)

def sha(x):
    return hashlib.sha256(x).hexdigest()

def pack(o):
    return json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def identity(d):
    return sha(pack({k:[v.dtype.str,v.shape,sha(v.tobytes())] for k,v in d.items()}))

def sum_order(rows):
    s=rows[0].copy()
    for v in rows[1:]:
        s=np.add(s,v)
    return s

def reconstruct(r):
    # Fixed IEEE-754 reduction order. No platform-dependent BLAS contraction.
    v=np.tile(r['prior'],(3,1,1))
    t=r['tick']
    out=[]
    for j in range(7):
        if j:
            b=r['code'][:,:,j-1]
            y=np.empty_like(v)
            for k,m in enumerate(r['tables']):
                chosen=(b==k)
                if chosen.any():
                    y[chosen]=sum_order((v[chosen,:,None]*m).transpose(1,0,2))
            v=y
            events=r['obs'][:,:,j-1]
            z=events>0
            if z.any():
                u=v[z]*r['likelihood'][events[z]]
                v[z]=u/sum_order(u.T)[:,None]
        out.append(v.copy())
    result=[]
    for i in range(3):
        hist=np.stack(out,axis=0)[:,i]
        rows=np.arange(len(t))
        future=[hist[np.minimum(6,t+h),rows] for h in (1,2,6)]
        bank=[sum_order((a[:,:,None]*r['mask']).transpose(1,0,2)) for a in future]
        result.append(np.column_stack((hist[t,rows],*bank)))
    return np.stack(result)

def decode(raw):
    with np.load(io.BytesIO(lzma.decompress(raw)),allow_pickle=False) as f:
        r=dict(f)
    values=reconstruct(r)
    delta=r['correction'].astype('<i8')
    check(delta.shape==values.shape,'correction')
    z=(values.view('<i8')+delta).view('<f8')
    data={k:r[k] for k in ('legal','target','w1','b1','w2','b2')}
    data.update(clean=np.column_stack((r['public'],z[0])),
                clock=np.column_stack((r['last'],z[1])),drive=z[2])
    check(identity(data)==PIN,'reconstruction')
    return data

def batch(d):
    clean=d['clean']
    full=np.tile(clean,(4,2,1))
    full[0,:N,76:]=clean[:,76:][:,[2,1,0,5,4,3,8,7,6]]
    for i,tag in enumerate(['clock','drive'],1):
        full[i,:N][:,COLUMNS[i]]=d[tag]
    features=np.zeros((4,2*N,43))
    original=np.zeros((4,48,43))
    for i,cols in enumerate(COLUMNS):
        features[i,:,:len(cols)]=full[i][:,cols]
        original[i,:,:len(cols)]=d['w1'][:,cols]
    check(np.array_equal(full[3,:N],clean),'null')
    return full,features,original

def train(d,device):
    import torch as th
    th.set_num_threads(2)
    th.use_deterministic_algorithms(True)
    check(device in ('cpu','cuda'),'device')
    gpu=device=='cuda'
    to=lambda x:th.as_tensor(x,dtype=th.float64,device=device)
    full,features,original=batch(d)
    x=to(features)
    w=to(original)
    a,c=x[:,:N],x[:,N:]
    target=th.bmm(c-a,w.transpose(1,2))
    b=th.nn.functional.linear(to(full),to(d['w1']),to(d['b1']))
    w2,b2=to(d['w2']),to(d['b2'])
    legal=to(np.tile(d['legal'],(2,1)))
    weight=to(np.repeat([1.,2.],N)).reshape(1,-1,1)
    lam=th.linalg.vector_norm(a,dim=2).sort(dim=1).values[:,(N-1)//2].square()
    eye=th.eye(43,dtype=th.float64,device=device)
    init=th.zeros_like(w.transpose(1,2)).contiguous()
    def sync():
        if gpu:
            th.cuda.synchronize()

    def actor(z):
        h=th.tanh(b+th.bmm(x,z))
        y=th.nn.functional.linear(h,w2,b2)
        sign=2*th.sigmoid(th.clamp(y[:,:,3:],-700.,700.))-1
        return th.cat([th.zeros_like(sign),y[:,:,:3],-sign,sign],dim=-1)
    teacher=actor(init)[:,N:].detach()
    teacher_error=float((teacher-to(d['target'])).abs().max().item())
    check(teacher_error<1.e-10,'teacher')
    teacher=teacher.repeat(1,2,1)
    def square(z):
        r=th.bmm(x,z)
        err=r[:,:N]-target
        l1=err.square().sum(dim=(1,2))
        l2=r[:,N:].square().sum(dim=(1,2))
        return (l1+2*l2+lam*z.square().sum(dim=(1,2)))/(2*N)
    def distill(z):
        error=actor(z)-teacher
        return (weight*legal*error.square()).sum(dim=(1,2))/(2*N)+z.square().sum(dim=(1,2))*2**-15
    def gram():
        return (th.bmm(a.transpose(1,2),a)+2*th.bmm(c.transpose(1,2),c)+lam[:,None,None]*eye)/N
    def direct():
        h=gram()
        rhs=th.bmm(a.transpose(1,2),target)/N
        return th.cholesky_solve(rhs,th.linalg.cholesky(h))
    def accelerated(capture):
        eig=th.linalg.eigvalsh(gram())
        lo=eig[:,0,None,None]
        hi=eig[:,-1,None,None]
        beta=(hi.sqrt()-lo.sqrt())/(hi.sqrt()+lo.sqrt())
        u=init.clone()
        z=u.clone().requires_grad_(True)
        for t in range(4096):
            g,=th.autograd.grad(square(z).sum(),z)
            with th.no_grad():
                step=z-g/hi
                z=step+beta*(step-u)
                u=step
            z.requires_grad_(True)
            if t==63:
                capture('nag64',u)
        return u
    def adam(fn,total,short,capture):
        z=th.nn.Parameter(init.clone())
        op=th.optim.Adam([z],lr=.01,betas=(.9,.999),eps=1.e-8,weight_decay=0,foreach=False)
        for i in range(total):
            op.param_groups[0]['lr']=.005*(1+math.cos(math.pi*i/total))
            op.zero_grad(set_to_none=True)
            fn(z).sum().backward()
            op.step()
            if i==63:
                capture(short,z)
        return z.detach()

    # First-use autograd, kernels and optimizer preparation are reported separately.
    times={}
    bank={}
    def capture(key,z):
        # Capture merged weights, never float-round the delta during serialization.
        bank[key]=(w+z.detach().transpose(1,2)).cpu().numpy().copy()
        sync()
        times[key]=time.perf_counter()-start
    sync()
    start=time.perf_counter()
    direct()
    dummy=th.nn.Parameter(init.clone())
    warm=th.optim.Adam([dummy],lr=.01,foreach=False)
    (square(dummy)+distill(dummy)).sum().backward()
    warm.step()
    th.linalg.eigvalsh(gram())
    sync()
    times['warmup']=time.perf_counter()-start
    start=time.perf_counter()
    capture('solve',direct())
    start=time.perf_counter()
    capture('nag4096',accelerated(capture))
    start=time.perf_counter()
    capture('adam4096',adam(square,4096,'adam64',capture))
    start=time.perf_counter()
    capture('score1024',adam(distill,1024,'score64',capture))
    check(tuple(bank)==METHODS,'methods')
    loss={}
    for key,value in [('zero',original),*bank.items()]:
        check(np.isfinite(value).all() and np.array_equal(value[3],original[3]),'null drift')
        z=(to(value)-w).transpose(1,2).contiguous().requires_grad_(True)
        l0,l1=square(z),distill(z)
        g0,=th.autograd.grad(l0.sum(),z)
        g1,=th.autograd.grad(l1.sum(),z)
        metrics=th.stack([l0,l1,g0.abs().amax(dim=(1,2)),g1.abs().amax(dim=(1,2))],dim=1)
        loss[key]=metrics.detach().cpu().tolist()
    data=np.stack([bank[k] for k in METHODS])
    bits=np.bitwise_xor(data.view('<u8'),original.view('<u8'))
    receipt=dict(input=PIN,groups=GROUPS,methods=METHODS,metrics=loss,
            keys=['projection','scores','projection_grad_inf','scores_grad_inf'],
            dtype='float64',teacher_max_abs=teacher_error,seconds=times,
            torch=str(th.__version__),device=device,cuda=str(th.version.cuda) if gpu else None,
            gpu=th.cuda.get_device_name() if gpu else None,threads=th.get_num_threads(),
            peak_allocated=th.cuda.max_memory_allocated() if gpu else None,
            weight_sha=sha(data.astype('<f8').tobytes()),steps=[4096,4096,1024])
    stream=io.BytesIO()
    np.savez_compressed(stream,weight_xor=bits,receipt=np.frombuffer(pack(receipt),dtype='u1'))
    return stream.getvalue(),receipt

def main():
    import torch as th
    raw=base64.b85decode(EMBEDDED) if EMBEDDED else Path(os.getenv('E6_INPUT','input.npz.xz')).read_bytes()
    data=decode(raw)
    target=Path(os.getenv('E6_OUTPUT','result.npz'))
    result,r=train(data,os.getenv('E6_DEVICE','cuda' if th.cuda.is_available() else 'cpu'))
    with target.open('xb') as f:
        f.write(result)
    print(pack(dict(input=PIN,output=sha(result),bytes=len(result),weights=r['weight_sha'],
               torch=r['torch'],device=r['device'],gpu=r['gpu'],seconds=r['seconds'])).decode())

if __name__=='__main__':
    main()
