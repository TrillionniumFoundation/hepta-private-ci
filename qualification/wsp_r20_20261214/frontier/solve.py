"""Box pruning for the two fixed hidden units with independent output gains."""
from pathlib import Path
import ctypes as ct
import json
from decimal import Decimal as D, localcontext
import subprocess
import tempfile
import hashlib
from common import *
from program import Pairs

def problem(c,d,h):
    a=c.a
    idx=np.full(240,-1,dtype=np.int32)
    coef=np.zeros((240,2,3,7))
    for i,slot in enumerate(d['Y_ix']):
        if slot<120: continue
        s=slot-120
        idx[s]=i
        coef[s]=[criterion(d,i,b) for b in (1,2)]
    assert (idx>=0).sum()==232 and (a.z0.shape==(348,7)) and h.shape==(348,7,2)
    assert np.max(abs(a.z0))<5 and np.max(abs(h).sum(-1))<26
    assert np.max(abs(coef))<20 and np.min(abs(coef[coef!=0]))>1e-25
    assert np.isfinite(coef).all() and d['Y_pay'][120:].shape==(240,3,2)
    win=a.z0.argmax(1)
    scope=(a.y==win)*(1+c.tst.astype(int))
    # Generate the exp lookup with correctly rounded Decimal multiplication.
    with localcontext() as ctx:
        ctx.prec=42
        initial=D(-256).exp()
        step=(D(1)/1024).exp()
        e=[]
        for _ in range(512*1024+1):
            e.append(float(initial))
            initial*=step
    values=[e,a.z0,h,coef,idx,win,scope,d['Y_pay'][120:]]
    return [np.ascontiguousarray(v,dtype='i4' if 4<=i<=6 else 'f8') for i,v in enumerate(values)]

def library():
    with tempfile.TemporaryDirectory() as td:
        so=Path(td)/'proof.so'
        subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off','-fno-fast-math','-fPIC','-shared',
                        str(Path(__file__).with_name('proof.cpp')),'-o',str(so)],check=True)
        run=ct.CDLL(str(so)).check
        f=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
        i=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS')
        run.argtypes=[f]*4+[i]*3+[f]+[ct.c_int]*5+[f,i]
        run.restype=None
        return run

def search(run,data,spec,start=(0.,0.,8.),depth=20,limit=2**16,planes=None,goal=.69415,line=False):
    boxes=np.array([start],float)
    diag=[]
    digest=hashlib.sha256()
    pruned=0.
    for level in range(depth+1):
        reason=np.zeros(len(boxes),np.int32)
        run(*data,*spec,len(boxes),boxes,reason)
        if line:
            reason[np.abs(boxes[:,0]+boxes[:,1])>2*boxes[:,2]]=10
        if planes is not None:
            bound=np.max([v+(boxes[:,:2]-x)@g-np.abs(g).sum()*boxes[:,2] for x,v,g in planes],axis=0)
            reason[(reason==0)&(bound>goal+1.e-10)]=9
        digest.update(reason.astype('<i4').tobytes())
        diag.append(np.bincount(reason,minlength=11).tolist())
        pruned+=int((reason!=0).sum())/4**level
        boxes=boxes[reason==0]
        if len(boxes)==0 or len(boxes)>limit or level==depth:
            break
        r=boxes[:,2:]/2
        boxes=np.vstack([boxes+r*[i,j,-1] for i in (-1,1) for j in (-1,1)])
    assert pruned+len(boxes)/4**level==1.
    return dict(rule=spec,domain=start,excludes_all=not len(boxes),remaining=int(len(boxes)),
                depth=level,first=None if not len(boxes) else boxes[0].tolist(),
                reasons=diag,sha=digest.hexdigest())

def tangent(c,h,x):
    # Exact dyadic source scalars. Compute the value and gradient at a decimal point.
    a=c.a
    days=a.day[c.tst]
    p=Pairs(days,a.y[c.tst])
    assert len(p.a)==3198 and len(np.unique(days))==6
    terms=np.concatenate([a.z0[:,:,None],h],-1)[c.tst]
    nt=np.bincount(days[p.i])
    with localcontext() as ctx:
        ctx.prec=60
        t=[D(str(u)) for u in x]
        v=g1=g2=D(0)
        for i,j,y,r in zip(p.i,p.j,p.a,p.b):
            u,w,z=[D.from_float(float(terms[i,y,k]))-D.from_float(float(terms[i,r,k]))-
                   D.from_float(float(terms[j,y,k]))+D.from_float(float(terms[j,r,k])) for k in range(3)]
            m=u+w*t[0]+z*t[1]
            weight=D(1)/int(6*nt[days[i]])
            E=(-m).exp()
            v+=weight*(1+E).ln()
            f=-weight*E/(1+E)
            g1+=f*w
            g2+=f*z
    return np.asarray(x),float(v),np.array([float(g1),float(g2)])

def prove(path):
    run=library()
    c,d,h=load(path)
    data=problem(c,d,h)
    out={}
    for key,spec in [('independent_delete',(4,348,348,348)),('cash_delete',(5,348,348,348)),
                     ('lost',(0,5,348,348)),('late',(0,348,3,348)),('changes',(0,348,348,305))]:
        r=search(run,data,spec,depth=20,limit=5000)
        out[key]=r
        print(key,r['depth'],r['remaining'],r['first'],sum(sum(t) for t in r['reasons']),flush=True,file=sys.stderr)
    out['any_lag_linear_prior']=search(run,data,(6,348,348,348))
    out["odd"]=search(run,data,(0,348,348,348),line=True)
    planes=[tangent(c,h,x) for x in [[-.025,-.786],[.05,-.84],[.1,-.7],[.2,-.7],[-.15,-.8]]]
    r=search(run,data,(0,348,348,348),planes=planes,goal=.69415)
    r.update(threshold=.69415,tangents=[[x.tolist(),v,g.tolist()] for x,v,g in planes])
    print('pair',r['depth'],r['remaining'],r['first'],flush=True,file=sys.stderr)
    out['pair']=r
    for name,k,w in compile_edits(c):
        if name not in ('linear_flat','linear_eighth','linear_scrambled'):continue
        a=np.array(w,dtype='<f4').astype(float)
        hh=np.stack([gelu(c.a.Z@r[:-2]+r[-2]) for r in a],-1)
        if name=="linear_scrambled":hh=hh-np.median(hh,axis=1,keepdims=True)
        data=problem(c,d,hh)
        spec=(5,348,348,348) if name=='linear_eighth' else (0,348,348,348)
        t=search(run,data,spec,depth=18,limit=500)
        print(name,t['depth'],t['remaining'],t['first'],flush=True,file=sys.stderr)
        out[name]=t
        out['any_lag_'+name]=search(run,data,(6,348,348,348))
    assert all(x['excludes_all'] for x in out.values())
    return out

if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    print(json.dumps(prove(Path(sys.argv[1])),indent=1,allow_nan=False))
