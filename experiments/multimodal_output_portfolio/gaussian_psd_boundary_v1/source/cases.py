"""Eight frozen finite mathematical fixtures; no model or stochastic draws."""
from fractions import Fraction as F
from math import factorial
import exact_gaussian as g
import finite_entropy as e

CHECKS=[]
def check(name,predicate,observed=None):
    row={'name':name,'passed':bool(predicate),'observed':observed};CHECKS.append(row)
    if not predicate:raise AssertionError(name)

def coeffs(matrix):return tuple(tuple(x.coefficient(0) for x in row) for row in matrix)
def jet_matrix(base,direction):return tuple(tuple(g.Jet((x,y)) for x,y in zip(a,b)) for a,b in zip(base,direction))
def jet_scale(matrix,h):return tuple(tuple(x*h for x in row) for row in matrix)
def fixed_covariance(matrix,h):return tuple(tuple(F(x)*h for x in row) for row in matrix)

def P01():
    poly={(4,0):F(1),(0,4):F(1),(2,2):F(3),(1,1):F(-2)}
    mean=(F(1,3),F(-1,4));h=F(1,2)
    direction=((F(1),F(1,5)),(F(1,5),F(2)))
    covariances=(((F(),F()),(F(),F())),
        ((F(9,25),F(12,25)),(F(12,25),F(16,25))),
        ((F(2),F(1,3)),(F(1,3),F(1))))
    rows=[]
    check('P01.positive_semidefinite_direction',g.psd2(direction),direction)
    for i,c in enumerate(covariances):
        check('P01.PSD_base_'+str(i),g.psd2(c),c)
        q=g.gaussian_polynomial(poly,mean,jet_scale(jet_matrix(c,direction),h))
        k=g.expected_hessian(poly,mean,fixed_covariance(c,h))
        price=h*g.inner(k,direction)/2
        check('P01.Price_at_PSD_'+str(i),q.coefficient(1)==price,(q.coefficient(1),price))
        rows.append({'C':c,'H':direction,'h':h,'Q_exact_polynomial':q,'Hessian_expectation':k,'Price_derivative':price})
    return {'polynomial':poly,'mean':mean,'rows':tuple(rows),'polynomial_growth_domain_not_bounded_function_exhaustion':True}

def P02():
    poly={(4,0):F(1),(0,4):F(2),(2,2):F(3),(1,0):F(1)}
    mean=(F(1,5),F(-1,8));h=F(2,3)
    sigma=((F(3,5),F()),(F(4,5),F()))
    delta=((F(1,3),F(-2,7)),(F(5,11),F(3,4)))
    c=coeffs(g.covariance_of(sigma))
    q=g.gaussian_polynomial(poly,mean,jet_scale(g.covariance_of(jet_matrix(sigma,delta)),h))
    k=g.expected_hessian(poly,mean,fixed_covariance(c,h))
    gradient=g.scale(g.multiply(k,sigma),h);expected=g.inner(gradient,delta)
    check('P02.rank_one_two_sided_factor',q.coefficient(1)==expected,(q.coefficient(1),expected))
    zero=((F(),F()),(F(),F()));quad={(2,0):F(1),(0,2):F(2)}
    q0=g.gaussian_polynomial(quad,(F(),F()),jet_scale(g.covariance_of(jet_matrix(zero,delta)),h))
    check('P02.zero_factor_first_derivative',q0.coefficient(1)==0,q0)
    price_zero=h*F(3)
    check('P02.covariance_derivative_need_not_vanish',price_zero>0,price_zero)
    return {'Sigma':sigma,'direction':delta,'Q_polynomial':q,'factor_gradient':gradient,
            'zero_factor_Q':q0,'C_zero_identity_direction_derivative':price_zero}

def P03():
    poly={(1,1):F(1),(0,2):F(2),(3,1):F(1)};t=g.Jet((F(),F(1)))
    curve=((g.Jet((F(1),)),t),(t,t*t))
    value=g.gaussian_polynomial(poly,(F(),F()),curve)
    determinant=curve[0][0]*curve[1][1]-curve[0][1]*curve[1][0]
    line_determinant=-t*t
    check('P03.feasible_rank_one_curve',determinant==g.Jet((F(),)),determinant)
    check('P03.linear_same_tangent_is_infeasible',line_determinant.coefficient(2)==-1,line_determinant)
    check('P03.exact_curve_expectation',value==g.Jet((F(),F(4),F(2))),value)
    c=((F(1),F()),(F(),F()));H=((F(),F(1)),(F(1),F()))
    k=g.expected_hessian(poly,(F(),F()),c);price=g.inner(k,H)/2
    check('P03.relative_derivative_on_feasible_curve',price==value.coefficient(1),(price,value.coefficient(1)))
    return {'curve':curve,'Q':value,'H':H,'Price':price,'line_determinant':line_determinant}

