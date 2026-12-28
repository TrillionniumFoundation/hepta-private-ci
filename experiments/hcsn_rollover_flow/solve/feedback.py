"""Output-supervised rank restriction, balanced factorization and causal HX replay."""
from .route import fit_dictionary, transform, Reduced, CLOCK, HERE, PENS, risk, load, np, csv
from .study import save, digest
from flow.kernel import flow, inverse
from pathlib import Path
import argparse


def compress(u,d,lam):
    """For fixed mass d, return the full-rank map and nested optimal output projectors."""
    q=np.sqrt(np.repeat(d,u.rank))
    a=u.z*q
    w=np.linalg.solve(a.T@a+lam*np.eye(a.shape[1]),a.T@u.y)
    m=u.y.T@a@w/u.n
    values,v=np.linalg.eigh(.5*(m+m.T))
    return w,values[::-1],v[:,::-1]


def factors(w,r):
    u,s,v=np.linalg.svd(w,full_matrices=False)
    assert s[0]>0
    rho=(s[:r]/s[0])**(1/3)
    return (u[:,:r]*rho/4,np.diag(rho),4*s[0]*rho[:,None]*v[:r])


def realize(w,y,q,features,rank):
    """Perform two independent local inverse-control passes, then a linear decoder."""
    a,b,c=factors(w,rank)
    target=(features*q)@a
    t1=flow(inverse(target,'hx',1.5),'hx',1.5)[0]
    t2=flow(inverse(t1@b,'hx',1.5),'hx',1.5)[0]
    predicted=t2@c+y
    ref=(features*q)@w+y
    maximum=float(np.max(abs(predicted-ref)))
    assert maximum<1.e-9 and np.max(abs(target))<=.5+1.e-10
    assert np.max(abs(t2))<=.5+1.e-10
    return predicted,maximum


def replay(root,task,folder):
    rows=[]
    with (folder/(task+'_lock.csv')).open()as f:
        chosen=[row for row in csv.DictReader(f) if row['mode']=='hx' and row['method']=='gates']
    for row in chosen:
        seed,pen=int(row['seed']),float(row['pen'])
        x,y,who,n,t=load(root,task,seed)
        state,f=fit_dictionary(x[:n],task,'hx',seed)
        u=Reduced(f,y[:n])
        d=np.array([float(row['d'+str(k)]) for k in range(8)])
        obj,g,w_direct=u.solution(d,pen)
        assert abs(obj-float(row['objective']))<1.e-8
        assert abs(d@g-min(g)-float(row['gap']))<1.e-8
        q=np.sqrt(np.repeat(d,u.rank))
        start=CLOCK()
        w,e,v=compress(u,d,pen)
        sec=CLOCK()-start
        np.testing.assert_allclose(w*q[:,None],w_direct,atol=1.e-8,rtol=1.e-8)
        z=transform(x[t:],task,'hx',state).reshape(len(y)-t,-1)
        m=32
        # Zero-fill unrevealed raw frames at each prefix. Original source values
        # are unavailable to these calls. The full prefix is scored at the last step.
        stream=[]
        for i in range(1,x.shape[1]+1):
            prefix=x[t:t+m].copy()
            prefix[:,i:]=0.
            now=transform(prefix,task,'hx',state).reshape(m,-1)
            stream.append(now)
        sequence=np.stack(stream,1)
        np.testing.assert_allclose(sequence[:,-1],z[:m],atol=1.e-11)
        for rank in range(1,y.shape[1]):
            # Exact rank-constrained solution at these fixed route weights.
            w0=w@v[:,:rank]@v[:,:rank].T
            rank_cost=np.sum((u.z@(w0*q[:,None])-u.y)**2)/n+pen*np.sum(w0*w0)/n
            formula=obj+e[rank:].sum()
            assert abs(rank_cost-formula)<1.e-9
            pred,err=realize(w0,u.mean,q,sequence,rank)
            out,maxerr=realize(w0,u.mean,q,z[:,None],rank)
            np.testing.assert_allclose(pred[:,-1],out[:m,0],atol=1.e-10)
            yhat=out[:,0]
            if rank==y.shape[1]-1:
                np.testing.assert_allclose(yhat,z@w_direct+u.mean,atol=1.e-8,rtol=1.e-8)
            rows.append(dict(task=task,seed=seed,pen=pen,rank=rank,objective=rank_cost,
                        conditional_cost_error=abs(rank_cost-formula),
                        upper_gap=rank_cost-obj+float(row['gap']),test_validation_rows=t-n,test_rows=len(yhat),
                        correct=int(sum(yhat.argmax(1)==y[t:].argmax(1))),mse=risk(yhat,y[t:]),
                        feedback_max=max(err,maxerr),prefix_cases=m,solve_s=sec,
                        state_scalars=sum(sum(a.size for a in item) for item in state)))
        print(task,seed,rows[-1],flush=True)
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root')
    p.add_argument('tasks',nargs='+',choices=('av','har','digits'))
    p.add_argument('--out',type=Path,default=HERE)
    args=p.parse_args()
    for task in args.tasks:
        save(args.out/(task+'_feedback.csv'),replay(args.root,task,args.out))
