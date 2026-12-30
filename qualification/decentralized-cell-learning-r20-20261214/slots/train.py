"""Fit free common boundary under exact per-pair score ties and check all other inequalities."""
from slot import *
from scipy.optimize import minimize

def optimize(H,Y,skip,M,initial):
    P,D,A,U,Q=whiten(H,M)
    ref=null(initial@P,A,U)
    matrix=ref.copy()
    active=set()
    trace=[]
    stalled=0
    for step in range(60):
        W=matrix@D
        stat,pairs=scan(H,Y,skip,W)
        row=dict(step=step,active=len(active),max_tie=float(np.abs(M@W.ravel()).max()),
                norm=float(np.linalg.norm(W)),**stat)
        trace.append(row)
        print(row,file=sys.stderr,flush=True)
        if stat['violated']==0:return W,Q,trace
        before=len(active)
        active.update(pairs)
        if before==len(active):
            stalled+=1
            if stalled>=4:break
        pair=np.array(sorted(active),dtype='i8')
        X=H.reshape(-1,128)[pair[:,0]]
        Z=np.column_stack([X,np.ones(len(X))])@D.T
        B=np.eye(7)[Y.ravel()[pair[:,0]]]-np.eye(7)[pair[:,1]]
        rows=[]
        for v in B.T:
            ids=np.flatnonzero(v)
            rows.append((ids,Z[ids]*v[ids,None]))
        ridge=1.e-10 if stalled else 1.e-6
        def fg(v):
            R=null(v.reshape(7,129),A,U)
            e=np.full(len(X),.10)
            for c,(ids,RX) in enumerate(rows):
                e[ids]-=RX@R[c]
            np.maximum(e,0,out=e)
            diff=R-ref
            grad=ridge*diff
            for c,(ids,RX) in enumerate(rows):
                grad[c]-=e[ids]@RX
            return .5*(e@e+ridge*(diff.ravel()@diff.ravel())),null(grad,A,U).ravel()
        result=minimize(fg,matrix.ravel(),method='L-BFGS-B',jac=True,
            options=dict(maxiter=2200 if stalled else 450,gtol=1.e-8,maxcor=25,ftol=1.e-14))
        matrix=null(result.x.reshape(7,129),A,U)
        row.update(steps=int(result.nit),loss=float(result.fun))
    return None,Q,trace

def fit(args):
    H,Y,F,skip,idx,M,L,p,t,n=slot_inputs(args.work,args.archive,args.index)
    initial=head(n[args.start])
    W,Q,trace=optimize(H,Y,skip,M,initial)
    out=dict(start=args.start,trace=trace,status='unresolved' if W is None else 'feasible')
    if W is not None:
        out.update(matrix=W.tolist(),axes=Q.T.tolist())
    return out

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    sub=parser()
    sub.add_argument('--start',default='refined')
    args=sub.parse_args()
    result=fit(args)
    if args.verify:
        assert result==json.loads((SLOT_BASE/'boundary.json').read_text())
        print('verified all optimizer steps and boundary coefficients')
    else:print(json.dumps(result,sort_keys=True,separators=(',',':')))