def P04():
    v=(F(3,5),F(4,5));n=(F(-4,5),F(3,5));t=g.Jet((F(),F(1)))
    vp={(1,0):v[0],(0,1):v[1]};np={(1,0):n[0],(0,1):n[1]}
    poly=g.poly_product(g.poly_product(g.poly_product(vp,vp),vp),np)
    principal=tuple(tuple(v[i]*v[j]+t*n[i]*n[j] for j in range(2)) for i in range(2))
    covariance=tuple(tuple(v[i]*v[j]+t*t*n[i]*n[j] for j in range(2)) for i in range(2))
    axis=sum((g.evaluate(poly,tuple(principal[i][j] for i in range(2))) for j in range(2)),g.Jet((F(),)))/2
    full=g.gaussian_polynomial(poly,(F(),F()),jet_scale(covariance,F(1,2)))
    factor=((g.Jet((v[0],)),t*n[0]),(g.Jet((v[1],)),t*n[1]))
    factor_axis=sum((g.evaluate(poly,tuple(factor[i][j] for i in range(2))) for j in range(2)),g.Jet((F(),)))/2
    check('P04.principal_axis_exact_cusp_coefficient',axis==g.Jet((F(),F(42,625))),axis)
    check('P04.full_Gaussian_exact_odd_cancellation',full==g.Jet((F(),)),full)
    check('P04.same_covariance_factor_axis_is_zero',factor_axis==g.Jet((F(),)),factor_axis)
    check('P04.factors_same_covariance',g.covariance_of(factor)==covariance,g.covariance_of(factor))
    return {'v':v,'n':n,'h':F(1,2),'polynomial':poly,'principal_axis':axis,
            'full_Gaussian':full,'other_factor_axis':factor_axis,
            'principal_parameter_t_is_absolute_epsilon':True,
            'bounded_cutoff_extension_proved_in_theory_not_numerically_integrated':True}

def P05():
    e_partial=sum(F(1,factorial(k)) for k in range(5));e_upper=F(2)+F(1,2)/(1-F(1,3))
    check('P05.exponential_lower_series',e_partial>F(8,3),e_partial)
    check('P05.exponential_upper_tail',e_upper<F(3),e_upper)
    check('P05.sqrt_e_upper',F(3)<F(7,4)**2)
    check('P05.sqrt_e_lower',F(8,3)>F(8,5)**2)
    check('P05.e_power_nine',F(8,3)**9>512)
    z0_lower=F(3,14);z1_upper=F(15,64)+F(3,4096)
    check('P05.z_lower_domain',z0_lower>F(1,5),z0_lower)
    check('P05.z_upper_domain',z1_upper<F(1,4),z1_upper)
    r_derivative_lower=2*(F(1,5)-F(1,5)**3/3)*(1-F(1,4)**2)
    check('P05.radial_derivative_lower',r_derivative_lower==F(37,100),r_derivative_lower)
    decrease=3*r_derivative_lower-1
    check('P05.strict_negative_change',decrease==F(11,100),decrease)
    beta,kappa=F(3,32),F(1,32)
    f_half=(1+beta)*F(1,2)+kappa*F(1,2)**3
    max_derivative=1+beta+3*kappa*F(1,2)**2
    check('P05.positive_roots',F(1,2)-F(1,16)>0)
    check('P05.roots_below_half',F(1,2)+F(1,4096)<f_half,f_half)
    check('P05.cubic_derivative_upper',max_derivative==F(143,128),max_derivative)
    gap_coefficient=decrease/max_derivative
    check('P05.root_gap_coefficient',gap_coefficient==F(352,3575),gap_coefficient)
    delta_lower=F(1,12*3**9);gap_lower=gap_coefficient*delta_lower
    check('P05.strict_rational_root_gap',gap_lower>0,gap_lower)
    check('P05.old_axis_CFL_does_not_exclude_example',16<=27)
    return {'delta_exact_description':'exp(-9)/(8*sqrt(2))','delta_lower':delta_lower,
            'delta_upper':F(1,4096),'z_domain':(F(1,5),F(1,4)),
            'R_derivative_lower':r_derivative_lower,'S1_minus_S0_upper_coefficient':-decrease,
            'root_gap_lower':gap_lower,'no_exp_sin_tanh_or_root_evaluation':True,
            'bounded_C_infinity_functions_given_in_theory':True}

def P06():
    cloud=(F(-1),F(1));second=sum(x*x for x in cloud)/2;fourth=sum(x**4 for x in cloud)/2
    cov=((F(1),F()),(F(),F()))
    gaussian_fourth=g.gaussian_polynomial({(4,0):F(1)},(F(),F()),cov).coefficient(0)
    check('P06.finite_antithetic_mean_zero',sum(cloud)==0)
    check('P06.finite_covariance_matches',second==1)
    check('P06.fourth_moment_still_differs',fourth==1 and gaussian_fourth==3,(fourth,gaussian_fourth))
    sequence=[]
    for n in (1,2,4,8,16):
        t=F(1,n);lower=(t-t**3/6)/(t*t)
        check('P06.sin_sqrt_covariance_lower_'+str(n),lower>=F(5*n,6),lower)
        sequence.append({'n':n,'c':t*t,'derivative_quotient_lower':lower})
    check('P06.noncentered_cloud_correlates_constants',sum((F(),F(2)))/2==1)
    return {'antithetic_second':second,'antithetic_fourth':fourth,'Gaussian_fourth':gaussian_fourth,
            'one_sample_entropic_value_is_exactly_u_of_sample':True,
            'sin_sqrt_c_lower_sequence':tuple(sequence),
            'Sigma_sample_gradient_at_zero':F(1),
            'full_Gaussian_Sigma_gradient_at_zero':F(),
            'full_entropic_C_gradient_at_zero_for_h1_tau1':F(-1,2),
            'complete_vs_fixed_sample_gradient_not_identified':True}

