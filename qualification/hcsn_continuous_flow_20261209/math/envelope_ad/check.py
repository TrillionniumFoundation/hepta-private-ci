"""Independent CPU vector reverse mode of the exact frozen GPU loss.
No framework dependency and no execution of the cloud harness.
The graph is diagonal by example; each pullback is elementwise.
"""
import numpy as np
from types import SimpleNamespace as NS
from scipy.special import expit
from pathlib import Path
import json,hashlib,math,ast
out=Path(__file__).resolve().parent
src=out.parent/'label_boundary/gpu/qualify.py'
class V:
    __array_priority__=1000
    def __init__(self,x,*parents):
        self.x=np.asarray(x,dtype=float)
        self.parents=parents
        self.grad=0.
    def __add__(a,b):
        return V(a.x+val(b),(a,1.),(b,1.))
    __radd__=__add__
    def __sub__(a,b):
        return V(a.x-val(b),(a,1.),(b,-1.))
    def __rsub__(a,b):
        return V(val(b)-a.x,(b,1.),(a,-1.))
    def __mul__(a,b):
        return V(a.x*val(b),(a,val(b)),(b,a.x))
    __rmul__=__mul__
    def __truediv__(a,b):
        return V(a.x/val(b),(a,1/val(b)),(b,-a.x/(val(b)**2)))
    def __rtruediv__(a,b):
        return V(val(b)/a.x,(b,1/a.x),(a,-val(b)/(a.x**2)))
    def __neg__(a):return a*(-1)
    def backward(self):
        seen=set()
        queue=[]
        def visit(a):
            if not isinstance(a,V) or a in seen:return
            seen.add(a)
            for b,_ in a.parents:visit(b)
            queue.append(a)
        visit(self)
        self.grad=1.
        for a in reversed(queue):
            for b,r in a.parents:
                if isinstance(b,V):b.grad=b.grad+r*a.grad
        return len(queue)
def val(x):return x.x if isinstance(x,V) else x
def unary(f,df):
    def op(x):
        if isinstance(x,V):return V(f(x.x),(x,df(x.x)))
        return f(x)
    return op
torch=NS(exp=unary(np.exp,np.exp),expm1=unary(np.expm1,np.exp),
         sigmoid=unary(expit,lambda z:expit(z)*expit(-z)),where=np.where,
         full_like=lambda x,y:np.full_like(val(x),y),
         nn=NS(functional=NS(softplus=unary(lambda z:np.logaddexp(0.,z),expit))))
def check():
    assert hashlib.sha256(src.read_bytes()).hexdigest()=='daf79586673bf65b9e63e387c3db3f2026db15a4834104dcddf948109b4962b0'
    # Load only the five mathematical functions and their scalar coefficients.
    p=src.read_text()
    namespace={'math':math,'torch':torch}
    exec(compile(ast.parse(p[p.index("b,A,D,K0="):p.index("def run(dtype)")]),'fixed-loss','exec'),namespace)
    index=np.arange(648)
    E=np.array([.6140416188454034,4.120084408338455,10.251248512052777])[index%3]
    h=np.exp(-1.5*np.array([.03,.08,.13])[index%3])
    inputs=[np.linspace(-5.,5.,648),np.array([.0625,.25,.4375,.0625,.875,.20])[(index//3)%6],
            np.array([.0625,.25,.4375,.875,.0625,.5])[(index//3)%6]]
    variables=list(map(V,inputs))
    y=((index//18)%2).astype(float)
    cost,loss=namespace['cost'],namespace['loss']
    objective,d,c,v=loss(*variables,E,h,y)
    count=objective.backward()
    ad=[float(abs(a.grad-val(b)).max()) for a,b in zip(variables,d)]
    fd=[]
    for j in range(3):
        left,right=[q.copy() for q in inputs],[q.copy() for q in inputs]
        left[j]-=1e-5
        right[j]+=1e-5
        diff=(loss(*right,E,h,y)[0]-loss(*left,E,h,y)[0])/2e-5
        fd.append(float(abs(diff-val(d[j])).max()))
    res=float(abs(cost(c.x)-namespace['L']-namespace['d']*v.x).max())
    return dict(mode='CPU NumPy vector reverse AD through unrolled Newton; not CUDA or Torch',
                rows=648,graph_nodes=count,grad_abs=ad,fd_abs=fd,cost_abs=res,objective_min=float(objective.x.min()),
                passed=bool(res<5e-11 and max(ad)<1e-9 and max(fd)<3e-7 and objective.x.min()>=-1e-10))
if __name__=='__main__':
    result=check()
    print(result)
    with (out/'RESULT.json').open('x') as f:json.dump(result,f,indent=2,allow_nan=False)

