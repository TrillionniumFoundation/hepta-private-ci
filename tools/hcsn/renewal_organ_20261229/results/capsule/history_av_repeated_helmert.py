"""Integer Helmert readout for the fixed-window event score. Synthetic checks only."""
from pathlib import Path
from fractions import Fraction
import argparse, json, os, hashlib, math, runpy
os.environ.update(CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
import numpy as np

HERE=Path(__file__).resolve().parent
SOURCE="0352fd2e28c3ff1e21d3350c08e9d0b2e2a0528168d98ee747d9543144009c2d"
# Only the dynamic innovation weight at each new bin. All signs are literal in the HIA graph.
W=(30,10,5,3,2)
TEMPLATE="""hia-asm.v1 hepta.hia.program.v9 event_helmert
fn add_contrast(u:i64,v:i64,x:i64,y:i64,j:i64) -> (i64) effects(trap) entry(start)
block start(u:i64,v:i64,x:i64,y:i64,j:i64)
__BANK__
  dx:i64 = int.mul.checked(x,j)
  dy:i64 = int.mul.checked(y,j)
  a:i64 = int.sub.checked(u,dx)
  b:i64 = int.sub.checked(v,dy)
  t:i64 = int.add.checked(a,b)
  s:i64 = int.sub.checked(a,b)
  p:i64 = int.mul.checked(t,t)
  q:i64 = int.mul.checked(s,s)
  z:i64 = int.sub.checked(p,q)
  out:i64 = int.mul.checked(z,weight1)
  ret(out)
end
"""

def need(x):
    if not x: raise ValueError("Helmert check failed")

def sha(b):return hashlib.sha256(b).hexdigest()

def old():
    p=HERE/"history_av_repeated.py"
    need(sha(p.read_bytes())==SOURCE and not p.is_symlink())
    return runpy.run_path(str(p))

def program():
    b=['  weight5:i64 = const() {"value":%d}'%W[4]]
    for i in range(4,0,-1):
        b+=['  n%d:i64 = const() {"value":%d}'%(i,i),
            '  w%d:i64 = const() {"value":%d}'%(i,W[i-1]),
            '  f%d:bool = compare.eq(j,n%d)'%(i,i),
            '  weight%d:i64 = select(f%d,w%d,weight%d)'%(i,i,i,i+1)]
    return TEMPLATE.replace("__BANK__","\n".join(b))

def proof():
    # Verify 10(6I-11')=D' diag(W) D over the integers, not floats.
    D=np.zeros((5,6),np.int64)
    for j in range(1,6):
        D[j-1,:j]=1
        D[j-1,j]=-j
    norm=np.array([j*(j+1) for j in range(1,6)])
    need(np.array_equal(D@D.T,np.diag(norm)))
    lhs=D.T@np.diag(W)@D
    rhs=10*(6*np.eye(6,dtype=np.int64)-np.ones((6,6),np.int64))
    need(np.array_equal(lhs,rhs))
    need(math.lcm(*(Fraction(6,int(n)).denominator for n in norm))==10)
    return dict(orthogonal=True,rows=5,integer_scale=10,weights=W,quadratic_rank=10,
                signed_scalar_squares_before=14,signed_scalar_squares_after=10,
                per_block_bound=4*36*12*12)

class Kernel:
    def __init__(self):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_runtime import _Machine,execute_program
        m=assemble_program(program())
        self.vm=_Machine(m,1_000_000,4096,None,256)
        self.calls=self.checks=0
        for j in range(1,6):
            for s in (-1,1):
                a=[-12*j,12*j*s,12,-12*s,j]
                need(self.step(*a)==execute_program(m,"add_contrast",a)["result"])
                self.checks+=1

    def step(self,u,v,x,y,j):
        need(1<=j<=5 and max(abs(u),abs(v))<=12*j and max(abs(x),abs(y))<=12)
        score=self.vm.invoke(self.vm.functions["add_contrast"],tuple(map(int,(u,v,x,y,j))))[0]
        need(score==4*W[j-1]*(u-j*x)*(v-j*y))
        self.calls+=1
        return score

class Accumulator:
    """Three running integers plus a within-block counter. The sensor is unchanged."""
    def __init__(self,vm):
        self.vm=vm
        self.u=self.v=self.j=self.total=0

    def push(self,x,y):
        need(max(abs(x),abs(y))<=12)
        if self.j:self.total+=self.vm.step(self.u,self.v,x,y,self.j)
        self.u+=x
        self.v+=y
        self.j+=1
        if self.j==6:
            self.u=self.v=self.j=0
            need(self.total%10==0)
            return self.total//10
        return None

def run(path):
    env=old()
    h=env["Hia"](path)
    k=Kernel()
    rng=np.random.default_rng(78103902)
    groups=0
    for case in range(128):
        n=[3,16,1024,2**38][case%4]
        src=rng.integers(0,n,size=(24,4),dtype=np.int64)
        inc=env["Increment"](h)
        acc=Accumulator(k)
        for row in src:
            out=inc.push(row)
            if out is not None:
                a,b,c,d=map(int,out)
                z=acc.push(a-b,c-d)
                if z is not None:
                    need(z==inc.score)
                    groups+=1
        need(acc.total==10*inc.score and groups==3*(case+1))
    # All joint extrema of the two six-dimensional turn-difference boxes.
    x=np.array([[12 if masks>>j&1 else -12 for j in range(6)] for masks in range(64)],np.int64)
    mx=0
    for u in x:
        for v in x:
            acc=Accumulator(k)
            for a,b in zip(u,v):z=acc.push(int(a),int(b))
            need(z==4*(6*int(u@v)-int(u.sum()*v.sum())))
            mx=max(mx,abs(z))
    need(mx==20736)
    return dict(identity=proof(),synthetic_streams=128,total_prefixes=groups,corners=4096,
                max_observed=mx,original=h.receipt(),current=dict(calls=k.calls,public=k.checks,
                steps=k.vm.steps,sha256=sha(program().encode())),all_equal=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("deps",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--emit",action="store_true")
    q=p.parse_args()
    file=Path(__file__).with_suffix(".hepta")
    raw=program().encode()
    if q.emit:file.open("xb").write(raw)
    need(file.read_bytes()==raw)
    out=run(q.deps)
    b=(json.dumps(out,sort_keys=True,indent=1)+"\n").encode()
    q.output.open("xb").write(b)
    print(file.name,sha(raw),q.output.name,sha(b))
