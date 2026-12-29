"""Key-local gated editor. Locked non-overlapping position trial."""
from pathlib import Path
import sys
import json
import argparse
import hashlib
import tempfile
import time
import numpy as np
from scipy.special import softmax, log_softmax

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'causal_editor_20261229'))
from editor import Family,Teacher,paired,K,check,digest,save,Native,Q,step
from trial import checked

METHODS=('local','reset','coarse','last','bayes')
PRIORITIES=('M0','M1')


def windows(data):
    # Verify every interval first, including the disjoint prior experiments.
    n=len(data)
    seen=[(n//10,n//10+513),(3*n//20,3*n//20+513)]
    seen+=[(n*i//10,n*i//10+4610) for i in range(2,10)]
    check(all(0<=a<b<=n for a,b in seen) and
          all(b<=c for (_,b),(c,_) in zip(seen,seen[1:])),'overlap')
    def chunk(k):
        return [data[j:j+65] for j in range(k,k+2048,64)]
    for j in (3,5,7,9):
        k=n*j//10
        yield chunk(k),chunk(k+2561)


def prior(n):
    return np.full((n,7),Q//2,dtype='i8')


def recur(op,e,slow,fast):
    # Slow(t+1)=.75 Slow(t)+.21875 Fast(t)+.03125*.5
    # Fast(t+1)=.375 Fast(t)+.625 Utility(t)
    u=.5+.5*np.tanh(e/4)
    q=tuple(np.full_like(slow,c) for c in (3*Q//4,7*Q//32,Q//64,3*Q//8))
    q+= (np.floor((5*Q//8)*u).astype('i8'),)
    slow,fast=op(q,slow,fast,0,0) if op is not None else step(q,slow,fast)
    check(min(slow.min(),fast.min())>=0 and max(slow.max(),fast.max())<=Q,'state')
    return slow,fast


def scores(b,a):
    return 12.8*((b+3*a)/(4*Q)-.5)


class Local:
    def __init__(self,f,op):
        self.f=f
        self.op=op
        self.d=len(f.h)-1
        self.b,self.a=prior(self.d),prior(self.d)
        self.w=np.zeros((7,self.d+1),'<f4')
        self.posterior=np.zeros((self.d,7))
        self.group=Teacher(op)
        self.prev=np.zeros_like(self.posterior)

    def read(self):
        z=self.f.h[1:]@self.w.T
        residual=np.max(abs(z-scores(self.b,self.a)))
        check(residual<.0001,'outer response')
        return dict(local=z.astype('d'),coarse=np.log(self.group.mix()[self.f.kind]),
                    reset=np.zeros_like(self.prev),last=self.prev.copy(),
                    bayes=self.posterior.copy())

    def update(self,x,logp):
        totals=np.zeros_like(self.posterior)
        np.add.at(totals,x,logp)
        e=totals-totals.mean(1,keepdims=True)
        self.posterior+=e
        use=np.unique(x)
        self.b[use],self.a[use]=recur(self.op,e[use],self.b[use],self.a[use])
        self.prev[:]=0
        self.prev[use]=scores(*recur(self.op,e[use],prior(len(use)),prior(len(use))))
        ix=use+1
        f=self.f
        before=f.h@self.w.T
        diff=scores(self.b[use],self.a[use])-f.h[ix].astype('d')@self.w.T
        self.w=np.ascontiguousarray(self.w+(f.ih[:,ix]@diff).T,dtype='<f4')
        resp=f.h@self.w.T
        keep=np.ones(self.d+1,bool)
        keep[ix]=False
        leak=float(np.max(abs(resp[keep]-before[keep])))
        err=float(np.max(abs(resp[ix]-scores(self.b[use],self.a[use]))))
        check(max(leak,err)<.0001,'outer write')
        kinds=f.kind[x]
        n=np.bincount(kinds,minlength=3)
        loss=np.array([-logp[kinds==g].sum(0)/max(1,n[g]) for g in range(3)])
        self.group.update(loss,n)
        return dict(after=digest(self.w),leak=leak,error=err,keys=len(ix))


def write(f,m,c,laws,score):
    alpha=softmax(score,axis=1)
    target=np.log(np.einsum('skv,sk->sv',laws,alpha))
    target-=target.mean(1,keepdims=True)
    ix=np.flatnonzero(c.sum(axis=1)>0)+1
    v=f.parents[m]
    diff=target[ix-1]-f.h[ix].astype('d')@v.T
    w=np.ascontiguousarray(v+(f.ih[:,ix]@diff).T,dtype='<f4')
    pred=f.h@w.T
    expected=f.base[m].copy().astype('d')
    expected[ix]=target[ix-1]
    err=float(np.max(abs(expected-pred)))
    check(err<.0001,'inner write')
    return log_softmax(pred[1:].astype('d'),axis=1),dict(matrix=digest(w),error=err)


def evaluate(data,f,op):
    teachers={m:Local(f,op) for m in PRIORITIES}
    result=[]
    for j,(support,query) in enumerate(windows(data)):
        c=f.support(support)
        candidates={}
        for name,t in teachers.items():
            laws=f.laws(name,c)
            logits=t.read()
            out={k:write(f,name,c,laws,logits[k]) for k in METHODS}
            candidates[name]=(laws,out)
        # Both physical heads have been written before even encoding a query.
        x=f.view(query)
        y=f.observe(query)
        rec={}
        for name,t in teachers.items():
            laws,out=candidates[name]
            lp=np.log(laws[x,:,y])
            report={k:dict(nll=float(-p[x,y].mean()),**receipt) for k,(p,receipt) in out.items()}
            direct=softmax(scores(t.b,t.a),axis=1)
            direct_nll=-np.log(np.sum(direct[x]*np.exp(lp),axis=1))
            check(np.max(abs(direct_nll+out['local'][0][x,y]))<.0002,'direct formula')
            before=digest(t.w)
            change=t.update(x,lp) if j<3 else None
            rec[name]=dict(outer=before,update=change,methods=report,direct=float(direct_nll.mean()),
                           parent=float(-np.log(f.p0[name][x,y]).mean()))
        result.append(rec)
    return result


def report(panel):
    out={}
    delta={}
    for m in PRIORITIES:
        group=[run[-1][m] for run in panel.values()]
        y={k:np.array([r['methods'][k]['nll'] for r in group]) for k in METHODS}
        y.update({k:np.array([r[k] for r in group]) for k in ('direct','parent')})
        comparisons={k:paired(y['local']-v) for k,v in y.items() if k!='local'}
        delta[m]=y['local']-y['reset']
        out[m]=dict(means={k:float(v.mean()) for k,v in y.items()},comparisons=comparisons,
                    primary=all(comparisons[k]['passing'] for k in ('reset','coarse')),
                    secondary=all(comparisons[k]['passing'] for k in ('last','bayes')))
    out['interaction']=paired(delta['M1']-delta['M0'])
    inner=[r for run in panel.values() for epoch in run for m in PRIORITIES for r in epoch[m]['methods'].values()]
    outer=[epoch[m]['update'] for run in panel.values() for epoch in run[:3] for m in PRIORITIES]
    out.update(inner=len(inner),outer=len(outer),worst_inner=max(r['error'] for r in inner),
               worst_outer=max(r['error'] for r in outer),worst_leak=max(r['leak'] for r in outer))
    return out


def run(books,dst):
    for row in (HERE/'LOCK.sha256').read_text().splitlines():
        h,file=row.split()
        check(hashlib.sha256((HERE/file).read_bytes()).hexdigest()==h,'seal')
    start=time.monotonic()
    dst.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp)
        f=Family(op)
        data={}
        for book in checked():
            raw=(books/book['file']).read_bytes()
            check(hashlib.sha256(raw).hexdigest()==book['sha256'],'book')
            key=book['id']
            data[key]=evaluate(raw,f,op)
            save(dst/(key+'.json'),data[key])
            print(key,round(time.monotonic()-start,2),flush=True)
        r=report(data)
        print(json.dumps(r,indent=2))
        save(dst/'report.json',dict(op=op.report,keys=digest(f.h),authors=list(data),
                                   summary=r,seconds=time.monotonic()-start))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('books',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    run(args.books,args.out)
