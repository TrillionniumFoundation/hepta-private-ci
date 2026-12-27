"""Fixed global energy cover for the NEW local absorbing-jump Hamiltonian.

Two existing mathematical backends remain byte-identical: exact diagonal QP
and rational saturated-risk enclosures. A 33-node cover is predeclared; an
unresolved wide gap is returned truthfully, never replaced by a local optimum.
"""
from fractions import Fraction as F
from vendor import allocator
from risk_bounds import risk


def dot(a,b):
    return sum((x*y for x,y in zip(a,b)),F())


def _risk(p,energy,trace):
    value=trace.call('risk',lambda:risk(energy,p['A'],trace),{'energy':energy,'scale':p['A']})
    return value,dict(trace.last_return)


def _quadratic(p,r):
    return dot(p['a'],r)-sum((d*x*x/2 for d,x in zip(p['d'],r)),F())


def solve(model,trace):
    if model['admitted'] is not True:
        raise ValueError('Complete new one-jump input/domain/comparison gates required')
    p=model['nominal']
    active=tuple(i for i,x in enumerate(p['u']) if x>0)
    maximum=(F() if not active else min(dot(p['v'],p['u']),
             p['B']*max(p['v'][i]/p['k'][i] for i in active)))
    if not 0<=maximum<=1024:
        raise ValueError('Unchanged strict-risk energy domain')
    grid=(F(),) if maximum==0 else tuple(maximum*F(i,32) for i in range(33))
    rows=[];best=F();best_rates=(F(),)*4;best_index=None
    for j,q in enumerate(grid):
        rq,anchor_pin=_risk(p,q,trace)
        marginal=tuple(a+rq['gp'].hi*v for a,v in zip(p['a'],p['v']))
        problem=allocator.Problem(marginal,p['d'],p['k'],p['u'],p['B'],F())
        answer=trace.call('original_qp',lambda:allocator.solve(problem),
            {'fields':vars(problem),'source_function':'allocator.solve'})
        qp_pin=dict(trace.last_return)
        r=answer['continuous_rates'];mu=answer['resource_shadow_price']
        energy=dot(p['v'],r)
        rr,candidate_pin=_risk(p,energy,trace)
        quadratic=_quadratic(p,r)
        candidate_lo,candidate_hi=quadratic+rr['g'].lo,quadratic+rr['g'].hi
        dual_x=tuple(min(u,max(F(),(b-mu*k)/d))
                     for b,d,k,u in zip(marginal,p['d'],p['k'],p['u']))
        dual=mu*p['B']+sum(((b-mu*k)*x-d*x*x/2
                           for b,d,k,x in zip(marginal,p['d'],p['k'],dual_x)),F())
        c_upper=rq['g'].hi-q*rq['gp'].lo
        node={'index':j,'anchor':q,'grid_risk_return':anchor_pin,
            'grid_risk_g':rq['g'],'grid_risk_gp':rq['gp'],'shifted_marginal':marginal,
            'qp_return':qp_pin,'rates':r,'dual_multiplier':mu,'dual_coordinates':dual_x,
            'dual_upper':dual,'candidate_energy':energy,'candidate_risk_return':candidate_pin,
            'candidate_g':rr['g'],'candidate_quadratic':quadratic,
            'candidate_nominal_bounds':(candidate_lo,candidate_hi),
            'c_upper':c_upper,'node_upper':c_upper+dual}
        trace.save('intermediate_return','complete_energy_node',node)
        rows.append(node)
        if (dual!=answer['continuous_gross_value'] or answer['kkt']['passed'] is not True
                or not 0<=energy<=maximum or any(not 0<=x<=u for x,u in zip(r,p['u']))
                or dot(p['k'],r)>p['B'] or answer['activation_fee']!=0):
            raise ArithmeticError('Full original QP witness/dual/energy differs')
        if candidate_lo>best:
            best,best_rates,best_index=candidate_lo,r,j
    radius=F() if maximum==0 else maximum/64
    curvature=F(4,3)*p['A']
    grid_upper=max(x['node_upper'] for x in rows)+curvature*radius*radius/2
    cells=((rows[0]['node_upper'],) if len(rows)==1 else
           tuple(a['c_upper']+b['dual_upper'] for a,b in zip(rows,rows[1:])))
    quadratic_upper=sum((max(F(),a)**2/(2*d) for a,d in zip(p['a'],p['d'])),F())
    upper=min(grid_upper,max(cells),quadratic_upper)
    if not 0<=best<=upper:
        raise ArithmeticError('Nominal global enclosure contradiction')
    E=model['uniform_Hamiltonian_error']
    exact_quadratic_upper=sum((max(F(),a)**2/(2*d)
                              for a,d in zip(model['exact_a'],p['d'])),F())
    exact_lower,exact_upper=max(F(),best-E),min(upper+E,exact_quadratic_upper)
    if not 0<=exact_lower<=exact_upper:
        raise ArithmeticError('Transferred and direct exact-input bounds contradict')
    recommend=best_rates if best>E else (F(),)*4
    recommendation_lower=best-E if best>E else F()
    remaining=model['resource_embedding']['remaining']
    work=tuple(x['work'] for x in model['resource_embedding']['details'])
    usage={key:sum((F(work[m][key])*recommend[m] for m in range(4)),F()) for key in remaining}
    if any(usage[key]>remaining[key] for key in remaining):
        raise ArithmeticError('New conservative rate embedding violated an original resource axis')
    constant=model['constant_dissipation_at_anchor']
    return {'schema':'ndu.modal4.absorbing-jump.local-global-rate-certificate.v1',
        'nominal_problem':p,'grid':grid,'grid_rows':tuple(rows),'cover_radius':radius,
        'risk_curvature_bound':curvature,'grid_remainder':curvature*radius*radius/2,
        'grid_upper':grid_upper,'cell_upper_bounds':cells,'quadratic_upper':quadratic_upper,
        'nominal_control_optimum_bounds':(best,upper),'nominal_gap':upper-best,
        'best_nominal_lower_candidate':best_rates,'best_index':best_index,
        'uniform_input_representation_error':E,
        'exact_input_direct_quadratic_upper':exact_quadratic_upper,
        'exact_jump_control_optimum_bounds':(exact_lower,exact_upper),
        'exact_jump_Hamiltonian_bounds':(constant+exact_lower,constant+exact_upper),
        'constant_dissipation':constant,'recommended_rates':recommend,
        'recommended_exact_control_lower':recommendation_lower,
        'recommended_exact_control_gap_upper':exact_upper-recommendation_lower,
        'nominal_candidate_exact_control_gap_upper':upper-best+2*E,
        'resource_usage':usage,'r_is_not_probability_distribution':True,
        'idle_is_certified_locally_optimal':exact_upper==0,
        'certified_positive_control_candidate':recommendation_lower>0,
        'new_quadratic_cost_is_separate_from_original_once_paid_fees':True,
        'local_certificate_at':model['u_anchor'],
        'finite_horizon_ODE_solution':None,'feedback_policy':None,
        'old_C0_or_Brownian_optimality':False,'hardware_execution_or_clock_sampling':False,
        'any_original_frame_or_target_modified':False,'native_or_model_called':False}
