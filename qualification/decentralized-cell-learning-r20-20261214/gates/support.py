"""Diagnostic second pass. Binary inputs, convex hull support and projected Adam."""
from model import *
import argparse,json

STEPS=(1,4,16,64)
METHODS=['frozen','full','hull']+[f'{scheme}{n}' for n in STEPS for scheme in ('warm','cold')]

def centers(new,y,k=64):
    # Split by the coordinate of greatest Bernoulli variance in the most dispersed class group.
    x=new[:,:61]
    groups=[x[y==t] for t in np.unique(y)]
    def dispersion(g):
        v=g.var(0)
        return len(g)*v.sum(),int(v.argmax())
    priority=list(map(dispersion,groups))
    while len(groups)<k:
        i=int(np.argmax([s for s,d in priority]))
        size,d=priority[i]
        if size==0:break
        g=groups[i]
        groups[i]=g[g[:,d]==0]
        groups.append(g[g[:,d]==1])
        priority[i],extra=map(dispersion,(groups[i],groups[-1]))
        priority.append(extra)
    p=np.stack([g.mean(0) for g in groups])
    anchor=np.stack([g[((g-c)**2).sum(1).argmin()] for g,c in zip(groups,p)])
    return np.unique(np.vstack([p,anchor]),axis=0)

def hull(old,new,y):
    p=centers(new,y)
    x=old[:,:61]
    # Start at the mean, always feasible. A finite FW budget affects coverage, not protection.
    z=np.broadcast_to(x.mean(0),p.shape).copy()
    proj=[]
    for j in range(25):
        w=p-z
        score=x@w.T
        if j in (0,24):
            scale=4/np.maximum(np.linalg.norm(w,axis=1),1.e-8)
            proj.append((np.column_stack([w,-score.max(0)])*scale[:,None]).T)
        if j==24:break
        v=x[score.argmax(0)]-z
        alpha=np.clip((w*v).sum(1)/np.maximum((v*v).sum(1),1.e-16),0,1)
        z+=alpha[:,None]*v
    C=np.column_stack(proj)
    # Quantize the directions before selecting features. Compute bias from the actual old maximum.
    C=np.rint(C*Q)/Q
    C[-1]=-(x@C[:-1]).max(0)
    return C

def projector(old,new,T,base,name):
    if name=='frozen':return base
    if name=='full':return grow(old,new,T,base,'full')
    C=hull(old,new,T.argmax(1))
    H=np.maximum(new@C,0)
    live=H.max(0)>0
    if not live.any():return base
    prior=score(new,base)
    a,b=select(*base,C[:,live],H[:,live],T-prior,48)
    if name=='hull':return a,b
    warm=name.startswith('warm')
    n=int(name[4:])
    assert n in STEPS
    U=a[:61,48:].copy()
    V=b[110:].copy() if warm else np.zeros_like(b[110:])
    if not U.size:return base
    p=a[-1,48:].copy()
    x=new[:,:61]
    rows=old[:,:61]
    params=[U,V]
    m=[np.zeros_like(z) for z in params]
    v=[np.zeros_like(z) for z in params]
    for i in range(1,n+1):
        h=np.maximum(x@U+p,0.)
        logits=prior+h@V
        exp=np.exp(logits-logits.max(1,keepdims=True))
        d=(exp/exp.sum(1,keepdims=True)-T)/len(new)
        dH=(d@V.T)*(h>0)
        # Chain rule through p_j = -max_z <z, U_j>. At a tie use the first maximizer.
        witness=rows[(rows@U).argmax(0)]
        grads=[x.T@dH-witness.T*dH.sum(0),h.T@d+V/len(new)]
        rate=.009*(1-.8*(i-1)/max(1,n-1))*np.sqrt(1-.999**i)/(1-.9**i)
        for k,g in enumerate(grads):
            m[k]=.9*m[k]+.1*g
            v[k]=.999*v[k]+.001*g*g
            params[k]-=rate*m[k]/(np.sqrt(v[k])+1.e-8)
        p=-(rows@U).max(0)
    return np.column_stack([base[0],np.vstack([U,p])]),np.vstack([base[1],V])