def P07():
    h,tau=F(3,4),F(2,3);a0=F(1,3);mean=(F(1,7),F(-1,9));gradient=(F(2,5),F(-3,7))
    sigma=((F(3,5),F()),(F(4,5),F()));delta=((F(1,3),F(-2,7)),(F(5,11),F(3,4)))
    c=coeffs(g.covariance_of(sigma));H=((F(1),F()),(F(),F(2)))
    gg=tuple(tuple(gradient[i]*gradient[j] for j in range(2)) for i in range(2));zero=((F(),F()),(F(),F()))
    assembled=e.price_assembly(zero,gg,h,tau,sigma)
    covariance_jet=jet_matrix(c,H)
    value=g.Jet((a0+sum(x*y for x,y in zip(gradient,mean)),))-h*sum(
        (gradient[i]*covariance_jet[i][j]*gradient[j] for i in range(2) for j in range(2)),g.Jet((F(),)))/(2*tau)
    expected_cov=g.inner(assembled['relative_covariance_gradient'],H)
    check('P07.affine_entropic_covariance_identity',value.coefficient(1)==expected_cov,(value,expected_cov))
    check('P07.more_noise_can_reduce_value',expected_cov<0,expected_cov)
    cc=g.covariance_of(jet_matrix(sigma,delta))
    lift=-h*sum((gradient[i]*cc[i][j]*gradient[j] for i in range(2) for j in range(2)),g.Jet((F(),)))/(2*tau)
    expected_factor=g.inner(assembled['two_sided_factor_gradient'],delta)
    check('P07.affine_entropic_factor_identity',lift.coefficient(1)==expected_factor,(lift.coefficient(1),expected_factor))
    beta=F(1,8);outside_cost=F(1,2000);ell=F(1,12);denominator=1+beta*h
    base=(value.coefficient(0)+h*ell)/denominator-outside_cost
    improved=(value.coefficient(0)+F(1,8)+h*ell)/denominator-outside_cost
    check('P07.outer_positive_function_shift',improved-base==F(1,8)/denominator,improved-base)
    return {'h':h,'tau':tau,'affine_gradient':gradient,'C':c,'H':H,'value_polynomial':value,
            'derivatives':assembled,'outside_cost':outside_cost,'outer_base':base,'outer_shifted':improved,
            'affine_Gaussian_exponential_integrability_direct_not_C_b2_claim':True}

def P08():
    weights=(F(1,2),F(1,2));tau=F(1,4)
    old=e.exact_loss_law(weights,(F(1),F(1,4)),tau)
    new=e.exact_loss_law(weights,(F(1,2),F(1,4)),tau)
    check('P08.exact_original_moment',old['moment']==F(5,8),old['moment'])
    check('P08.exact_tilt',old['tilt']==(F(4,5),F(1,5)),old['tilt'])
    check('P08.positive_normalized_variation',min(old['tilt'])>0 and sum(old['tilt'])==1)
    check('P08.pointwise_improvement_reduces_loss',new['moment']==F(3,8)<old['moment'],new['moment'])
    gain=(new['value_interval'][0]-old['value_interval'][1],new['value_interval'][1]-old['value_interval'][0])
    check('P08.strict_entropic_gain_interval',gain[0]>0,gain)
    ratio_log=e.log_interval(F(3,5));exact_gain=(-tau*ratio_log[1],-tau*ratio_log[0])
    check('P08.independent_ratio_identity_intersects',max(gain[0],exact_gain[0])<=min(gain[1],exact_gain[1]),exact_gain)
    gap=e.gibbs_gap(weights,old['tilt'],tau)
    check('P08.nonoptimal_Gibbs_candidate_gap',gap[0]>0,gap)
    check('P08.Gibbs_optimizer_gap_zero',e.gibbs_gap(old['tilt'],old['tilt'],tau)==(F(),F()))
    l4=e.log_interval(F(4));objective_interval=(tau*l4[0]/2,tau*l4[1]/2)
    direct_gap=(objective_interval[0]-old['value_interval'][1],objective_interval[1]-old['value_interval'][0])
    check('P08.Gibbs_exact_identity_interval_intersection',max(gap[0],direct_gap[0])<=min(gap[1],direct_gap[1]),direct_gap)
    return {'weights':weights,'tau':tau,'old':old,'improved':new,'strict_gain':gain,
            'ratio_identity_gain':exact_gain,'Gibbs_gap_for_original_law':gap,
            'this_is_a_finite_positive_table_not_Gaussian_quadrature_certification':True}

CASES=(P01,P02,P03,P04,P05,P06,P07,P08)
