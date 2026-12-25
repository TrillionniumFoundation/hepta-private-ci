"""Reconstructed v2 fixed-feature science core. No model/validation/test IO."""
from fractions import Fraction
import hashlib
import math
import time
import numpy as np

ADAM_STEPS=1024
ADAM_LR_FACTOR=.01
ADAM_BETAS=(.9,.999)
ADAM_EPS=1e-8
RADIAL_INWARD=2.**-40
NORM_TOL=Fraction(1,1<<34)
PAIR_TOL=Fraction(1,4096)


def fq(x):return Fraction.from_float(float(x))
def rr(x):
    x=Fraction(x);return {'numerator':str(x.numerator),'denominator':str(x.denominator)}


def outward(x,upper):
    x=Fraction(x);v=float(x);assert math.isfinite(v)
    if (fq(v)<x) if upper else (fq(v)>x):v=math.nextafter(v,math.inf if upper else -math.inf)
    assert (fq(v)>=x) if upper else (fq(v)<=x)
    return v


def sqrt_out(x,upper):
    x=Fraction(x);assert x>=0
    if not x:return 0.
    v=math.sqrt(float(x));assert math.isfinite(v) and v>0
    for _ in range(8):
        if (fq(v)**2>=x) if upper else (fq(v)**2<=x):return v
        v=math.nextafter(v,math.inf if upper else 0.)
    raise ArithmeticError('SQRT_ENCLOSURE')


def lift(x):
    x=np.asarray(x,dtype=np.float64);assert x.ndim==2 and np.isfinite(x).all()
    ratios=[float(v).as_integer_ratio() for v in x.flat]
    exponents=[d.bit_length()-1 for _,d in ratios];e=max(exponents,default=0)
    assert all(d==1<<k for (_,d),k in zip(ratios,exponents))
    return np.array([n<<(e-k) for (n,_),k in zip(ratios,exponents)],dtype=object).reshape(x.shape),e


def exact_statistics(H,T):
    begin=time.process_time();H=np.ascontiguousarray(H,dtype=np.float64);T=np.ascontiguousarray(T,dtype=np.float64)
    assert H.ndim==T.ndim==2 and len(H)==len(T)>0
    h,he=lift(H);t,te=lift(T);n=len(H)
    G=[[Fraction(int(v),n*(1<<(2*he))) for v in row] for row in h.T@h]
    N=[[Fraction(int(v),n*(1<<(he+te))) for v in row] for row in t.T@h]
    C=Fraction(sum(int(v)**2 for v in t.flat),2*n*(1<<(2*te)))
    return {'G_exact':G,'N_exact':N,'C_exact':C,'G':np.array(G,dtype=np.float64),'N':np.array(N,dtype=np.float64),
            'g2':sum(v*v for row in G for v in row),'n2_rows':[sum(v*v for v in row) for row in N],
            'n':n,'d':H.shape[1],'k':T.shape[1],'H_sha256':hashlib.sha256(H.tobytes()).hexdigest(),
            'T_sha256':hashlib.sha256(T.tobytes()).hexdigest(),'statistics_CPU_seconds':time.process_time()-begin}


def shared_radius(W,stats,row):
    assert W.dtype==np.float32 and W.shape==(stats['k'],stats['d']) and np.isfinite(W).all()
    cap2=sum(fq(v)**2 for v in W.flat)/40000;cap=sqrt_out(cap2,False)
    q2=sum((Fraction(1,1<<23)*(abs(fq(v))+fq(cap))+Fraction(1,1<<149))**2 for v in W.flat)
    q=sqrt_out(q2,True);n2=min(sum(stats['n2_rows']),stats['n2_rows'][row])
    if not cap2 or not n2:R=0.;reason='ZERO_BUDGET_OR_MATCHED_DOMAIN_GRADIENT'
    else:
        assert stats['g2']>0
        inward=fq(cap)-4*fq(q);assert inward>0,'NO_QUANTIZATION_SAFE_RADIUS'
        R=sqrt_out(min(inward**2,n2/(4*stats['g2'])),False);assert R>0
        reason='COMMON_SOURCE_CAP_AND_REPAIR_ONLY_ACTIVE_BOUND'
    return {'radius':R,'physical_cap2_exact':cap2,'rounding_guard2_exact':q2,'rounding_guard_upper':q,
            'physical_cap_lower_float':cap,'row':row,'reason':reason,'same_all_four':True}


def norm2(D):return sum(fq(v)**2 for v in np.asarray(D).flat)


def project_sphere(D,R,fallback=None):
    D=np.asarray(D,dtype=np.float64)
    if not R:return np.zeros_like(D)
    n=float(np.linalg.norm(D))
    if n==0:
        assert fallback is not None;D=np.asarray(fallback,dtype=np.float64);n=float(np.linalg.norm(D))
    assert math.isfinite(n) and n>0
    return D*((R*(1.-RADIAL_INWARD))/n)


def final_radial_check(D,R):
    D=project_sphere(D,R);s=norm2(D)
    assert (fq(R)*(1-NORM_TOL))**2<=s<=fq(R)**2
    return D


def objective_rational(stats,D,rows):
    total=stats['C_exact'];d=stats['d']
    for a,r in zip(D,rows):
        total-=sum(v*w for v,w in zip(a,stats['N_exact'][r]))
        total+=sum(a[i]*stats['G_exact'][i][j]*a[j] for i in range(d) for j in range(d))/2
    return total


def objective_exact(stats,D,rows):return objective_rational(stats,[[fq(v) for v in a] for a in D],rows)


