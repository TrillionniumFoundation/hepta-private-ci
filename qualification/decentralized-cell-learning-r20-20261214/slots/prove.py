"""Verify a box of 2**19 concrete float32 heads using a bound uniform in the sign choices."""
from slot import *

def obtain():
    b=json.loads((SLOT_BASE/'boundary.json').read_text())
    assert b['status']=='feasible'
    W=np.array(b['matrix'])
    R=np.array(b['axes']).reshape(19,7,129)
    assert R.shape==(19,7,129) and W.shape==(7,129)
    assert np.isfinite(W).all() and np.isfinite(R).all()
    return W,R

def emit(W,R,power,mask):
    assert power>=0 and 0<=mask<1<<len(R)
    child=W.copy()
    for i,axis in enumerate(R):
        child+=np.ldexp(axis,-power)*(1 if mask&(1<<i) else -1)
    return child.astype('f4').astype('f8')

def prove(H,Y,skip,M,W,R,exps=range(4,18)):
    e=np.array(list(exps))
    delta=2.**(-e)
    min_margin=np.full(len(e),np.inf)
    max_err=np.zeros(len(e))
    nom=np.inf
    dev=0.
    n=Y.shape[0]
    MX=M@W.ravel()
    MR=M@R.reshape(19,-1).T
    good=np.diag(MR)
    bad=np.abs(MR).sum(1)-np.abs(good)
    assert np.min(good-bad)>.99
    # Bound the error of forming and decoding the actual float32 model, per class.
    # Binary64 diagnostics error and minor slack are included. See THEORY.zh-CN.md.
    tol=2.**-22
    extra=2.**-110
    axis_l1=np.abs(R).sum(0)
    for i in range(0,n,128):
        y=Y[i:i+128].ravel()
        X=H[i:i+128].reshape(-1,128)
        ids=np.arange(len(X))
        s=score(X,W)
        hidden=np.abs(X)
        a=score(hidden,np.abs(W))
        b=score(hidden,axis_l1)
        z=score(X,R.reshape(-1,129)).reshape(len(X),19,7)
        swing=np.abs(z).sum(1)
        ignore=skip[i:i+128].ravel()
        skip_at=np.nonzero(ignore>=0)[0]
        gap=s[ids,y,None]-s
        gap[ids,y]=np.inf
        gap[skip_at,ignore[skip_at]]=np.inf
        change=swing[ids,y,None]+swing
        nom=min(nom,float(gap.min()))
        dev=max(dev,float(change.max()))
        lower=gap-tol*(a[ids,y,None]+a)-2*extra
        slope=change+tol*(b[ids,y,None]+b)
        for k,d in enumerate(delta):
            max_err[k]=max(max_err[k],tol*(a+d*b).max()+extra)
            min_margin[k]=min(min_margin[k],(lower-d*slope).min())
    cert=[]
    for i,d in enumerate(delta):
        pair=(d*(good-bad)-np.abs(MX)).min()-2*max_err[i]
        cert.append(dict(power=int(e[i]),step=float(d),min_common=float(min_margin[i]),
            min_switch=float(pair),score_error=float(max_err[i]),
            guaranteed=float(min(min_margin[i],pair))))
    return dict(rows=len(H),slots=int(Y.size),common_constraints=int(Y.size*6-len(M)),
             controls=len(M),masks=1<<len(M),max_pair_residual=float(np.abs(MX).max()),
             max_axis_residual=float(np.abs(MR-np.eye(len(M))).max()),
             min_common_center=nom,max_swing=dev,sweep=cert)

def verify(args):
    H,Y,F,skip,idx,M,L,p,t,n=slot_inputs(args.work,args.archive,args.index)
    W,R=obtain()
    return prove(H,Y,skip,M,W,R)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=parser().parse_args()
    result=verify(args)
    if args.verify:
        assert result==json.loads((SLOT_BASE/'certificate.json').read_text())
        print('verified uniform score bounds')
    else:print(json.dumps(result,sort_keys=True,indent=2))