def q24(model,old=None):
    a,b=[np.rint(w*Q) for w in model]
    if old is not None and a.shape[1]>48:
        # 61 binary coordinates times int32 stays exactly representable by a double.
        assert np.max(np.abs(a))<2**31
        a[-1,48:]=np.minimum(a[-1,48:],-(old[:,:61]@a[:-1,48:]).max(0))
    assert all(np.isfinite(z).all() and np.max(np.abs(z))<2**31 for z in [a,b])
    return a.astype('<i4'),b.astype('<i4')

def qscore(u,z):
    a,b=z
    x=u.astype('i8')
    h=np.column_stack((x*Q,np.maximum(x@a,0)))
    assert int(np.abs(h).max())*int(np.abs(b.astype('i8')).sum(0).max())<2**63
    return h@b

def check(z,baseq,x):
    assert np.array_equal(z[0][:,:48],baseq[0])
    assert np.array_equal(z[1][:110],baseq[1])
    assert not (x@z[0][:,48:]>0).any()

def measure(panel,name,base,baseq,old,new,t,val,labels,test):
    start=time.perf_counter_ns()
    c0=time.process_time_ns()
    edit=projector(old,new,t,base,name)
    c1=time.process_time_ns()
    z=q24(edit,old)
    check(z,baseq,old)
    c2=time.process_time_ns()
    oldval=qscore(val,baseq).argmax(1)
    pred=qscore(val,z).argmax(1)
    gap=int((pred==labels).sum()-(oldval==labels).sum())
    alarm=int(((pred!=0)&(labels==0)).sum()-((oldval!=0)&(labels==0)).sum())
    accept=gap>0 and (panel=='digits' or alarm<=0)
    live=z if accept else baseq
    bits=b''.join(w.tobytes() for w in live)
    c3=time.process_time_ns()
    held=qscore(test,live).argmax(1)
    c4=time.process_time_ns()
    end=time.perf_counter_ns()
    elapsed=[c1-c0,c2-c1,c3-c2,c4-c3,c4-c0,end-start]
    row=dict(model=sha(z),bytes=len(bits),width=z[0].shape[1],accept=accept,gap=gap,alarm=alarm,
             held=held.astype('u1').tobytes().hex())
    return row,elapsed,z

def run(panel,reps=3):
    x,y,folds,_=cases(panel)
    u=inputs(x)
    T=np.eye(y.max()+1)[y]
    results=[]
    for f,parts,test in folds:
        old=parts[0]
        new=np.concatenate(parts[1:5])
        val=parts[5]
        before=time.process_time_ns()
        base=direct(u[old],T[old])
        baseq=q24(base)
        fit=time.process_time_ns()-before
        rows={}
        order=[]
        reference=qscore(u[old],baseq)
        for rep in range(reps):
            seq=np.random.default_rng(1024+f*reps+rep).permutation(METHODS).tolist()
            order.append(seq)
            for name in seq:
                row,elapsed,z=measure(panel,name,base,baseq,u[old],u[new],T[new],u[val],y[val],u[test])
                if rep==0:
                    # Diagnostic, separate from timing and validation.
                    assert np.array_equal(reference,qscore(u[old],z))
                    train=qscore(u[new],z).argmax(1)
                    p=qscore(u[test],z).argmax(1)
                    rows[name]=dict(report=row,proposed=int(sum(p==y[test])),
                                    train=int(sum(train==y[new])),times=[elapsed])
                else:
                    assert row==rows[name]['report']
                    rows[name]['times'].append(elapsed)
        results.append(dict(fold=f,base_cpu=fit,base=sha(baseq),tasks=rows,order=order))
        print('support',panel,f,flush=True,file=sys.stderr)
    return results

def stateless(data):
    return [{m:[v['report'],v['train'],v['proposed']] for m,v in r['tasks'].items()} for r in data]

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('panel',choices=['agent','digits'])
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    if args.verify:
        prior=json.loads((HERE/('support_'+args.panel+'.json')).read_text())
        assert stateless(run(args.panel,1))==stateless(prior)
        print('verified',args.panel)
    else:print(json.dumps(run(args.panel),sort_keys=True,separators=(',',':')))
