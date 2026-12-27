"""Run only gradient baselines. No saved solutions, labels or validation outputs read here."""
from pathlib import Path
from hashlib import sha256
import sys,json,time
import numpy as np
import torch
if len(sys.argv)==3:sys.path.append(sys.argv[2])
from scipy.optimize import minimize
import scipy
NS=time.process_time_ns
def calc(path):
    assert __debug__ and sys.dont_write_bytecode
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    seed=142857
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    store={};info={}
    with np.load(path/'linear.npz',allow_pickle=False) as z:tab=dict(z)
    assert set(tab)=={'A','rhs','R','full','S'}
    radius=float(tab['R'])
    for dim,key in ((50,'S'),(147,'full')):
        idx=tab[key]
        X=torch.from_numpy(np.ascontiguousarray(tab['A'][:,idx]))
        b=torch.from_numpy(tab['rhs'])
        n,d=X.shape
        assert (n,d)==(3584,dim)
        def save(name,w,ms,**extra):
            v=w.detach().numpy().copy()
            norm=float(np.linalg.norm(v))
            v*=min(1.,radius*(1.-2.**-38)/max(norm,1.e-30))
            dst=np.zeros(147)
            dst[idx]=v
            k=name+str(dim)
            assert np.all(np.isfinite(v))
            g=tab['rhs']-tab['A']@dst
            info[k]=dict(cpu_ms=ms,before=norm,after=float(np.linalg.norm(v)),
                         residual_max=float(g.max()),residual_rms=float(np.linalg.norm(np.maximum(g,0.))/np.sqrt(n)),**extra)
            store[k]=dst
            print(k,info[k],flush=True)
        def dual(y):
            lam=torch.from_numpy(y).requires_grad_(True)
            w=X.T@lam
            loss=.5*w.dot(w)-lam.dot(b)
            loss.backward()
            return float(loss.detach()),lam.grad.numpy().copy()
        start=NS()
        sol=minimize(dual,np.zeros(n),method='L-BFGS-B',jac=True,bounds=[(0,None)]*n,
            options={'maxiter':4096,'maxfun':30000,'ftol':1.e-15,'gtol':1.e-12,'maxcor':20,'maxls':48})
        w=X.T@torch.from_numpy(sol.x)
        save('dual',w,(NS()-start)/1.e6,iterations=int(sol.nit),evaluations=int(sol.nfev),
             success=bool(sol.success),status=int(sol.status),cost=float(sol.fun))
        start=NS()
        v=torch.zeros(d,dtype=torch.float64,requires_grad=True)
        opt=torch.optim.Adam([v],lr=.002,foreach=False)
        with torch.enable_grad():
            for i in range(1,4097):
                opt.zero_grad(set_to_none=True)
                violation=(b-X@v).relu()
                loss=.5*violation.square().sum()
                loss.backward()
                opt.step()
                with torch.no_grad():
                    v.mul_(min(1.,radius*(1.-2.**-38)/max(float(v.norm()),1.e-30)))
                if i in (64,4096):
                    elapsed=NS()-start
                    save('adam%d_'%i,v,elapsed/1.e6,iterations=i)
                    start=NS()-elapsed
    filename=path/'gradient.npz'
    with filename.open('xb') as file:np.savez(file,**store)
    def pin(p):return sha256(p.read_bytes()).hexdigest()
    record=dict(methods=info,input=pin(path/'linear.npz'),payload=pin(filename),source=pin(Path(__file__)),
        numpy=np.__version__,torch=str(torch.__version__),scipy=scipy.__version__,seed=seed)
    with (path/'gradient.json').open('x') as g:
        g.write(json.dumps(record,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')
if __name__=='__main__':calc(Path(sys.argv[1]))
