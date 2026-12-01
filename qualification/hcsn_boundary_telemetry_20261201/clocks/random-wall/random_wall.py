"""Survival probability under two uniformly randomized margins for a driftless race."""
from functools import lru_cache
import numpy as np
from scipy.special import gammaln,hyp1f1,ndtr

@lru_cache(maxsize=None)
def quadrature(n):
    nodes,weights=np.polynomial.legendre.leggauss(n)
    return (nodes+1)/2,weights/2

def wedge(a,b,rho,nterms=45):
    beta=np.arccos(-rho);root=np.sqrt(1-rho*rho)
    angle=np.arctan2(b-rho*a,root*a)+np.arcsin(rho)
    z=(a*a+b*b-2*rho*a*b)/(2*root*root)
    total=np.zeros_like(z)
    for n in range(1,2*nterms,2):
        nu=n*np.pi/beta
        factor=np.exp(.5*nu*np.log(z)+gammaln(1+nu/2)-gammaln(1+nu))
        term=factor*hyp1f1(nu/2,nu+1,-z)*np.sin(n*np.pi*angle/beta)/n
        total+=term
        if n>9 and np.max(factor/n)<1e-19:break
    return total*4/np.pi

def probability(rho,L=1.5,nodes=40,terms=45):
    z,wt=quadrature(nodes)
    a,b=L*z[:,None],L*z[None,:]
    if rho==-1:
        ang=np.pi*b/(a+b)
        damp=np.pi**2/(2*(a+b)**2)
        ans=np.zeros_like(damp)
        for k in range(1,44,2):
            ans+=4/(np.pi*k)*np.sin(k*ang)*np.exp(-k*k*damp)
    elif rho==1:
        # Integrate on the two triangles, avoiding a quadrature kink at the diagonal.
        return float(np.sum(2*wt*(1-z)*(2*ndtr(L*z)-1)))
    else:
        ans=wedge(a,b,rho,terms)
    return float(wt@ans@wt)

def independence(L=1.5):
    phi=lambda v: np.exp(-v*v/2)/np.sqrt(2*np.pi)
    mean=2*ndtr(L)-1+2*(phi(L)-phi(0))/L
    return mean**2

def derivative_zero(L=1.5,nodes=80):
    # Joint maximum/argmax density yields an independent 2D quadrature.
    v,w=quadrature(nodes)
    lo=np.pi/2*v
    t=lo[:,None]+(np.pi/2-lo)[:,None]*v[None,:]
    inner=(1-np.exp(-L*L/(2*np.sin(t)**2)))@w
    G=2/np.pi*(np.pi/2-lo)*inner
    return float(np.pi/2*w@(G*G*np.sin(2*lo))/(L*L))

def grid_bias(steps,L):
    continuous=np.sqrt(2/np.pi)
    discrete=np.sum(np.arange(1,steps+1)**-.5)/np.sqrt(2*np.pi*steps)
    return 2*(continuous-discrete)/L
