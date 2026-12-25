"""Single LP -> exact F64 candidate gate -> one original Actor/DAG sweep."""
from event_io import need,read_json,write_json
from validation_support import numeric_profile,norm_report

def execute(context,public,private,budget,result,cost):
    from fixed_belief_linf_lp import compile_lp,solve_once
    from freeze_absolute_Q import freeze_absolute_Q
    from replay_value_candidate import replay_once
    np=context['np'];scipy=context['scipy'];jc=context['jc'];p=context['problem'];base=context['base'];theta0=context['theta0'];selected=context['selected']
    result['active_stage']='fixed_Belief_absolute_Q_LP_compilation';budget.begin(result['active_stage'],60)
    problem=compile_lp(np,jc,p,theta0,selected,cost)
    write_json(private/'LP_COMPILATION.private.json',problem['info']);result['compilation']=problem['info'];budget.end()
    result['active_stage']='unique_HiGHS_dual_simplex';budget.begin(result['active_stage'],60)
    q,report=solve_once(np,problem,private,cost);result['LP']=report;budget.end(report['status'])
    need(numeric_profile(np,scipy)==read_json(public/'NUMERIC_PROFILE_FROZEN.json'),'Runtime unchanged after LP')
    if q is None:
        result['status']='SINGLE_LP_RETURN_REJECTED_NO_CANDIDATE'
        result['blocker']='The one LP return failed status/numerical gates; not an exact infeasibility proof.'
        return
    result['active_stage']='single_candidate_freeze_and_original_exact_gate';budget.begin(result['active_stage'],90)
    candidate,theta,freeze=freeze_absolute_Q(np,jc,base,q,private,cost);result['candidate_freeze']=freeze
    result['norms']=norm_report(jc,theta,p,base,context['r3_result'])
    linf=max(abs(jc.frac(a)-jc.frac(b)) for a,b in zip(theta[:147],theta0[:147]))
    result['norms']['actual_saved_Q_Linf_change_from_R3_exact']=str(linf)
    result['norms']['actual_saved_Q_Linf_change_from_R3_display']=float(linf)
    cost['independent_exact_checks']+=1
    exact=jc.exact_check(problem['augmented'],theta,multipliers=None)
    need(exact['comparison_count']==19959 and exact['trust_count']==16404 and exact['constraint_count']==36364,'Full original plus selected exact constraints')
    write_json(private/'EXACT_CHECK.private.json',exact)
    result['exact_check']={k:v for k,v in exact.items() if k!='negative_constraint_indices'}
    result['exact_check']['negative_constraint_count']=len(exact['negative_constraint_indices'])
    budget.end('passed' if exact['primal_pass'] else 'rejected')
    if not exact['primal_pass']:
        result['status']='LP_F64_CANDIDATE_ORIGINAL_EXACT_GATE_REJECTED'
        result['blocker']='The unique saved candidate failed original exact comparison/trust/radius4 gates; Actor not run.'
        return
    result['active_stage']='one_original_Actor_and_66_law_validation';budget.begin(result['active_stage'],90)
    replay=replay_once(np,context['r3_root'],candidate,selected,p['centers'],private,cost)
    write_json(private/'COMPLETE_REPLAY_RESULT.private.json',replay)
    result['validation']={k:v for k,v in replay.items() if k!='world_summaries'}
    result['accepted']=replay['all_gates_pass']
    result['status']='Q147_ONLY_REFERENCE_VALUE_IMPROVEMENT_VERIFIED_ON_FIXED_DESIGN' if result['accepted'] else 'LP_CANDIDATE_ORIGINAL_ACTOR_VALUE_GATE_REJECTED'
    if not result['accepted']:result['blocker']='An original Actor/path/fixed-output/all-state value gate failed; full rejection retained.'
    budget.end('accepted' if result['accepted'] else 'rejected')
