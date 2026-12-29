"""Second derivation using a nonnegative quadratic and prefix reductions."""
import argparse
import json
from pathlib import Path
from cross import source,np,check,PINS,PLAN,digest,HERE,OUT


def nonnegative(K):
    # Solve .5 z'Kz - 1'z on the nonnegative orthant, adding one violated
    # coordinate to a feasible face at a time. At optimum z'Kz=sum(z),
    # Kz>=1 and Kz=1 on positive coordinates, so z/sum(z) solves the simplex.
    n,d,_=K.shape
    z=np.zeros((n,d))
    active=np.zeros_like(z,dtype=bool)
    index=np.arange(n)
    for step in range(8*d):
        residual=1-(K@z[...,None])[...,0]
        residual[active]=-np.inf
        todo=residual.max(axis=1)>1e-12
        if not np.any(todo):break
        active[index[todo],residual[todo].argmax(axis=1)]=True
        for _ in range(d+1):
            ids=index[todo]
            sub=active[ids]
            A=K[ids]*sub[:,:,None]*sub[:,None,:]+np.eye(d)*(~sub)[:,None,:]
            candidate=np.linalg.solve(A,sub.astype(float)[...,None])[...,0]
            neg=sub&(candidate<=0)
            bad=neg.any(axis=1)
            z[ids[~bad]]=candidate[~bad]
            if not np.any(bad):break
            ids=ids[bad]
            line=candidate[bad]-z[ids]
            ratio=np.full_like(line,np.inf)
            np.divide(-z[ids],line,out=ratio,where=neg[bad]&(line<0.))
            t=ratio.min(axis=1)
            check(np.all((t>=0)&(t<=1)),'feasible segment')
            z[ids]+=line*t[:,None]
            active[ids,ratio.argmin(axis=1)]=False
            z[ids]=np.where(active[ids],np.maximum(z[ids],0.),0.)
            todo[:]=False
            todo[ids]=True
        else:raise ValueError('no feasible step')
    else:raise ValueError('failed nonnegative solve')
    g=np.einsum('ijk,ik->ij',K,z)-1
    peak=max(float(-g.min()),float(abs(g[z>0]).max()))
    check(peak<1e-9 and z.min()>=0 and z.sum(axis=1).min()>0,'nonnegative KKT')
    return z/z.sum(axis=1,keepdims=True),peak,step


def history(x):
    return np.concatenate((np.zeros_like(x[:1]),np.cumsum(x[:-1],axis=0)))


def normalized(a):
    return a/a.sum(axis=-1,keepdims=True)


def softmax(a):
    return normalized(np.exp(a-a.max(axis=-1,keepdims=True)))


def dot(a,b):
    return np.einsum('...k,...k->...',a,b)


def recover(p,y,ok):
    n,d=y.shape
    x=np.empty((n,d,12))
    x[:,:,:10]=p
    for j in range(d):
        cost=(p[ok[:,j],j]-y[ok[:,j],j,None])**2
        at=history(ok[:,j].astype(int))
        recent=np.stack([cost[max(0,t-28):t].mean(axis=0) if t else np.zeros(10) for t in at])
        x[:,j,10]=p[np.arange(n),j,recent.argmin(axis=1)]
        x[at==0,j,10]=p[at==0,j].mean(axis=1)
        x[:,j,11]=dot(p[:,j],softmax(-32*recent))
    err=(x-y[:,:,None])*ok[:,:,None]
    gram=history(np.einsum('tni,tnj->tnij',err,err))+np.eye(12)
    coef,peak,iters=nonnegative(gram.reshape(-1,12,12))
    w=coef.reshape(x.shape)
    freeze=w.copy()
    for j,t in enumerate(history(ok.astype(int)).T):
        if t.max()>=64:freeze[t>=64,j]=w[np.where(t>=64)[0][0],j]
    diag=np.diagonal(gram,axis1=2,axis2=3)
    cov=dot(x,w)
    out={'leader':x[:,:,10],'fast':x[:,:,11],'equal':x.mean(axis=2),'frozen':dot(x,freeze),
         'misroute':dot(x,w[:,:,[9,10,11,0,1,2,3,4,5,6,7,8]]),
         'opposite':dot(x,normalized(np.maximum(0.,2-12*w))),
         'hedge':dot(x,softmax(-diag/2)),'diag':dot(x,normalized(1./diag)),'cov':cov}
    # Deliberately use real-valued b instead of Q48. Compare losses, not digests.
    out['b']=cov
    delta=(y-cov)*ok
    last=np.zeros_like(y)
    last[1:]=delta[:-1]
    raw=np.clip(np.stack([x[:,:,0]-.5,x[:,:,3]-cov,x[:,:,7]-cov,last],axis=2)*2,-1.,1.)
    slopes=np.array([.5]*4+[.125]*4)
    data=np.concatenate((raw,raw),axis=2)
    m=np.zeros_like(data)
    for t in range(n):
        m[t]=data[t]*slopes
        if t:m[t]+=m[t-1]*(1-slopes)
    rhs=history(delta[:,:,None]*m)
    design=4*np.eye(8)+history(np.einsum('tni,tnj,tn->tnij',m,m,ok))
    u=np.linalg.solve(design,rhs[...,None])[...,0]
    out['ema']=np.clip(cov+dot(m,u)/np.maximum(1.,4*abs(u).sum(axis=2)),1/16,15/16)
    return out,w,peak,iters


