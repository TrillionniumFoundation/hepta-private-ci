"""Full 65-column, ten-target CPU comparison on the distribution's built-in digits data."""
import numpy as np
import hashlib,math,time
import integer as it, certified as cert
def load():
    from sklearn.datasets import load_digits
    X,y=load_digits(return_X_y=True)
    assert X.shape==(1797,64) and y.shape==(1797,)
    raw=X.astype('u1').tobytes()+y.astype('u1').tobytes()
    digest=hashlib.sha256(raw).hexdigest()
    assert digest=='87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826'
    X=np.c_[X/16.,np.ones(len(X))]
    Y=np.eye(10)[y]
    return X[:1400].copy(),Y[:1400].copy(),X[1400:].copy(),y[1400:].copy(),digest
def integer_system(X,Y,reg):
    a=(X*16).astype(np.int64);b=(Y*16).astype(np.int64)
    assert (a/16==X).all() and (b/16==Y).all() and np.abs(a).max()<=16 and np.abs(b).max()<=16 and len(X)==1400
    # Every dot-product magnitude is bounded by 1400*16*16 in int64.
    T=a.T@np.concatenate((a,b),1)
    p,q=reg.as_integer_ratio()
    assert p>0 and q%256==0
    M=[[int(x)*(q//256) for x in row] for row in T]
    for i in range(64):M[i][i]+=p
    return M,q,tuple(np.flatnonzero(np.max(np.abs(a),axis=0)==0).tolist())
def float_system(X,Y,reg):
    H=X.T@X
    H.flat[:64*66:66]+=reg
    return H,X.T@Y
def exact(M):
    B=[r.copy() for r in M];prev=1
    n=len(M);k=len(M[0])-n
    for j in range(n-1):
        pivot=B[j][j]
        assert pivot>0
        for i in range(j+1,n):
            f=B[i][j]
            for t in range(j+1,n+k):
                B[i][t],r=divmod(pivot*B[i][t]-f*B[j][t],prev)
                assert not r
            B[i][j]=0
        prev=pivot
    d=B[n-1][n-1]
    assert d>0
    A=[[0]*k for i in range(n)]
    for i in range(n-1,-1,-1):
        for c in range(k):
            v=B[i][n+c]*d-sum(B[i][l]*A[l][c] for l in range(i+1,n))
            A[i][c],r=divmod(v,B[i][i])
            assert not r
    return np.array([[a/d for a in row] for row in A]),A,d
def validate(M,answer):
    W,A,d=answer
    for i,row in enumerate(M):
        for c,w in enumerate(W[i]):
            assert sum(row[j]*A[j][c] for j in range(65))==row[65+c]*d
            it.nearest(float(w),A[i][c],d)
def shortcut(X,Y,reg,trace=None,replay=None,proposer=np.linalg.solve):
    M,Q,zero=integer_system(X,Y,reg)
    H,b=float_system(X,Y,reg)
    assert all(not any(x for j,x in enumerate(M[i]) if j!=i) for i in zero)
    valid=[i for i in range(65) if i not in zero]
    sums=M[64][:64];count=M[64][64]
    k=max(count,it.ceil_norm(sums))
    Lnum,Lden=reg.as_integer_ratio()
    def solve(f,j):
        v=proposer(H,f) if replay is None else np.frombuffer(bytes.fromhex(replay[j]),dtype='<f8').reshape(65,10)
        if trace is not None:trace.append(v.astype('<f8').tobytes().hex())
        return it.encode(v)
    center,d=solve(b,0)
    K=np.array([r[:65] for r in M],dtype=object)
    C=np.array([r[65:] for r in M],dtype=object)
    def residual(P,d):return (K@np.asarray(P,dtype=object)-C*d).tolist()
    r=residual(center,d)
    for j in range(1,5):
        u,v=solve(np.array([[x/(d*Q) for x in row] for row in r]),j)
        D=max(d,v)
        center=[[x*(D//d)-z*(D//v) for x,z in zip(row,step,strict=True)] for row,step in zip(center,u,strict=True)]
        d=D
        r=residual(center,d)
        done=True
        for c in range(10):
            u=it.ceil_norm([count*r[i][c]-sums[i]*r[64][c] for i in range(64)])
            a=abs(r[64][c])*count*Lnum*Q+k*u*Lden
            den=count*count*Lnum*Q*d
            if not cert.inside([center[i][c] for i in valid],d,a,den):done=False;break
        if done:
            w=np.array([[x/d for x in row] for row in center]);w[list(zero)]=0.
            return w,j
    return exact(M)[0],0

def pcg(X,Y,reg,torch=None):
    # Ten independent Jacobi-preconditioned conjugate-gradient solves in lockstep.
    if torch is None:
        H,b=float_system(X,Y,reg)
        apply=lambda v:H@v
        diag=H.diagonal()[:,None]
    else:
        z=torch.from_numpy(X)
        t=torch.from_numpy(Y)
        b=(z.T@t).numpy()
        diag=(z*z).sum(0).numpy()[:,None]
        diag[:-1]+=reg
        def apply(v):
            h=torch.from_numpy(v).requires_grad_()
            loss=((z@h).square().sum()+reg*h[:-1].square().sum())*.5
            loss.backward()
            return h.grad.numpy()
    w=np.zeros_like(b);r=b.copy();z0=r/diag;u=z0.copy()
    a=(r*z0).sum(0)
    denom=np.maximum(np.linalg.norm(b,axis=0),1.)
    first=None
    for step in range(1,513):
        h=apply(u)
        inner=(u*h).sum(0)
        alpha=np.divide(a,inner,out=np.zeros_like(a),where=inner>0)
        w+=u*alpha;r-=h*alpha
        error=np.linalg.norm(r,axis=0)/denom
        if np.max(error)<=1e-8 and first is None:first=step
        if np.max(error)<=1e-12:break
        z0=r/diag
        new=(z0*r).sum(0)
        beta=np.divide(new,a,out=np.zeros_like(a),where=a>0)
        u=z0+u*beta
        u[:,error<=1e-12]=0
        a=new
    return w,dict(iterations=step,first_relative_1e8=first,estimated=float(np.max(error)))
def score(w,ref,X,Y,T,targets,reg):
    H,b=float_system(X,Y,reg)
    p=T@w
    delta=w-ref
    cost=np.sum((X@ref-Y)**2)+reg*np.sum(ref[:-1]**2)
    gap=np.sum((X@delta)**2)+reg*np.sum(delta[:-1]**2)
    maxima=lambda x,y:float(np.max(abs(x-y)/(1+np.maximum(abs(x),abs(y)))))
    return dict(holdout_correct=int(np.sum(p.argmax(1)==targets)),test_count=len(T),gap_ratio=float(gap/cost),
        reference_loss=float(cost),correctly_rounded=int((w.astype('<f8').view('<u8')==ref.astype('<f8').view('<u8')).sum()),
        max_scaled_coefficients=maxima(w,ref),max_scaled_predictions=maxima(p,T@ref),
        relative_residual=float(np.max(np.linalg.norm(H@w-b,axis=0)/np.maximum(np.linalg.norm(b,axis=0),1.))))

