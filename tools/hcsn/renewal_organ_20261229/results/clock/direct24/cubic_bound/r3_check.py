"""Executable 24-slot contract, exact witnesses and synthetic suffix containment checks."""
from pathlib import Path
import sys,ctypes as C,subprocess,os,itertools,json,hashlib
from fractions import Fraction as F
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r3_integer as I
from r3_range import outward

TRIPLES=list(itertools.combinations_with_replacement(range(4),3))
v=np.zeros(24)
v[0]=1;v[2]=-5/16;v[3]=-3/4
for term,y in [((0,0,0),8192),((0,0,1),16384),((0,1,1),8192)]:
    v[4+TRIPLES.index(term)]=y
field=np.stack([-v/2,v/2]).astype('f4')
assert np.array_equal(field[1].astype('f8')-field[0],v)

def score(u):
    u=np.asarray(u,dtype=np.float64)
    design=np.concatenate((u,np.stack([np.prod(u[...,list(ix)],axis=-1) for ix in TRIPLES],axis=-1)),axis=-1)
    z=np.asarray(design,dtype=np.float64)@np.asarray(field,dtype=np.float64).T
    return z[...,1]-z[...,0]

def exact_example(n):
    X=[F(1,2)]*8+[F(1)]
    for j in [0]*(n-2)+[1,1,2]:
        X=[sum(a*t for a,t in zip(row,X)if a)for row in I.T[j]]
    f,r,s,t=[X[k]-X[k+2]for k in [0,1,4,5]]
    z=f-F(5,16)*s-F(3,4)*t+8192*f*(f+r)**2
    assert f>F(13,1000)and z< -F(33,1000)
    return dict(n=n,last_plus=2,prior=outward((f,f)),cubic=outward((z,z)))

def checker():
    so=HERE/'local_r3_check.so'
    subprocess.run(['/usr/bin/cc','-O3','-std=c11','-fPIC','-shared','r3_check.c','-o',str(so)],
        check=True,cwd=HERE,env={**os.environ,'TMPDIR':str(HERE)})
    f=C.CDLL(str(so)).audit_suffix
    f.argtypes=[C.c_int,C.c_void_p,C.c_void_p]
    f.restype=C.c_int
    return f

def audit():
    f=checker()
    M=np.array([int(a*I.Q)for m in I.T for row in m for a in row],'u8')
    scope={}
    for k in (12,14,16,18):
        p=np.empty((1<<k,21),'i8')
        assert f(k,M.ctypes.data,p.ctypes.data)==1
        scope[k]=dict(rows=len(p),old_decided=int(sum(p[:,20]!=0)),
           eta_min_max=[int(p[:,19].min()),int(p[:,19].max())])
        if k==14:keep=p
    k=14
    a=keep[:,:18].reshape(-1,2,9)/2**29
    e=keep[:,18:20]/2**29
    T=np.array(I.T,'d')
    H=np.arange(1<<k)
    largest=np.zeros(2)
    gem=0.;acts=0;confident=0
    for prefix in (([1]*50),([0]*50),([0,1]*25),([1,1,0,0,0]*10)):
        X=np.r_[np.full(8,.5),1.]
        for j in prefix:X=T[j]@X
        approx=a@X
        Y=np.repeat(X[None],1<<k,axis=0)
        for t in range(k):
            # Evaluate the forward equation separately, one observed bit per lane.
            Y=np.where(((H>>t)&1)[:,None],Y@T[1].T,Y@T[0].T)
        Y=Y@T[2].T
        U=Y[:,[0,1,4,5]]-Y[:,[2,3,6,7]]
        u,r,s,t=U.T
        z=score(U)
        gem=max(gem,float(abs(z-(u-5*s/16-3*t/4+8192*u*(u+r)**2)).max()))
        true=np.stack([u,z],axis=1)
        assert np.all(abs(approx-true)<=e)
        largest=np.maximum(largest,(abs(approx-true)/e).max(0))
        checked=abs(approx)>e
        assert not np.any(((true>0)!=(approx>0))&checked)
        assert np.all((keep[:,20]==0)|(np.sign(u)==keep[:,20]))
        acts+=len(z);confident+=int(checked.sum())
    return dict(design_sha256=hashlib.sha256(field.astype('<f4').tobytes()).hexdigest(),
          nonzero={int(i):float(v[i]) for i in np.flatnonzero(v)},suffixes=scope,
          synthetic_sequences=acts,confirmed_signs=confident,max_fraction=largest.tolist(),
          expanded_score_max_gap=gem,examples=[exact_example(n)for n in (64,96,128)])

if __name__=='__main__':print(json.dumps(audit(),indent=1,sort_keys=True))
