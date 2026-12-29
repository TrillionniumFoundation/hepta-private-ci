"""One live node and eight stored absorbing endpoints; exact input arithmetic.

This defines a NEW jump model.  It does not claim old C0 recursion, a physical
Brownian diffusion, a missing Hessian, a learned true value, or an ODE solution.
"""
from fractions import Fraction as F

BITS = 24


def nearest_dyadic(x):
    scale = 1 << BITS
    return F((2*x.numerator*scale+x.denominator)//(2*x.denominator), scale)


def build(row, resource, trace):
    fees, items = row['fees'], row['chosen_outputs']
    if row['generation_metadata']['budget_prefix_identity'] != resource['original_budget_prefix_identity']:
        raise ValueError('Original actual selected-path budget does not match the fixed four-slot source')
    rho, kappa, A = row['native_inputs'][0]['public_coefficients_exact_binary64']
    common = fees['static_total'][15] + fees['critic']
    u = items[0]['quality']['joint']
    increments, branches, means, seconds = [], [], [], []
    lower, upper = -F(1, 4), F(1)
    net = [u-common]
    for m, source in enumerate(row['native_inputs']):
        increment = fees['dynamic_root']+fees['current'][m]+fees['terminal'][m]-fees['static_total'][15]
        w0, w1 = source['raw_weights']; total = w0+w1
        weights = (w0/total, w1/total)
        outputs = items[1+2*m:3+2*m]
        gross = tuple(x['quality']['joint'] for x in outputs)
        y = tuple(g-increment for g in gross)
        delta = tuple(x-u for x in y)
        a = sum((w*d for w, d in zip(weights, delta)), F())
        v = sum((w*d*d for w, d in zip(weights, delta)), F())
        variance = v-a*a
        b = {'modality': m, 'sign_order': (-1, 1), 'original_outputs': outputs,
            'raw_weight_words': source['original_native_input_words'][:2],
            'raw_weights': (w0, w1), 'raw_total': total, 'normalized_weights': weights,
            'gross': gross, 'incremental_old_fee': increment, 'Y': y, 'u_anchor': u,
            'delta': delta, 'a': a, 'v_noncentral': v, 'conditional_variance_diagnostic': variance,
            'v_equals_variance_plus_mean_squared': v == variance+a*a,
            'absorbing_state_ids': tuple(x['frame_identity'] for x in outputs)}
        # Preserve each formed moment block even if a later model gate fails.
        trace.save('intermediate_return', 'exact_jump_moments', b)
        branches.append(b); increments.append(increment); means.append(a); seconds.append(v)
        net.extend(x-common for x in y)
    gates = {
        'nonnegative_frozen_coefficients': rho >= 0 and kappa >= 0 and 0 <= A <= 1,
        'all4_coefficients_identical': all(x['public_coefficients_exact_binary64'] == (rho,kappa,A)
                                         for x in row['native_inputs']),
        'incremental_fee_in_fixed_quarter_box': all(0 <= x <= F(1,4) for x in increments),
        'all_absorbing_Y_and_terminal_in_common_box': lower <= u <= upper and all(
            lower <= x <= upper for b in branches for x in b['Y']),
        'full_original_external_cash_identity': tuple(net) == row['original_external_net_fractions'],
        'positive_laws_and_noncentral_moments': all(sum(b['normalized_weights'],F()) == 1
            and all(w > 0 for w in b['normalized_weights']) and b['v_noncentral'] >= 0
            and b['conditional_variance_diagnostic'] >= 0 for b in branches),
        'child_monotonicity_sufficient_gate': 2*A*(upper-lower) <= 1,
        'old_fees_not_hardware_calibrated': fees['hardware_time_calibrated'] is False}
    a, v = tuple(means), tuple(seconds)
    na, nv = tuple(nearest_dyadic(x) for x in a), tuple(nearest_dyadic(x) for x in v)
    if any(x < 0 for x in nv):
        raise ArithmeticError('Nonnegative moment rounding must remain nonnegative')
    E = sum((cap*(abs(x-y)+A*abs(z-t))
             for cap,x,y,z,t in zip(resource['u'],a,na,v,nv)),F())
    constant = -rho*u-kappa*u*u*u
    model = {'schema':'ndu.modal4.absorbing-jump.model.v1','row_identity':row['row_identity'],
        'episode_id':row['episode_id'],'gates':gates,'admitted':all(gates.values()),
        'source_scope':'one frozen live node plus original eight absorbing hard-output endpoints',
        'u_anchor':u,'u_terminal_Gstop_gross':u,'utility_coefficients':{'rho':rho,'kappa':kappa,'A':A},
        'utility_coefficients_fixed_not_trained':True,'branches':tuple(branches),
        'exact_a':a,'exact_v_noncentral':v,'nominal':{'a':na,'v':nv,'d':(F(1),)*4,
            'k':resource['k'],'u':resource['u'],'B':resource['B'],'A':A},
        'new_quadratic_rate_cost':'one-half sum r_m^2 per new opportunity time; separately declared',
        'old_cash_common':common,'original_full_path_net_fractions':tuple(net),
        'old_fee_placement':{'common_after_new_solution':common,'branch_incremental':tuple(increments)},
        'old_cash_arithmetic_preserved_but_nonlinear_old_C0_recursion_equivalence':False,
        'resource_embedding':resource,'representative_bits':BITS,
        'representative_rounding':'nearest dyadic; exact ties toward positive infinity',
        'uniform_Hamiltonian_error':E,'constant_dissipation_at_anchor':constant,
        'common_box':(lower,upper),'child_comparison_margin':1-2*A*(upper-lower),
        'properness_lower_rate':rho,'independent_Poisson_clocks_are_new_model_definition':True,
        'physical_sigma_or_Hessian_required':False,'old_Brownian_profile_equivalence':False,
        'true_old_model_value_derivatives_available':False,'u_is_supplied_terminal_anchor_not_solved_value':True,
        'ODE_solution_or_full_horizon_optimum_computed':False,'instant_Stop_is_not_idle_rate_zero':True,
        'hard_codec_or_new_data_gradient_claimed':False}
    return model
