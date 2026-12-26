"""One robust LP, one RN-even complete model, then original independent gates."""
from event_io import need,read_json,write_json
from validation_support import numeric_profile,norm_report

def execute(context,public,private,budget,result,cost):
    from quantization_robust_lp import compile_lp,solve_once
    from freeze_lp_rounded_Q import freeze_lp_rounded_Q
    from replay_value_candidate import replay_once
    np=context['np'];scipy=context['scipy'];jc=context['jc']
    p=context['problem'];base=context['base'];theta0=context['theta0'];selected=context['selected']
    result['active_stage']='fixed_Belief_quantization_robust_LP_compilation'
    budget.begin(result['active_stage'],60)
    problem=compile_lp(np,jc,p,theta0,selected,cost)
    write_json(private/'LP_COMPILATION.private.json',problem['info'])
    result['compilation']=problem['info']
    bounds_id=write_json(private/'FROZEN_QUANTIZATION_BOUNDS.private.json',{
      'domain_rows':problem['private_domain_rows'],
      'comparison_E_exact_in_original_augmented_order':problem['private_comparison_E_exact'],
      'rows':19959,'coordinates':147,'computed_before_optimizer_return':True})
    result['quantization_bound_input_to_solver_identity']=bounds_id
    budget.end()
    result['active_stage']='unique_HiGHS_dual_simplex'
    budget.begin(result['active_stage'],60)
    q,report=solve_once(np,problem,private,cost);result['LP']=report
    cost['raw_LP_return_vectors']=int((private/'LP_RETURN_VECTOR.private.npz').exists())
    budget.end(report['status'])
    need(numeric_profile(np,scipy)==read_json(public/'NUMERIC_PROFILE_FROZEN.json'),'Runtime unchanged after LP')
    if q is None:
        result['status']='ROBUST_SINGLE_LP_RETURN_REJECTED_NO_CANDIDATE'
        result['blocker']='The unique LP return failed its status, numerical or exact inner-box gate. This is not a proof of global F32 infeasibility.'
        return
    result['active_stage']='one_RN_even_lift_and_complete_candidate_freeze'
    budget.begin(result['active_stage'],10)
    candidate,theta,freeze=freeze_lp_rounded_Q(np,jc,base,q,problem,private,cost)
    result['candidate_freeze']=freeze
    result['norms']=norm_report(jc,theta,p,base,context['r3_result'])
    linf=max(abs(jc.frac(a)-jc.frac(b)) for a,b in zip(theta[:147],theta0[:147]))
    result['norms']['actual_saved_Q_Linf_change_from_R3_exact']=str(linf)
    result['norms']['actual_saved_Q_Linf_change_from_R3_display']=float(linf)
    budget.end()
    result['active_stage']='one_original_exact_check'
    budget.begin(result['active_stage'],240)
    cost['independent_exact_checks']+=1
    need(cost['independent_exact_checks']==1,'One original exact check only')
    exact=jc.exact_check(problem['augmented'],theta,multipliers=None)
    cost['exact_checks_completed']+=1
    need(exact['comparison_count']==19959 and exact['trust_count']==16404 and exact['constraint_count']==36364,'Full unchanged original acceptance constraints')
    write_json(private/'EXACT_CHECK.private.json',exact)
    result['exact_check']={k:v for k,v in exact.items() if k!='negative_constraint_indices'}
    result['exact_check']['negative_constraint_count']=len(exact['negative_constraint_indices'])
    budget.end('passed' if exact['primal_pass'] else 'rejected')
    if not exact['primal_pass']:
        result['status']='ROBUST_ROUNDED_CANDIDATE_ORIGINAL_EXACT_GATE_REJECTED'
        result['blocker']='The unique complete RN-even candidate failed original exact comparison, trust or parent-radius gates. No Actor or value replay.'
        need(cost['Actor_calls']==cost['fresh_value_passes']==cost['fresh_value_updates']==0,'Exact rejection forbids Actor/DAG')
        return
    result['active_stage']='one_original_F64_Actor_and_66_law_validation'
    budget.begin(result['active_stage'],120)
    replay=replay_once(np,context['r3_root'],candidate,selected,p['centers'],private,cost)
    write_json(private/'COMPLETE_REPLAY_RESULT.private.json',replay)
    result['validation']={k:v for k,v in replay.items() if k!='world_summaries'}
    result['accepted']=replay['all_gates_pass']
    result['status']='ROBUST_CONSTRUCTED_F32_REPRESENTABLE_Q_ORIGINAL_F64_ACTOR_VALUE_GATES_PASSED' if result['accepted'] else 'ROBUST_ROUNDED_CANDIDATE_ORIGINAL_ACTOR_VALUE_GATES_REJECTED'
    if not result['accepted']:
        result['blocker']='An original Actor, path, fixed-output, all-state value or strict selected-root gate failed; the first candidate is retained without repair.'
    budget.end('accepted' if result['accepted'] else 'rejected')