def effective_delta_exact(W,edited,rows):
    assert W.dtype==edited.dtype==np.float32 and W.shape==edited.shape
    return [[fq(edited[r,j])-fq(W[r,j]) for j in range(W.shape[1])] for r in rows]


def exact_dual_lower_bound_radius2(stats,Q,rows,mu,radius2):
    assert mu>0 and radius2>=0;m=fq(mu);q=[[fq(v) for v in a] for a in Q];residual2=Fraction(0)
    for a,r in zip(q,rows):
        for j in range(stats['d']):
            residual=sum(a[i]*stats['G_exact'][i][j] for i in range(stats['d']))+m*a[j]-stats['N_exact'][r][j]
            residual2+=residual*residual
    return objective_rational(stats,q,rows)+m*(norm2(Q)-Fraction(radius2))/2-residual2/(2*m)


def exact_dual_lower_bound(stats,Q,rows,mu,R):return exact_dual_lower_bound_radius2(stats,Q,rows,mu,fq(R)**2)


def direct_solve(stats,rows,R):
    start=time.process_time();wall=time.perf_counter();N=stats['N'][list(rows)]
    if not R:return np.zeros_like(N),{'mu':None,'iterations':0,'zero_radius':True,'CPU_seconds':time.process_time()-start,'wall_seconds':time.perf_counter()-wall}
    n2=sum(stats['n2_rows'][r] for r in rows);g=sqrt_out(stats['g2'],True)
    assert fq(R)**2<=n2/(4*stats['g2'])
    lo=outward(fq(sqrt_out(n2,False))/fq(R)-fq(g),False)
    hi=outward(fq(sqrt_out(n2,True))/fq(R),True);assert 0<lo<=hi
    initial=[lo,hi];I=np.eye(stats['d']);iterations=0
    def solve(mu):
        value=np.linalg.solve(stats['G']+mu*I,N.T).T;assert np.isfinite(value).all();return value
    for _ in range(96):
        mid=lo+(hi-lo)/2
        if mid==lo or mid==hi:break
        D=solve(mid);iterations+=1
        if np.linalg.norm(D)>R:lo=mid
        else:hi=mid
    D=final_radial_check(solve(hi),R)
    return D,{'mu':hi,'iterations':iterations,'initial_mu_bracket':initial,'final_mu_bracket':[lo,hi],
              'exact_shift_condition_upper':rr(1+fq(g)/fq(hi)),'zero_radius':False,'model_BP':0,
              'CPU_seconds':time.process_time()-start,'wall_seconds':time.perf_counter()-wall}


def numpy_adam_reference(stats,rows,R,steps=1024):
    N=stats['N'][list(rows)]
    if not R:return np.zeros_like(N),{'updates':0}
    D=project_sphere(N,R);m=np.zeros_like(D);v=np.zeros_like(D)
    for t in range(1,steps+1):
        grad=D@stats['G']-N;m=.9*m+.1*grad;v=.999*v+.001*grad*grad
        proposal=D-.01*R*(m/(1-.9**t))/(np.sqrt(v/(1-.999**t))+1e-8)
        D=project_sphere(proposal,R,fallback=D)
    return final_radial_check(D,R),{'updates':steps}


def serialize_candidate(W,D,rows,info):
    assert W.dtype==np.float32 and D.shape==(len(rows),W.shape[1])
    edited=W.copy();edited[list(rows)]=(W[list(rows)].astype(np.float64)+D).astype(np.float32)
    mask=np.ones(len(W),dtype=bool);mask[list(rows)]=False
    assert edited[mask].tobytes()==W[mask].tobytes() and np.isfinite(edited).all()
    effective=effective_delta_exact(W,edited,rows)
    s=sum(v*v for row in effective for v in row)
    e2=sum((effective[i][j]-fq(D[i,j]))**2 for i in range(len(rows)) for j in range(W.shape[1]))
    assert s<=info['physical_cap2_exact'],'STORED_PHYSICAL_CAP'
    assert e2<=info['rounding_guard2_exact'],'STORED_ROUNDING_BOUND'
    e=sqrt_out(e2,True);R=fq(info['radius']);lower=max(Fraction(0),R*(1-NORM_TOL)-fq(e));upper=R+fq(e)
    assert lower**2<=s<=upper**2
    return edited,{'effective_norm2_exact':rr(s),'rounding_error2_exact':rr(e2),'rounding_error_upper':e,
                   'effective_norm_float':math.sqrt(float(s)),'effective_norm_interval_exact':[rr(lower),rr(upper)],
                   'unchanged_rows_exact':True,'actual_physical_cap_verified':True,
                   'F32_weight_sha256':hashlib.sha256(edited.tobytes()).hexdigest()}


def matching_pair(R,direct,adam):
    if not R:return {'qualified':True,'zero_radius':True,'exact_stored_norm_equal':True}
    envelope=fq(direct['rounding_error_upper'])+fq(adam['rounding_error_upper'])+2*fq(R)*NORM_TOL
    return {'qualified':envelope<=PAIR_TOL*fq(R),'zero_radius':False,'same_continuous_target_radius':R,
            'paired_stored_norm_gap_upper_exact':rr(envelope),'relative_envelope_float':float(envelope/fq(R)),
            'maximum_relative_envelope':float(PAIR_TOL),
            'exact_stored_norm_equal':direct['effective_norm2_exact']==adam['effective_norm2_exact'],
            'claim':'Common continuous R plus verified rounding envelope; not exact stored norm equality'}
