"""Real-valued Gamma first-passage operator and its derivatives on the full drift domain."""
import numpy as np
from scipy.integrate import quad
from scipy.special import betaln,digamma,gammaln,hyp2f1,stdtr


def logstudent(x,k):
    x,k=np.broadcast_arrays(np.asarray(x,float),np.asarray(k,float))
    out=np.empty(x.shape);far=abs(x)>1
    mid=(~far)&(abs(x)>=.1)
    near=(~far)&(~mid)
    out[mid]=np.log(stdtr(2*k[mid],x[mid]))
    if near.any():
        K=k[near];X=x[near]
        slope=np.exp(gammaln(K+.5)-gammaln(K)-.5*np.log(2*np.pi*K))
        tail=X*slope*hyp2f1(.5,K+.5,1.5,-X*X/(2*K))
        out[near]=-np.log(2.)+np.log1p(2*tail)
    if far.any():
        X=x[far];K=k[far];logu=np.log(2*K)-np.logaddexp(np.log(2*K),2*np.log(abs(X)))
        u=np.exp(logu)
        logtail=-np.log(2)-np.log(K)-betaln(K,.5)+K*logu+np.log(hyp2f1(K,.5,K+1,u))
        out[far]=np.where(X<0,logtail,np.log1p(-np.exp(logtail)))
    return out


def logimage(d,m,b,k,t):
    d,m,b,k,t=np.broadcast_arrays(d,m,b,k,t)
    B=b+2*m*d;num=-d+m*t
    logJ=np.empty(d.shape)
    usual=(B>.1*b)|(num>=0)
    if usual.any():
        q=B[usual];K=k[usual];v=num[usual]*np.sqrt(K/(q*t[usual]))
        logJ[usual]=K*(np.log(b[usual])-np.log(q))+logstudent(v,K)
    alt=~usual
    if alt.any():
        D,M,be,K,T=d[alt],m[alt],b[alt],k[alt],t[alt]
        C=(D-M*T)**2/(2*T);z=np.minimum(1.,-B[alt]/C)
        log1mz=np.log(be+(D+M*T)**2/(2*T))-np.log(C)
        term=np.empty(K.shape)
        euler=(z>.7)&(K>.5)
        half=(z>.7)&(K==.5)
        direct=~(euler|half)
        term[direct]=np.log(hyp2f1(K[direct],K[direct]+.5,K[direct]+1,z[direct]))
        term[euler]=(.5-K[euler])*log1mz[euler]+np.log(hyp2f1(1.,.5,K[euler]+1,z[euler]))
        root=np.sqrt(z[half]);term[half]=np.log((2*np.log1p(root)-log1mz[half])/(2*root))
        logJ[alt]=K*(np.log(be)-np.log(C))+betaln(K+.5,.5)-np.log(2*np.pi)+term
    return logJ


def logtails(d,m,b,k,t):
    d,m,b,k,t=np.broadcast_arrays(*[np.asarray(z,float) for z in (d,m,b,k,t)])
    if any(np.any(a<=0) for a in (d,b,k,t)):raise ValueError('positive distance, rate, shape and horizon required')
    u=(d+m*t)*np.sqrt(k/(b*t));j=logimage(d,m,b,k,t)
    lf=np.logaddexp(logstudent(-u,k),j)
    top=logstudent(u,k)
    if np.any(j>=top):raise FloatingPointError('survival below floating point cancellation range')
    ls=top+np.log(-np.expm1(j-top))
    return ls,lf


def shape_derivative(d,m,b,k,t):
    p=k+.5
    const=np.log(d)+k*np.log(b)+gammaln(p)-gammaln(k)-.5*np.log(2*np.pi)+k*np.log(t)
    def nonlog(u):
        R=b*t*u+.5*(d+m*t*u)**2
        density=np.exp(const-p*np.log(R))
        return density*(np.log(b*t)+digamma(p)-digamma(k)-np.log(R))
    def base(u):
        R=b*t*u+.5*(d+m*t*u)**2
        return np.exp(const-p*np.log(R))
    return (quad(nonlog,0,1,weight='alg',wvar=(k-1.,0),epsabs=5e-12,epsrel=2e-10)[0]
           +quad(base,0,1,weight='alg-loga',wvar=(k-1.,0),epsabs=5e-12,epsrel=2e-10)[0])


def partials(d,m,b,k,t,shape=True):
    d,m,b,k,t=np.broadcast_arrays(*[np.asarray(z,float) for z in (d,m,b,k,t)])
    ls,lf=logtails(d,m,b,k,t);ls1,lf1=logtails(d,m,b,k+1,t);F=np.exp(lf)
    image1=k/b*np.exp(logimage(d,m,b,k+1,t))
    h=(d+m*t)**2/(2*t);p=k+.5
    C=np.exp(k*np.log(b)+gammaln(p)-gammaln(k)-p*np.log(b+h)-.5*np.log(2*np.pi*t))
    fd=-2*(C+m*image1);fm=-2*d*image1;ft=d*C/t
    # Derivative wrt Gamma rate, holding shape fixed. Tail side avoids subtracting values near one.
    fb=k/b*np.where(F<.5,F-np.exp(lf1),np.exp(ls1)-np.exp(ls))
    fk=np.array([shape_derivative(*x) for x in zip(*(z.flat for z in (d,m,b,k,t))) ]).reshape(d.shape) if shape else None
    return fd,fm,fb,fk,ft


def torch_hit_probability(d,m,b,k,t):
    """CPU float64, broadcast-aware, first derivatives of a continuous event packet."""
    import torch
    if any(x.device.type!='cpu' or x.dtype!=torch.float64 for x in (d,m,b,k,t)):
        raise ValueError('CPU float64 tensors required')
    class BoundaryProbability(torch.autograd.Function):
        @staticmethod
        def forward(ctx,*xs):
            ctx.save_for_backward(*xs)
            aa=[x.detach().numpy() for x in xs]
            _,logf=logtails(*aa)
            return torch.as_tensor(np.exp(logf),dtype=torch.float64)
        @staticmethod
        def backward(ctx,grad):
            aa=[x.detach().numpy() for x in ctx.saved_tensors]
            deriv=partials(*aa,shape=ctx.needs_input_grad[3])
            return tuple(grad*torch.as_tensor(z,dtype=grad.dtype) if need else None for z,need in zip(deriv,ctx.needs_input_grad))
    return BoundaryProbability.apply(*torch.broadcast_tensors(d,m,b,k,t))
