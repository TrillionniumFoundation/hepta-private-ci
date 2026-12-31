"""Exact saved-coefficient QCQP checks. No model execution or optimization."""
import math
from fractions import Fraction as F
def need(ok,message):
    if not ok:raise ValueError(message)
def finite(x):
    need(type(x) in (int,float) and math.isfinite(x),'finite scalar required')
    return float(x)
def dyad(values):
    pairs=[finite(x).as_integer_ratio() for x in values]
    exponent=max((d.bit_length()-1 for n,d in pairs),default=0)
    return [n<<(exponent-(d.bit_length()-1)) for n,d in pairs],1<<exponent
def vector(values,n):
    need(type(values) in (list,tuple) and len(values)==n,'vector shape')
    return dyad(values)
def matrix(values,n):
    need(type(values) in (list,tuple) and len(values)==n and all(type(row) in (list,tuple) and len(row)==n for row in values),'matrix shape')
    v,d=dyad([x for row in values for x in row])
    return [v[i*n:(i+1)*n] for i in range(n)],d
def mm(A,B):
    n=len(A)
    return [[sum(A[i][k]*B[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
def transpose(A):return [list(row) for row in zip(*A)]
def norm1(A,d):return F(max(sum(abs(A[i][j]) for i in range(len(A))) for j in range(len(A))),d)
def norminf(A,d):return F(max(sum(abs(x) for x in row) for row in A),d)
def shown(x):
    try:approx=float(x)
    except OverflowError:approx=None
    if approx is not None and not math.isfinite(approx):approx=None
    return {'numerator':str(x.numerator),'denominator':str(x.denominator),'float_for_display':approx}
def build_problem(grams,cross,ridge,weights,multipliers):
    need(type(grams) in (list,tuple) and 1<=len(grams)<=21,'group count')
    m=len(grams);n=len(weights)
    need(1<=n<=54 and len(cross)==len(multipliers)==m,'bounded problem shape')
    G=[matrix(g,n) for g in grams];C=[vector(c,n) for c in cross]
    w,dw=vector(weights,n);mu,dm=vector(multipliers,m)
    lam=F.from_float(finite(ridge));need(lam>0,'positive ridge required')
    need(all(x>=0 for x in mu),'nonnegative multipliers required')
    for M,D in G:need(M==transpose(M),'exact symmetric stored Gram required')
    q=[]
    for (M,D),(c,dc) in zip(G,C):
        e=F(sum(w[i]*sum(M[i][k]*w[k] for k in range(n)) for i in range(n)),D*dw*dw)
        a=F(sum(x*y for x,y in zip(c,w)),dc*dw)
        q.append(e-2*a)
    DA=m*max([dm*D for M,D in G]+[lam.denominator])
    DB=m*max(dm*dc for c,dc in C)
    A=[[0]*n for _ in range(n)];b=[0]*n
    for g,((M,D),(c,dc)) in enumerate(zip(G,C)):
        factor=DA//(m*D)+mu[g]*(DA//(dm*D))
        for i in range(n):
            for k in range(n):A[i][k]+=factor*M[i][k]
        factor_c=DB//(m*dc)+mu[g]*(DB//(dm*dc))
        for i in range(n):b[i]+=factor_c*c[i]
    for i in range(n):A[i][i]+=lam.numerator*(DA//lam.denominator)
    objective=sum(q,F())/m+lam*F(sum(x*x for x in w),dw*dw)
    comp=-sum((F(mu[g],dm)*q[g] for g in range(m)),F())
    DR=math.lcm(DA*dw,DB)
    r=[2*((DR//(DA*dw))*sum(A[i][k]*w[k] for k in range(n))-(DR//DB)*b[i]) for i in range(n)]
    return {'m':m,'n':n,'q':q,'A':A,'DA':DA,'b':b,'DB':DB,'objective':objective,'complementarity':comp,'residual_sq':F(sum(x*x for x in r),DR*DR)}
def verify_curvature(problem,lower_factor,inverse_factor):
    n=problem['n'];L,DL=matrix(lower_factor,n);R,DR=matrix(inverse_factor,n)
    product=mm(R,L);DD=DR*DL
    delta=[[(DD if i==j else 0)-product[i][j] for j in range(n)] for i in range(n)]
    d1=norm1(delta,DD);di=norminf(delta,DD)
    r1=norm1(R,DR);ri=norminf(R,DR)
    need(d1<1 and di<1 and r1>0 and ri>0,'proposed inverse residual cannot prove invertibility')
    factor_bound=(1-d1)*(1-di)/(r1*ri)
    gram=mm(L,transpose(L));DG=DL*DL
    DE=math.lcm(problem['DA'],DG)
    error=[[problem['A'][i][j]*(DE//problem['DA'])-gram[i][j]*(DE//DG) for j in range(n)] for i in range(n)]
    need(error==transpose(error),'symmetric curvature residual required')
    error_bound=norminf(error,DE)
    kappa=factor_bound-error_bound
    need(kappa>0,'proposed factor does not prove positive Lagrangian curvature')
    return kappa,{'inverse_residual_norm1':shown(d1),'inverse_residual_norminf':shown(di),
        'inverse_norm1':shown(r1),'inverse_norminf':shown(ri),
        'factor_minimum_eigenvalue_lower_bound':shown(factor_bound),
        'symmetric_factorization_error_norm_bound':shown(error_bound),'kappa':shown(kappa)}
def verify_qcqp_bound(grams,cross,ridge,weights,multipliers,lower_factor,inverse_factor):
    p=build_problem(grams,cross,ridge,weights,multipliers)
    out={'schema':'hepta.saved-QCQP-exact-gap-bound.v1','groups':p['m'],'dimension':p['n'],
        'exact_constraints':[shown(x) for x in p['q']],'stored_moment_feasible':all(x<=0 for x in p['q']),
        'objective':shown(p['objective']),'complementarity':shown(p['complementarity']),
        'stationarity_residual_squared':shown(p['residual_sq']),'bound_valid_for_saved_coefficients':False,
        'actual_F32_forward_risk_verified':False,'unseen_gain_verified':False}
    try:
        kappa,proof=verify_curvature(p,lower_factor,inverse_factor)
        out['curvature']=proof
    except ValueError as error:
        out['curvature_failure']=str(error)
        return out
    if not out['stored_moment_feasible']:
        out['bound_refusal']='actual supplied vector violates saved moment constraints'
        return out
    need(p['complementarity']>=0,'nonnegative complementarity required')
    gap=p['complementarity']+p['residual_sq']/(4*kappa)
    out.update(bound_valid_for_saved_coefficients=True,objective_gap_upper_bound=shown(gap),
        objective_lower_bound=shown(p['objective']-gap),
        bound_uses_actual_multipliers_and_residual=True,unverified_m_times_tau_substitution=False)
    return out
