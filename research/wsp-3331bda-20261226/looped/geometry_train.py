"""Same two position fields, geometry supervision only. No maze examples."""
from benchmark import *
from geometry import rounded,variant
from functools import lru_cache

METHODS=('adam','adam_ste','adam_structure')
N=30
def cast(t):
    return rounded(t,'bf16')

def loss_grad(z):
    x,y=z
    j=np.tile(np.arange(N),3)
    d=np.repeat([-1.,0.,1.],N)
    goal=(j+d.astype(int)).clip(0,N-1)
    s=2*(x[j]+d)[:,None]*x[None,:]-y[None,:]
    rows=np.arange(len(goal))
    v=np.maximum(.5+s-s[rows,goal,None],0.)
    v[rows,goal]=0.
    loss=.5*(v**2).sum()/len(rows)
    g=v/len(rows)
    g[rows,goal]=-g.sum(1)
    dx=2*g.T@(x[j]+d)+2*np.bincount(j,g@x,minlength=N)
    return float(loss),np.stack((dx,-g.sum(0)))

def anchor_grad(x):
    diff=np.diff(x)-1
    dx=np.zeros_like(x)
    dx[:-1]-=diff
    dx[1:]+=diff
    dx[14]+=x[14]
    return dx

@lru_cache
def train(mode):
    assert mode in METHODS
    clock=time.process_time()
    t=np.arange(N,dtype=float)
    z=cast(np.stack((t,t**2)))
    orig=z.copy()
    if mode=='adam_structure':
        # Despite the common file prefix, this arm is ordinary gradient descent.
        for _ in range(32768):
            z[0]-=.2*anchor_grad(z[0])
        z[1]-=z[1]-z[0]**2
        steps=32769
    else:
        m=np.zeros_like(z)
        v=np.zeros_like(z)
        for k in range(1,2049):
            _,g=loss_grad(cast(z) if mode=='adam_ste' else z)
            m=.9*m+.1*g
            v=.999*v+.001*g*g
            z-=.01*(m/(1-.9**k))/(np.sqrt(v/(1-.999**k))+1.e-8)
        steps=2048
    out=cast(z)
    elapsed=time.process_time()-clock
    ideal=np.stack((t-14,(t-14)**2))
    return out,dict(steps=steps,cpu_s=elapsed,loss_before=loss_grad(orig)[0],
             loss_float=loss_grad(z)[0],loss_final=loss_grad(out)[0],
             error_to_shift=float(abs(z-ideal).max()),same_shift_bytes=out.tobytes()==ideal.tobytes(),
             changed_per_table=int(np.count_nonzero(orig!=out)),final=digest(out.tobytes()))
def inspect():
    timing=[]
    for _ in range(101):
        start=time.process_time_ns()
        t=np.arange(N,dtype=float)-14.
        dest=cast(np.stack((t,t*t)))
        timing.append(time.process_time_ns()-start)
    table={m:train(m)[1] for m in METHODS}
    return dict(shift_cpu_ns_median=statistics.median(timing),shift=digest(dest.tobytes()),
           script=digest(Path(__file__).read_bytes()),controls=table)
if __name__=='__main__':
    print(json.dumps(inspect(),indent=2))
