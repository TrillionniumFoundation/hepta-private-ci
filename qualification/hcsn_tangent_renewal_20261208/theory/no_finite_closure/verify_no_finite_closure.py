"""Exact polynomial counterexamples and independent population-law checks.

No training data, learned parameters, or historical test arrays are used.
The forward validation evolves only a fixed-boundary diffusion and a known
initial refractory-age perturbation before the first full refractory cycle.
"""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform

import numpy as np
import scipy
from scipy.integrate import quad, solve_bvp, solve_ivp
from scipy.sparse import bmat, csc_matrix, diags
from scipy.special import eval_jacobi


def multiply(a,b):
    out=[Fraction(0)]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b):out[i+j]+=x*y
    return out


def moment(poly,power=0):
    return sum((coefficient/Fraction(i+power+1) for i,coefficient in enumerate(poly)),Fraction(0))


def exact_polynomials(order,mass=Fraction(1,5)):
    n=order+1
    q=[Fraction(0)]+[Fraction((-1)**k*math.comb(n+2,k)*math.factorial(n+1+k),
                               math.factorial(k+1)*math.factorial(n+1)) for k in range(n+3)]
    v=q[1:];square=multiply(v,v)
    B=[Fraction(0)]+square
    B[1]+=2;B[2]-=1
    normalizer=mass/moment(B)
    assert q[0]==0 and q[1]==1 and sum(q)==0
    assert sum(Fraction(i)*x for i,x in enumerate(q))==0
    assert all(moment(q,j)==0 for j in range(order+1))
    plus=[normalizer*(x+(q[i] if i<len(q) else 0)) for i,x in enumerate(B)]
    minus=[normalizer*(x-(q[i] if i<len(q) else 0)) for i,x in enumerate(B)]
    assert moment(plus)==moment(minus)==mass
    assert all(moment(plus,j)==moment(minus,j) for j in range(order+1))
    assert plus[0]==minus[0]==0
    assert sum(Fraction(i)*x for i,x in enumerate(plus))==0
    assert sum(Fraction(i)*x for i,x in enumerate(minus))==0
    assert plus[1]==4*normalizer and minus[1]==2*normalizer
    return q,B,normalizer,plus,minus


def densities(order,x,mass=Fraction(1,5)):
    n=order+1;C=float(exact_polynomials(order,mass)[2]);x=np.asarray(x)
    v=(1-x)**2*((-1)**n/(n+1))*eval_jacobi(n,2,1,2*x-1)
    base=x*(2-x+v*v);q=x*v
    return C*(base+q),C*(base-q)


def polynomial_checks():
    output=[];points,weights=np.polynomial.legendre.leggauss(64)
    x=(points+1)/2;weights=weights/2;d=Fraction(351,200);M=Fraction(1,5);R=1-M
    for order in (0,1,2,4,8):
        q,B,C,plus,minus=exact_polynomials(order,M)
        pp,pm=densities(order,x,M)
        errors=[abs(float(np.sum(weights*x**j*(pp-pm)))) for j in range(order+1)]
        jplus,jminus=4*C,2*C
        Aplus,Aminus=12*R/d-4*jplus,12*R/d-4*jminus
        assert Aplus>=0 and Aminus>=0
        # q_age=J(1-z)^2+A z(1-z)^2 has integral d(J/3+A/12).
        assert d*(jplus/3+Aplus/12)==d*(jminus/3+Aminus/12)==R
        fd=[]
        for cells in (128,512,2048,8192,32768):
            h=1/cells;values=densities(order,np.array([h,2*h]),M)
            estimates=[float((4*v[0]-v[1])/(2*h)) for v in values]
            fd.append({'spacing':h,'flux_plus':estimates[0],'flux_minus':estimates[1],
                'max_absolute_error':max(abs(estimates[0]-float(jplus)),abs(estimates[1]-float(jminus)))})
        output.append({'moment_order':order,'density_polynomial_degree':len(B)-1,
            'mass_exact':str(M),'normalizer_exact':str(C),
            'q_coefficients_low_to_high':[str(coefficient) for coefficient in q],
            'moments_equal_exactly':True,'absorbing_and_reflecting_conditions_exact':True,
            'positivity_certificate':'p_plus,p_minus >= (3/4) C y on [0,1]',
            'maximum_quadrature_moment_difference':max(errors),'flux_plus_exact':str(jplus),
            'flux_minus_exact':str(jminus),'flux_ratio_exact':'2',
            'refractory_mass_exact':str(R),'refractory_A_plus_exact':str(Aplus),
            'refractory_A_minus_exact':str(Aminus),'age_inflow_matches_own_flux_exactly':True,
            'initial_age_outflow_zero_exactly':True,'boundary_flux_finite_differences':fd})
    return output


