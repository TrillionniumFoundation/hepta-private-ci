"""Exactly two fixed saved development rows; no data-dependent case choice."""
from fractions import Fraction as F
import jump_input
import jump_model
import resource_port
import rate_solve

CALL_UPPER={'saved_input_admission':1,'original_resource_budget':1,'build_jump_model':2,
            'local_global_solve':2,'risk':132,'original_qp':66,'sqrt':130,'exp':260}


def evaluate(raw,trace):
    trace.case='INPUT'
    admitted=trace.call('saved_input_admission',lambda:jump_input.admit(raw),
        {'whole_original_bytes':jump_input.RESULT_BYTES,'whole_original_sha256':jump_input.RESULT_SHA,
         'original_already_retained_as':'INPUT_B2_RESULT.original.json'})
    input_pin=dict(trace.last_return)
    resource=trace.call('original_resource_budget',lambda:resource_port.budget(4),
        {'source_functions':'original modal_path_budget prefix/controller/finish/branch/fixed_limits',
         'text_slots':4,'new_capacity_rule':'max of positive-axis work/remaining; zero axes prohibit'})
    resource_pin=dict(trace.last_return)
    trace.check('fixed_complete_two_development_rows',len(admitted['rows'])==2
        and tuple(x['episode_id'] for x in admitted['rows'])==jump_input.EPISODES,
        {'input_return':input_pin,'cases':jump_input.EPISODES})
    rows=[]
    for i,row in enumerate(admitted['rows']):
        trace.case='DEV'+str(i)
        model=trace.call('build_jump_model',lambda:jump_model.build(row,resource,trace),
            {'row':row,'resource_return':resource_pin,'payoff_coordinate':'gross minus incremental old fee',
             'u_anchor':'same saved Stop15 gross','new_d':(F(1),)*4,'representative_bits':24})
        model_pin=dict(trace.last_return)
        trace.check('all_new_domain_cash_and_comparison_gates',model['admitted'] is True,
                    {'gates':model['gates'],'model_return':model_pin})
        trace.check('v_is_noncentral_Poisson_second_moment',all(
            b['v_noncentral']==b['conditional_variance_diagnostic']+b['a']*b['a']
            for b in model['branches']),{'model_return':model_pin})
        solved=trace.call('local_global_solve',lambda:rate_solve.solve(model,trace),
            {'nominal_problem':model['nominal'],'model_return':model_pin,'maximum_grid_nodes':33})
        solved_pin=dict(trace.last_return)
        lo,hi=solved['exact_jump_control_optimum_bounds']
        trace.check('complete_predeclared_energy_cover',solved['grid'][0]==0
            and len(solved['grid']) in (1,33),{'solve_return':solved_pin,'grid':solved['grid']})
        trace.check('ordered_exact_model_global_bounds',0<=lo<=hi
            and solved['recommended_exact_control_gap_upper']>=0,
            {'solve_return':solved_pin,'control_bounds':(lo,hi)})
        trace.check('all_original_resource_axes',set(solved['resource_usage'])==set(resource['remaining'])
            and all(solved['resource_usage'][k]<=resource['remaining'][k] for k in resource['remaining']),
            {'usage':solved['resource_usage'],'remaining':resource['remaining']})
        trace.check('dissipation_once_and_common_fee_not_recharged',
            solved['exact_jump_Hamiltonian_bounds']==tuple(x+model['constant_dissipation_at_anchor'] for x in (lo,hi))
            and model['old_cash_common']==row['fees']['static_total'][15]+row['fees']['critic'],
            {'model_return':model_pin,'solve_return':solved_pin})
        trace.check('no_physical_or_full_horizon_claim',solved['finite_horizon_ODE_solution'] is None
            and solved['old_C0_or_Brownian_optimality'] is False
            and solved['hardware_execution_or_clock_sampling'] is False,
            {'scope':'new saved-endpoint absorbing model, local anchor only'})
        rows.append({'row_index':i,'episode_id':jump_input.EPISODES[i],'row_identity':row['row_identity'],
            'model_return':model_pin,'solve_return':solved_pin,'model':model,'certificate':solved})
    trace.case='FINAL'
    counts=trace.counts()
    trace.check('actual_boundary_counts_within_fixed_bounds',not set(counts['roles'])-set(CALL_UPPER)
        and all(counts['roles'].get(k,{}).get('requested',0)<=cap for k,cap in CALL_UPPER.items())
        and counts['requested']<=sum(CALL_UPPER.values())
        and counts['requested']==counts['attempted']==counts['returned']==counts['retained'],
        {'counts':counts,'upper':CALL_UPPER})
    return {'schema':'ndu.modal4.absorbing-jump.fixed-dev-return.v1','rows':tuple(rows),
        'input_return':input_pin,'resource_return':resource_pin,'calls':trace.counts(),
        'cases':2,'maximum_new_named_mathematical_calls':sum(CALL_UPPER.values()),
        'call_upper_by_role':CALL_UPPER,'candidate_generator_native_codec_new_target_calls':0,
        'actual_old_input_words_reused_not_reexecuted':True,
        'all_new_exact_arithmetic_risk_and_QP_work_counted_here':True,
        'no_new_unseen_or_N7_generalization':True,'no_online_payoff_or_target_access_permission':True,
        'post_supervision_development_endpoint_payoffs':True,
        'new_profile_not_original_discrete_or_Brownian_NDU':True,
        'full_horizon_ODE_or_optimal_feedback_not_implemented':True,
        'final_success_requires_full_typed_readback_archive_and_normal':True}
