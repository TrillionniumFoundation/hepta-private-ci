"""Parallel inclusive affine scans for already evaluated (hazard, boundary) pairs.
Code-only provider probe: synthetic inputs only. Shape [time, lanes].
"""
import torch,math,json,time,statistics,traceback
from pathlib import Path
def prefix(a,b):
    step=1
    while step<b.shape[0]:
        left=a[step:]
        b=torch.cat([b[:step],b[step:]+left*b[:-step]],0)
        if 2*step<b.shape[0]:
            a=torch.cat([a[:step],left*a[:-step]],0)
        step*=2
    return b
def shift(a):
    return torch.cat([torch.zeros_like(a[:1]),a[:-1]],0)
def previous(a):
    return torch.cat([a[1:],torch.zeros_like(a[:1])],0)
def parallel(f,y):
    p=prefix(-f,f)
    h=prefix(1.-p,p*y)
    return p,h
def reverse(a,b):
    return prefix(a.flip(0),b.flip(0)).flip(0)
def adjoint(f,y,p,h,dp,dh):
    v=reverse(previous(1-p),dh)
    r=reverse(-previous(f),dp+(y-shift(h))*v)
    return r*(1-shift(p)),v*p
def sequential(f,y):
    p=torch.zeros_like(f[0]);h=torch.zeros_like(y[0])
    ps=[];hs=[]
    for a,b in zip(f.unbind(),y.unbind()):
        p=a*(1.-p)
        h=h+p*(b-h)
        ps.append(p);hs.append(h)
    return torch.stack(ps),torch.stack(hs)
def sequential_backward(f,y,p,h,dp,dh):
    dl=torch.zeros_like(y[0])
    df=torch.zeros_like(y[0])
    d1=[];d2=[]
    for j in range(len(p)-1,-1,-1):
        dl=dl+dh[j]
        q=dp[j]+df+dl*(y[j]-(h[j-1] if j else 0.))
        d1.append(q*(1.-p[j-1] if j else 1.))
        d2.append(dl*p[j])
        dl=dl*(1.-p[j])
        df=-q*f[j]
    return torch.stack(d1[::-1]),torch.stack(d2[::-1])

def run(device):
    cuda=device=='cuda'
    def sync():
        if cuda:torch.cuda.synchronize()
    generator=torch.Generator(device=device).manual_seed(20261210)
    torch.set_num_threads(1)
    records=[]
    for T in [8,33,256,1024]:
        for dtype in [torch.float64,torch.float32]:
            opts=dict(device=device,dtype=dtype,generator=generator)
            f=.04+.72*torch.rand((T,256),**opts)
            y=2*torch.rand((T,256),**opts)-1
            dp=torch.randn((T,256),**opts)
            dh=torch.randn((T,256),**opts)
            f[:,0]=0.
            f[:,1]=1.
            f[:,2]=.999
            f=f.requires_grad_(True);y=y.requires_grad_(True)
            s1,s2=sequential(f,y)
            gradient=torch.autograd.grad((s1*dp+s2*dh).sum(),(f,y))
            with torch.no_grad():
                p,h=parallel(f,y)
                estimates=adjoint(f,y,p,h,dp,dh)
                manual=sequential_backward(f,y,s1,s2,dp,dh)
                err=[float((l-r).abs().max()) for l,r in zip((s1,s2,*gradient,*gradient),(p,h,*estimates,*manual))]
                cut=5e-9 if dtype==torch.float64 else .01
                row=dict(frames=T,lanes=256,dtype=str(dtype),errors=err,threshold=cut,passed=bool(all(v<cut for v in err)))
                if dtype==torch.float32:
                    def timed(i):
                        sync()
                        before=time.perf_counter_ns()
                        ps,z=(sequential if i==0 else parallel)(f,y)
                        deriv=(sequential_backward if i==0 else adjoint)(f,y,ps,z,dp,dh)
                        sync()
                        return time.perf_counter_ns()-before
                    timed(0);timed(1)
                    times=[]
                    for r in range(6):
                        w=[0,0]
                        for j in ((0,1) if r%2==0 else (1,0)):w[j]=timed(j)
                        times.append(w)
                    row.update(paired_ns=times,paired_ratio=statistics.median(x/y0 for x,y0 in times))
                records.append(row)
    return records
if __name__=='__main__':
    device='cuda' if torch.cuda.is_available() else 'cpu'
    result=dict(schema='hcsn.sequence.affine_scans.r5',device=device,torch=str(torch.__version__),
                hardware=torch.cuda.get_device_name() if device=='cuda' else 'cpu',passed=False)
    try:
        result['rows']=run(device)
        result['passed']=all(r['passed'] for r in result['rows'])
    except Exception:
        result['error']=traceback.format_exc()
    Path('scan_r5.json').write_text(json.dumps(result,allow_nan=False))
    print(result['passed'])
