"""A joint event law and a finite-memory editor. The current action cannot access future marks."""
import ctypes as ct
import hashlib
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace as NS

import numpy as np
from scipy.special import softmax

ARCHIVE='d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a'
G=15/16
DAY=86400000
def load(path):
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==ARCHIVE
    return dict(np.load(path,allow_pickle=False))

def panel(d,k,mode='joint'):
    t=d[k+'_t']
    idx=d[k+'_ix']
    assert np.all(np.diff(t.reshape(-1,4),axis=1)==900000)
    assert np.all(np.ptp(t.reshape(-1,4)//DAY,axis=1)==0)
    assert np.all(np.diff(idx)>0)
    assert (d[k+'_age']>=0).all() and (d[k+'_age']<=5000).all()
    price=d[k+'_z']
    belief=(d[k+'_post'][:,0]>.5)
    code=d[k+'_code']
    assert np.isin(code,[0,1,2,3]).all()
    state=np.zeros(len(t),dtype=int)
    f=code+4*belief
    size=9
    if mode=='no_path': f,size=belief,3
    if mode=='no_belief': f,size=code,5
    if mode=='no_first': f,size=code//2+2*belief,5
    if mode=='no_reset': f,size=code%2+2*belief,5
    if mode=='constant': f,size=np.zeros_like(code),2
    if mode=='price': f,size=f+8*(price.argmax(1)==0),17
    state[idx]=1+np.asarray(f,dtype=int)
    p=d['beta']+d['alpha']*softmax(price.astype(float),axis=1)
    tab=np.zeros((len(t),3),int)
    for b in (1,2):
        wait=G*d['V'][idx%4,b]
        cont=G*d['V'][idx%4,b-1]
        q=[((a*d['M']-(d[k+'_cost']+.1)[:,None]+cont[:,None]).clip(-4,4)*p).sum(1) for a in (1,-1)]
        tab[idx,b]=np.array([0,1,-1])[np.stack([wait,*q],1).argmax(1)]
    return NS(t=t,s=state,y=d[k+'_pay'],S=size,base=tab)

def empirical(d,mode):
    edges=[[] for _ in range(4)]
    for k in 'TA':
        p=panel(d,k,mode)
        clock=np.repeat(p.t[::4]%3600000,4)
        loc={(c,t):i for i,(c,t) in enumerate(zip(clock,p.t))}
        assert len(loc)==len(p.t)
        for i,(c,t) in enumerate(zip(clock,p.t)):
            if t//DAY>=20788: continue
            j=loc.get((c,t+900000))
            if j is None or p.t[j]//DAY!=t//DAY: continue
            assert j%4==(i+1)%4
            edges[i%4].append((p.s[i],p.s[j],*p.y[i,1]))
    S=p.S
    law=[]
    meta=[]
    for rows in edges:
        edge=np.array(rows)
        ok=np.isfinite(edge[:,2:]).all(1)
        meta.append(dict(count=len(rows),inputs=int((edge[:,0]>0).sum()),
                         priced=int((ok&(edge[:,0]>0)).sum()),pooled=0))
        for s in range(S):
            keep=edge[:,0]==s
            if s and keep.sum()<8:
                keep=edge[:,0]>0
                meta[-1]['pooled']+=1
            if mode=='complete' and s: keep=keep&ok
            if not s and not keep.any():
                # State never encountered in the fit slice at this slot.
                keep=np.ones(len(edge),bool)
                meta[-1]['no_input_proxy']=True
            row=edge[keep]
            assert len(row)>0
            nxt=row[:,1].astype(int)
            if mode=='rotate': nxt=np.roll(nxt,len(nxt)//2)
            r=row[:,2,None]*[1,-1]-row[:,3,None]-.1
            r=np.where(np.isfinite(r),r,-8.)
            if s==0: r[:]=0.
            law.append((nxt,r))
    return law,meta

def compile_solver():
    with tempfile.TemporaryDirectory() as td:
        lib=Path(td)/'bounds.so'
        subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off','-fPIC','-shared',
                        str(Path(__file__).with_name('bounds.cpp')),'-o',str(lib)],check=True)
        solve=ct.CDLL(str(lib)).solve
        def vec(dtype): return np.ctypeslib.ndpointer(dtype=dtype,flags='C_CONTIGUOUS')
        solve.argtypes=([ct.c_int]*3+[vec(np.int32)]*2+[vec(np.float64)]*3+[vec(np.float32)])
        solve.restype=None
    return solve

def program(solve,law,n,T=40):
    S=len(law)//4
    assert 4*S==len(law) and 0<S<=40 and 0<T<=40 and 1<n<=128 and n%2==0
    ptr=np.cumsum([0]+[len(z) for z,r in law],dtype=np.int32)
    assert np.all(np.diff(ptr)>0)
    for z,r in law:
        assert r.shape==(len(z),2) and np.isfinite(r).all()
        assert ((z>=0)&(z<S)&(z==np.floor(z))).all()
    succ=np.ascontiguousarray(np.concatenate([z for z,r in law]),np.int32)
    reward=np.ascontiguousarray(np.concatenate([r for z,r in law]),np.float64)
    m=(n+2)*(n+1)//2
    lo=np.empty((T+1,S,3,m),dtype=np.float64)
    hi=np.empty_like(lo)
    act=np.empty((T,S,3,m),dtype=np.float32)
    solve(T,S,n,ptr,succ,reward,lo,hi,act)
    assert np.all(lo<=hi+1e-9) and np.all(hi<=4+1e-9) and np.all(lo>=-4-1e-9)
    assert np.isin(act,[0,1,-1,2]).all() and (act[:,0]!=1).all() and (act[:,0]!=-1).all()
    # Compile a signed one-hot readout, one output coefficient per index.
    # Its companion value table steers the next index. Both belong to this program.
    raw=act.astype('<f4').tobytes()+lo.astype('<f8').tobytes()
    scratch=bytearray(len(raw))
    old=hashlib.sha256(scratch).hexdigest()
    scratch[:]=raw
    a=np.frombuffer(scratch,dtype='<f4',count=act.size).reshape(act.shape).copy()
    b=np.frombuffer(scratch,dtype='<f8',offset=act.nbytes).reshape(lo.shape).copy()
    assert np.array_equal(a,act) and np.array_equal(b,lo)
    digest=hashlib.sha256(scratch).hexdigest()
    scratch[:]=bytes(len(raw))
    assert hashlib.sha256(scratch).hexdigest()==old
    return NS(T=T,n=n,S=S,L=b,U=hi,W=a,sha=digest,bytes=len(raw),blank=old)

def memory(n,l,h,r,next_L):
    # Compare all valid corners, including the correct diagonal convention.
    def project(i):
        x=max(-4.,min(4.,(8.*i/n-4-r)/G))
        f=(x+4)*(n/8.)
        return x,range(int(np.floor(f)),int(np.ceil(f))+1)
    a,ls=project(l)
    d,hs=project(h)
    pairs=[(u,v) for v in hs for u in ls if u<=v]
    return max(pairs,key=lambda uv:next_L[uv[1]*(uv[1]+1)//2+uv[0]]-
               max(0.,8.*uv[0]/n-4-a,8.*uv[1]/n-4-d))

def decide(p,ids,pr,mode,lag=1,fee=.1):
    T=len(ids)
    assert T%4==0 and np.all(np.diff(p.t[ids])==900000)
    assert (p.t[ids]//DAY==p.t[ids[0]]//DAY).all()
    if pr: assert T<=pr.T and pr.S==p.S
    stop=False
    acts=np.zeros(T,int)
    b=2
    for j,i in enumerate(ids):
        s=p.s[i]
        if j%4==0:
            b=2
            if mode=='hour': stop=False
        if stop or mode=='wait': continue
        if mode=='v8':
            a=p.base[i,b]
        else:
            n=pr.n
            if j==0 or (mode=='hour' and j%4==0) or mode=='forget': l,h=0,n
            t=pr.T-(4-j%4 if mode=='hour' else T-j)
            a=int(pr.W[t,s,b,h*(h+1)//2+l])
            if a==2:
                stop=True
                continue
        if a: assert b and s
        acts[j]=a
        b-=abs(a)
        if j==T-1 or mode=='v8': continue
        r=a*p.y[i,lag,0]-p.y[i,lag,1]-fee if a else 0.
        if not np.isfinite(r): break
        ns=p.s[ids[j+1]]
        nb=b if j%4!=3 else 2
        l,h=memory(n,l,h,r,pr.L[t+1,ns,nb])
    return acts
