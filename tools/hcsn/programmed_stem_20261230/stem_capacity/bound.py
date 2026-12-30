"""A finite-CPU certificate, conditional on the recorded F32 axes and IEEE dot arithmetic."""
from bank import *
from functools import lru_cache
def frac(x):return F(float(x))
def norm(A):return max(sum(abs(frac(x)) for x in row) for row in A)
def gamma(k,p):
    assert k<2**p
    return F(k,2**p-k)
def hnorm(v):return sum(math.comb(P,i)*abs(k) for i,k in enumerate(v))
def measured_kernels(Q,V,mode):
    delta=max(sum(abs(frac(x)-G[int(h)]) for x,h in zip(row,hh)) for row,hh in zip(Q,HAM))
    exact=J if mode=='full' else [1/G[0]]+[F(0)]*P
    ev=hnorm([frac(V[0,(1<<h)-1])-v for h,v in enumerate(exact)])
    assert np.array_equal(V,np.array([V[0,(1<<h)-1] for h in range(P+1)])[HAM])
    approx=F(0) if mode=='full' else (hnorm(G)-G[0])/G[0]
    err=approx+hnorm(G)*ev+delta*(hnorm(exact)+ev)
    return err,approx,delta
def certificate(fs,A,V,mode):
    B,Q,s=fs
    n=len(B)
    a,b=map(frac,restrict(B))
    u,v=map(frac,restrict(A))
    common=(a-b)*v+b*(u+(n-1)*v)
    diag=frac(s)*((a-b)*(u-v)+common)
    off=frac(s)*common
    r=abs(diag-1)+(n-1)*abs(off)
    e,ideal_leak,deltaQ=measured_kernels(Q,V,mode)
    # S = s B A T V^t Q^t. Columns of V^t Q^t use row norm of Q V^t.
    model=r+(1+r)*e
    norms=list(map(norm,[A,V,B,Q]))
    assert max(norms)<1024
    gamma_product=(1+gamma(2*n,53))*(1+gamma(2*M,53))*(1+gamma(1,24))*(1+gamma(2*M*n+3,24))-1
    rnd=frac(s)*math.prod(norms)*gamma_product+F(1,10**9)
    assert model+rnd<1
    return dict(source_error=float(r),max_gate_row_error=float(deltaQ),gate_inverse_error=float(e),
            ideal_gate_leakage=float(ideal_leak),rounding=float(rnd),
            uniform_score_error=float(model+rnd),worst_margin=float(1-model-rnd),
            table_domain='all |T_ij|<=1, signs guaranteed for entries larger than the bound')
def geometry():
    return dict(eigenvalues=list(map(float,EIG)),inverse_shells=list(map(float,J)),
      inverse_all_nonzero=bool(all(J)),inverse_min_abs=float(min(map(abs,J))),
      exact_inverse_strings=[str(x) for x in J],diagonal_dominance=float(2*G[0]-hnorm(G)))