def age_shape(z):return z*(1-z)*(2*z-1)


def fixed_parameters():
    return {'D':1.,'L':1.,'b':0.,'a':.9,'d':351/200,'eta':1.}


def steady_rate(p):return 1/(p['d']+(p['L']**2-(p['L']-p['a'])**2)/(2*p['D']))


def release_difference(t,p):
    return 2*p['eta']*steady_rate(p)*age_shape(1-t/p['d']) if 0<=t<=p['d'] else 0.


def first_hit_images(t,p,terms=8):
    if t<=0:return 0.
    answer=0.;D=p['D'];L=p['L'];a=p['a']
    for n in range(terms):
        for distance in (a+2*n*L,2*L-a+2*n*L):
            answer+=(-1)**n*distance*math.exp(-distance*distance/(4*D*t))/math.sqrt(4*math.pi*D*t**3)
    return answer


def future_difference_reference(t,p):
    value,error=quad(lambda u:release_difference(u,p)*first_hit_images(t-u,p),0,t,
                     epsabs=2e-13,epsrel=2e-12,limit=160)
    return value,error


def independent_forward(cells,times,p):
    dx=p['L']/cells;centres=(np.arange(cells)+.5)*dx
    diagonal=np.full(cells,-2.);diagonal[0]=-3;diagonal[-1]=-1
    A=diags((np.ones(cells-1),diagonal,np.ones(cells-1)),(-1,0,1),format='csc')*(p['D']/dx**2)
    position=p['a']/dx-.5;left=int(math.floor(position));fraction=position-left
    reset=np.zeros(cells);reset[left]=(1-fraction)/dx;reset[left+1]=fraction/dx
    flux=csc_matrix(([2*p['D']/dx],([0],[0])),shape=(1,cells))
    zero_row=csc_matrix((1,cells));zero_column=csc_matrix((cells,1));zero=csc_matrix((1,1))
    augmented=bmat([[A,zero_column,zero_column],[flux,zero,zero],[zero_row,zero,zero]],format='csc')
    source=np.r_[reset,0.,1.]
    solution=solve_ivp(lambda t,y:augmented@y+source*release_difference(t,p),
        (0,float(times[-1])),np.zeros(cells+2),method='BDF',jac=augmented,
        t_eval=times,rtol=2e-10,atol=2e-13)
    if not solution.success:raise RuntimeError(solution.message)
    baseline=steady_rate(p)/p['D']*np.minimum(centres,p['a'])
    values=2*p['D']*solution.y[0]/dx
    mass_residual=dx*solution.y[:cells].sum(axis=0)-solution.y[-1]+solution.y[-2]
    return {'cells':cells,'flux_differences':values.tolist(),
        'maximum_mass_balance_error':float(np.max(np.abs(mass_residual))),
        'minimum_actual_density_minus':float(np.min(baseline[:,None]-solution.y[:cells]/2)),
        'maximum_stationary_grid_residual':float(np.max(np.abs(A@baseline+steady_rate(p)*reset))),
        'rhs_evaluations':solution.nfev,'linear_factorizations':solution.nlu}


def hit_transform(s,p):
    k=math.sqrt(s/p['D']);L=p['L'];a=p['a']
    return (math.exp(-k*a)+math.exp(-k*(2*L-a)))/(1+math.exp(-2*k*L))


