"""Second feasibility solver with squared hinge, retaining the same final margin checks."""
from separate import *
from scipy.optimize import minimize

def search(H,Y,idx,W,rows,initial,refine=False):
    initial_pairs=set(initial)
    U=W.copy()
    trace=[]
    stalled=0
    for step in range(50 if refine else 35):
        pair=np.array(sorted(initial_pairs),dtype='i8')
        target=Y.ravel()[pair[:,0]]
        rival=pair[:,1]
        X=H.reshape(-1,128)[pair[:,0]]
        Z=np.column_stack((X,np.ones(len(X))))
        base=score(X,W)
        b=.10-base[np.arange(len(pair)),target]+base[np.arange(len(pair)),rival]
        coeff=(target[:,None]==rows).astype('f8')-(rival[:,None]==rows)
        if ((np.abs(coeff).sum(1)==0)&(b>.05)).any():return None,trace,'fixed-pair'
        groups=[(np.nonzero(c)[0],c[c!=0]) for c in coeff.T]
        sub=[(ix,v,Z[ix]) for ix,v in groups]
        ridge=1.e-9 if stalled else 1.e-5
        def fg(delta):
            change=delta.reshape(len(rows),129)
            error=b.copy()
            for (ix,v,Q),d in zip(sub,change):
                if len(ix):error[ix]-=v*(Q@d)
            np.maximum(error,0,out=error)
            grad=ridge*change
            for j,(ix,v,Q) in enumerate(sub):
                if len(ix):grad[j]-=(error[ix]*v)@Q
            f=.5*(error@error+ridge*(delta@delta))
            return f,grad.ravel()
        x0=(U-W)[rows].ravel()
        r=minimize(fg,x0,method='L-BFGS-B',jac=True,
                   options=dict(maxiter=2000 if stalled else 350,ftol=1.e-13,gtol=1.e-8,maxcor=25))
        U[rows]=W[rows]+r.x.reshape(len(rows),129)
        q=U.astype('f4').astype('f8')
        diag,viol,_=quantify(H,idx,Y,q,MARGIN)
        trace.append(dict(active=len(pair),inner=int(r.nit),loss=float(r.fun),**diag))
        print('step',step,len(pair),diag,flush=True,file=sys.stderr)
        if not viol:return q,trace,'feasible'
        n=len(initial_pairs)
        initial_pairs.update(viol)
        if len(initial_pairs)==n:
            if not refine or stalled>=4:return None,trace,'unresolved'
            stalled+=1
    return None,trace,'limit'

def sample(H,d,p,t,mode,allowed,refine=False):
    W=head(t)
    Y,idx=labels(d,mode)
    diag,bad,w=quantify(H,idx,Y,W,MARGIN,True)
    graph=covers(w)
    assert allowed in graph['masks'] or allowed==ALL
    U,trace,status=search(H,Y,idx,W,allowed,bad,refine)
    result=dict(mode=mode,initial=diag,lower=graph,allowed=allowed,path=trace,status=status)
    if U is not None:
        net=assign(t,U)
        patch=receipt(t,net)
        assert canonical(replay(patch,replay(patch,t),True))==canonical(t)
        result.update(patch=patch,total_words=support(p,net))
    return result

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    q=parser()
    q.add_argument('mode',choices=['protected','free'])
    q.add_argument('rows',type=str)
    q.add_argument('--refine',action='store_true')
    args=q.parse_args()
    H,d=cached(args.work)
    p,t,*_=inputs(args.archive,args.index)
    result=sample(H,d,p,t,args.mode,list(map(int,args.rows)),args.refine)
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