def fold(v,labels,groups):
    a={'mean':float(v.mean()),'leads':[float(v[labels==h].mean()) for h in (1,6,24)],
       'groups':{k:float(v[i].mean()) for k,i in groups.items()}}
    return a


def flatten(a):
    return [a['mean'],*a['leads'],*[a['groups'][k] for k in sorted(a['groups'])]]


def verify(data,key,result):
    info,_,w0,alt,p,y,ok=data
    base=p[...,:10].copy()
    n,d=y.shape
    if result['seasonal_replaced']:
        base[:,14:21,2]=alt[:,0]
        base[:,35:42,2]=alt[:,1]
    out,w,peak,iters=recover(base,y,ok)
    if key=='ett':
        labels=np.tile(np.repeat([1,6,24],7),2)
        groups={'ETTh1':list(range(21)),'ETTh2':list(range(21,42))}
    elif key=='bike':
        labels=np.repeat([1,6,24],7)
        groups={'weather':[j for j in range(21) if j%7<=3],'usage':[j for j in range(21) if j%7>3]}
    else:
        labels=np.array([1,6,24])
        groups={}
    gaps={}
    if w0 is not None:gaps['coefficients']=float(np.max(abs(w-w0)))
    for k,src in result['original_refs'].items():
        q=p[...,info['methods'].index(src)]
        if k in out:gaps[k]=float(np.max(abs(q-out[k])))
        else:out[k]=q
    check(set(out)==set(result['scores']),'method list')
    check(result['valid_counts']==ok.sum(axis=0).tolist() and result['origins']==n,'counts')
    differences=[]
    def inspect(v,s):
        spec=fold(v,labels,groups)
        check(set(s['groups'])==set(spec['groups']),'group list')
        differences.extend(abs(np.asarray(flatten(s))-np.asarray(flatten(spec))).tolist())
    def average(v,window):
        return np.asarray([a[o][window].mean() for a,o in zip(v.T,ok.T,strict=True)])
    losses={k:(q-y)**2 for k,q in out.items()}
    for k,v in losses.items():
        cell=average(v,slice(None))
        spec=result['scores'][k]
        inspect(cell,spec)
        differences.extend(abs(cell-spec['cell']).tolist())
    for pair,report in result['paired'].items():
        left,right=pair.split('_minus_')
        for name,window in [('all',slice(None)),('early',slice(64)),('late',slice(64,None))]:
            stage=report[name]
            effect=average(losses[left],window)-average(losses[right],window)
            shift=average((out[right]-out[left])**2,window)
            inspect(effect,stage['change'])
            inspect(shift,stage['quadratic'])
            inspect(effect-shift,stage['interaction'])
            wins=sum(bool(q< -1e-10) for q in effect)
            check(stage['wins']==wins,'wins')
            if name=='all':
                passed=wins>d/2 and all(q< -1e-10 for q in flatten(fold(effect,labels,groups)))
                check(stage['consistent']==passed,'consistency')
    check(max(differences)<1e-10 and max(gaps.values(),default=0.)<1e-10,('reduction',key,max(differences),gaps))
    return dict(checked_scalars=len(differences),score_gap=max(differences),gaps=gaps,
                primal_dual_residual=peak,iterations=iters,checked_nonnegative_systems=n*d,
                paired_contrasts=len(result['paired']))


def run(root,report):
    summary=json.loads(report.read_bytes())
    check(summary['post_hoc'] and not summary['changes_eligibility'] and
          summary['code']==digest(HERE/'cross.py') and summary['plan']==PLAN==digest(OUT/'PLAN.md'),'pins')
    audit={}
    for key in PINS:
        data=source(root,key)
        audit[key]=verify(data,key,summary['panels'][key])
        if key=='ett':audit['ett_dedup']=verify(data,key,summary['panels']['ett_dedup'])
    return dict(report=digest(report),audit=audit,source=digest(Path(__file__)),
                common_archive_reader=True,separate_solver=True,reran_backbone=False,
                exact_integer_replay=False,post_hoc=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('report',type=Path)
    a=parser.parse_args()
    print(json.dumps(run(a.root,a.report),indent=2,sort_keys=True,allow_nan=False))
