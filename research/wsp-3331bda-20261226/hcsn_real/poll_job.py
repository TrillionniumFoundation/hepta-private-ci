"""Fixed-axis, loss-only searches. No optimizer state shared across methods."""
import os
for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[name]='2'
os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG',':4096:8')
import time,base64,lzma,hashlib,json
import numpy as np
from pathlib import Path
import torch as t
INPUT=None
DATA=None
R=.0001
def sha(b):return hashlib.sha256(b).hexdigest()
def read():
    b=lzma.decompress(base64.b85decode(DATA))
    assert len(b)==5999*33+720 and sha(b)==INPUT
    a=np.frombuffer(b,'<f4',count=5999*8).reshape(-1,8).astype('f8')
    y=np.frombuffer(b,'u1',offset=a.size*4,count=len(a)).astype('i8')
    w=np.frombuffer(b,'<f8',offset=5999*33).reshape(9,10).copy()
    assert np.isfinite(a).all() and np.isfinite(w).all() and y.max()==9
    return np.column_stack([a,np.ones(len(a))]),y,w

def basis(a,white):
    G=np.eye(9)
    if white:
        g=a.T@a/len(a)+R*G
        # L L^T = G. Columns of L^-T are G-orthonormal.
        G=np.linalg.solve(np.linalg.cholesky(g).T,G)
        assert abs(G.T@g@G-np.eye(9)).max()<1.e-10
    h=np.zeros((10,9))
    for k in range(1,10):
        h[:k,k-1]=1.
        h[k,k-1]=-k
        h[:,k-1]/=np.sqrt(k*(k+1))
    assert abs(h.T@h-np.eye(9)).max()<1.e-12 and abs(h.sum(0)).max()<1.e-12
    d=np.array([np.outer(G[:,i],h[:,j]) for i in range(9) for j in range(9)])
    assert d.shape==(81,9,10)
    return d

def run(device):
    a,b,w=read()
    t.set_num_threads(2)
    t.set_num_interop_threads(1)
    t.use_deterministic_algorithms(True)
    t.set_default_dtype(t.float64)
    t.manual_seed(29844003)
    gpu=device=='cuda'
    def to(x):return t.as_tensor(x,device=device)
    def now():
        if gpu:t.cuda.synchronize()
        return time.perf_counter_ns()
    x,y=to(a),to(b)
    n=len(a)
    ys=y.reshape(1,-1,1)
    steps=to(np.array([0.]+[s*2.**k for k in range(-10,4) for s in (1,-1)]))
    assert steps.shape==(29,) and x.dtype==t.float64
    def score(rows):
        z=t.matmul(x,rows)
        terms=t.logsumexp(z,dim=2)-z.gather(2,ys.expand(len(rows),-1,-1)).squeeze(-1)
        return terms.mean(1)+.5*R*rows[:,:-1,:].square().sum((1,2))
    result=dict(input=INPUT,torch=str(t.__version__),np=np.__version__,device=device,
        gpu=t.cuda.get_device_name() if gpu else None,cuda=str(t.version.cuda),n=n,arms={})
    _=score(to(w).expand(len(steps),-1,-1)).cpu()
    for label,init in [('parent',to(w)),('zero',to(np.zeros_like(w)))]:
        for method in ('identity','white','adam'):
            key=label+'_'+method
            u=init.clone()
            state=result['arms'][key]=dict(initial=float(score(u[None]).item()),records=[])
            def save(step,elapsed,evals):
                W=u.detach().cpu().numpy().astype('<f8')
                assert np.isfinite(W).all()
                val=float(score(u[None]).item())
                state['records'].append(dict(step=step,seconds=elapsed/1.e9,objective=val,
                          evaluations=evals,sha=sha(W.tobytes()),weights=W.tolist()))
            if method=='adam':
                u.requires_grad_(True)
                opt=t.optim.Adam([u],lr=.01,foreach=False)
                start=now()
                for step in range(1,4097):
                    opt.zero_grad(set_to_none=True)
                    z=x@u
                    loss=t.nn.functional.cross_entropy(z,y)+.5*R*u[:-1].square().sum()
                    loss.backward()
                    opt.step()
                    if step in (64,512,4096):
                        elapsed=now()-start
                        save(step,elapsed,step)
                        start=now()-elapsed
            else:
                start=now()
                d=to(basis(a,method=='white'))
                trace=[]
                for step in range(1,33):
                    for axis in d.unbind():
                        batch=u+steps[:,None,None]*axis
                        f=score(batch)
                        u=t.index_select(batch,0,f.argmin().view(1))[0]
                    trace.append(score(u[None]).squeeze(0))
                    if step in (1,8,32):
                        elapsed=now()-start
                        save(step,elapsed,step*81*29)
                        start=now()-elapsed
                state['trace']=t.stack(trace).cpu().tolist()
                assert max(np.diff([state['initial']]+state['trace']))<=1.e-11
    result['peak_allocated']=t.cuda.max_memory_allocated() if gpu else None
    return result
if __name__=='__main__':
    r=run(os.getenv('POLL_DEVICE','cuda' if t.cuda.is_available() else 'cpu'))
    body=(json.dumps(r,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
    with Path('result.json').open('xb') as f:f.write(body)
    print('output',len(body),sha(body),r['device'])