def age_resolvent_bvp(s,p):
    forcing,quadrature_error=quad(lambda t:math.exp(-s*t)*release_difference(t,p),
                                 0,p['d'],epsabs=1e-13,epsrel=1e-13)
    left=p['a'];right=p['L']-p['a'];D=p['D'];delay_factor=math.exp(-s*p['d'])
    def ode(t,y,parameter):
        return np.array([left*y[1],left*s/D*y[0],right*y[3],right*s/D*y[2]])
    def boundary(ya,yb,parameter):
        j=parameter[0]
        return np.array([ya[0],yb[3],yb[0]-ya[2],
                         D*(ya[3]-yb[1])+forcing+delay_factor*j,j-D*ya[1]])
    mesh=np.linspace(0,1,81)
    sol=solve_bvp(ode,boundary,mesh,np.zeros((4,len(mesh))),p=np.array([0.]),
                  tol=2e-11,max_nodes=10000)
    if not sol.success:raise RuntimeError(sol.message)
    H=hit_transform(s,p);reference=H*forcing/(1-delay_factor*H)
    return {'s':s,'initial_age_release_transform':forcing,'forcing_quadrature_error_estimate':quadrature_error,
        'bvp_flux_transform':float(sol.p[0]),'closed_flux_transform':reference,
        'absolute_error':abs(float(sol.p[0])-reference),
        'boundary_residual':float(np.max(np.abs(boundary(sol.y[:,0],sol.y[:,-1],sol.p)))),
        'maximum_ode_residual':float(np.max(sol.rms_residuals)),'mesh_nodes':len(sol.x)}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError('Use a new output file; do not overwrite scientific evidence.')
    p=fixed_parameters();times=p['d']*np.array([.05,.15,.30,.45])
    references=[future_difference_reference(float(t),p) for t in times]
    reference=np.array([value for value,error in references])
    assert np.all(reference>0)
    forward=[independent_forward(cells,times,p) for cells in (80,160,320)]
    for row in forward:
        row['maximum_flux_error_vs_image_convolution']=float(np.max(np.abs(np.array(row['flux_differences'])-reference)))
    assert all(forward[i+1]['maximum_flux_error_vs_image_convolution']<forward[i]['maximum_flux_error_vs_image_convolution'] for i in range(len(forward)-1))
    assert max(row['maximum_mass_balance_error'] for row in forward)<1e-10
    assert min(row['minimum_actual_density_minus'] for row in forward)>0
    transforms=[age_resolvent_bvp(s,p) for s in (.3,1.,5.,20.)]
    assert max(row['absolute_error'] for row in transforms)<1e-9
    T=float(times[-1]);n=8;distances=(p['a']+2*n*p['L'],2*p['L']-p['a']+2*n*p['L'])
    assert min(distances)**2>6*p['D']*T
    omitted_pair=sum(c*math.exp(-c*c/(4*p['D']*T))/math.sqrt(4*math.pi*p['D']*T**3) for c in distances)
    asymptotics=[]
    for s in (10.,100.,1000.,10000.):
        k=math.sqrt(s/p['D']);H=hit_transform(s,p)
        chi=steady_rate(p)*k*math.tanh(k*p['L'])/(1-math.exp(-s*p['d'])*H)
        asymptotics.append({'s':s,'chi_over_J_sqrt_s_over_D':chi/(steady_rate(p)*k),
            'minus_log_H_over_sqrt_s':-math.log(H)/math.sqrt(s)})
    result={'scope':'Pure mathematical counterexamples for a fixed-boundary reflected diffusion with reset and deterministic refractory age; no empirical training/test data.',
        'implementation_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'numpy_version':np.__version__,'scipy_version':scipy.__version__,'python_version':platform.python_version(),
        'polynomial_moment_counterexamples':polynomial_checks(),'population_parameters':p,
        'age_counterexample':{'stationary_rate_exact':'4/9','active_mass_exact':'11/50','refractory_mass_exact':'39/50',
            'age_shape':'g(z)=z(1-z)(2z-1)','initial_inflow_and_outflow_identical':True,
            'initial_active_densities_identical':True,'times':times.tolist(),
            'reference_future_flux_differences':reference.tolist(),
            'image_quadrature_error_estimates':[error for value,error in references],
            'image_terms':8,'uniform_first_hit_image_tail_bound':omitted_pair,
            'uniform_convolution_tail_bound':T*.5*p['eta']*steady_rate(p)*omitted_pair,
            'finite_volume_forward':forward,'full_reset_delay_resolvent_checks':transforms},
        'nonrational_response':{'proof_basis':'Positive-real high-frequency chi(s) ~ J_star sqrt(s/D), incompatible with any nonzero rational transfer degree; no noncancellation-of-poles assumption.',
            'asymptotic_numerical_checks':asymptotics},
        'limitations':['No impossibility claim for special invariant families or restricted inputs.',
            'Delay/history states and controlled finite approximations are permitted alternatives.',
            'Finite-LTI obstruction concerns ordinary finite-dimensional constant-coefficient rational realizations; singular encodings are outside this statement.',
            'Forward numerics verify a fixed zero-drift example; exact counterexample algebra is the proof.']}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'output':args.output.name,'exact_polynomial_cases':len(result['polynomial_moment_counterexamples']),
        'reference_future_flux_differences':reference.tolist(),
        'forward_maximum_errors':[row['maximum_flux_error_vs_image_convolution'] for row in forward],
        'bvp_maximum_error':max(row['absolute_error'] for row in transforms),
        'maximum_quadrature_moment_difference':max(row['maximum_quadrature_moment_difference'] for row in result['polynomial_moment_counterexamples'])},indent=2))


if __name__=='__main__':main()
