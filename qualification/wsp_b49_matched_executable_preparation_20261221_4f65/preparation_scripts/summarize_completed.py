"""Read completed receipts only; no model, loss, solver or gradient evaluation."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json

R=Path(__file__).resolve().parents[1]
E=R/'execution_v1'
def read(p):return json.loads(p.read_bytes())
def pin(p):
    b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,v):
    with p.open('x') as f:json.dump(v,f,sort_keys=True,indent=2);f.write('\n')

def main():
    p=read(E/'PARENT_RESULT.json');v=read(E/'verify/RESULT.json')
    if not p['scientific_completed'] or not v['scientific_completed']:raise ValueError('not terminal')
    rows={}
    for name in ('baseline','direct','bp'):
        q=v['actual_quality'][name];loss=v['exact_stored_objectives'][name];g=v['geometry'][name]
        rows[name]={'correct2288':q['correct2288'],'correct_protected2271':q['correct_protected2271'],
            'correct_same50':q['correct_same50'],'correct_exposed17':q['correct_unconstrained_exposed17'],
            'protection_failure_states':len(q['protected_failure_positions']),
            'repairs':len(q['repairs_relative_to_current_baseline']),'regressions':len(q['regressions_relative_to_current_baseline']),
            'all7515_protection_pass':q['all7515_protected_comparisons_pass'],**loss,
            'full196_R_squared_exact':g['full196_to_R_squared'],'full196_R_squared_float':float(F(g['full196_to_R_squared'])),
            'parent_B49_Linf_exact':g['parent_B49_Linf'],'geometry_pass':g['pass'],
            'Q03_word_differences':len(q['Q03_difference_positions_from_current_baseline'])}
    arms={x:read(E/x/'RESULT.json') for x in ('direct','bp')};cost={}
    for s in p['stages']:
        name=s['stage'];ar=read(E/name/'RESULT.json')
        cost[name]={'complete':s['complete'],'child_reaped':s['child_reaped'],'exit_code':s['exit_code'],
            'full_child_CPU_seconds':s['child_user_CPU_seconds']+s['child_system_CPU_seconds'],
            'stage_wall_seconds':s['wall_seconds'],'worker_self_CPU_seconds':ar['CPU_seconds'],
            'worker_self_wall_seconds':ar['wall_seconds'],
            'numerical_arm_interval_CPU_seconds_including_terminal_or_trace_persistence':ar.get('numerical_arm_CPU_seconds'),
            'numerical_arm_interval_wall_seconds':ar.get('numerical_arm_wall_seconds'),'counts':ar['counts']}
    base=F(rows['baseline']['interval_squared_loss_exact']);direct=F(rows['direct']['interval_squared_loss_exact']);bp=F(rows['bp']['interval_squared_loss_exact'])
    total=sum(x['full_child_CPU_seconds'] for x in cost.values())
    summary={'schema':'b49.matched.interval.scalar-result.v1','status':'EXECUTION_COMPLETE_BOTH_PROTECTION_REJECTED',
        'scientific_key':p['key'],'protocol_sha256':p['protocol_sha256'],
        'preregistered_commit':'474d1741588c9faebf4e96bdcb40ab94a37d657b',
        'input_exposure':'all2288 historically exposed; remaining17 not OOS',
        'same_support_objective_fixed_Q_storage_rules':True,'metrics':rows,
        'loss_relative_reduction_from_baseline':{'direct':float(1-direct/base),'bp':float(1-bp/base)},
        'direct_loss_relative_reduction_from_bp':float(1-direct/bp),
        'direct_correct_count_minus_bp':rows['direct']['correct2288']-rows['bp']['correct2288'],
        'costs':cost,'solver':arms['direct']['solver_terminal'],
        'scientific_totals':{'solver_calls':1,'solver_iterations':arms['direct']['solver_terminal']['iterations'],
            'BP_steps':1000,'neural_backwards':1000,'BP_surrogate_forwards':1001,'BP_projection_norm_evaluations':2000,
            'stored_weight_candidates':2,'RN32_coordinate_queries':98,
            'coordinates_clipped':sum(arms[x]['geometry']['clipped_coordinates'] for x in arms),
            'exact_objective_row_dots':6813,'actual_4x48_head_GEMVs':6864,'actual_scalar_sigmoids':6864,
            'actual_argmax_calls':6864,'all_target_comparisons':22746,'protected_target_comparisons':22545,
            'body_Actor_DP_calls':0,'new_blind_or_Fresh6_reads':0},
        'parent_CPU_seconds':p['parent_CPU_seconds'],'sum_children_CPU_seconds':total,
        'parent_plus_children_CPU_seconds':p['parent_CPU_seconds']+total,
        'elapsed_to_parent_receipt_wall_seconds':p['elapsed_to_receipt_wall_seconds'],
        'parent_receipt_own_fsync_not_in_wall_interval':True,
        'preparation_install_review_publication_costs_not_in_execution_sum':True,
        'baseline_old_Q_word_differences':len(v['actual_quality']['baseline']['old_baseline_Q_byte_difference_positions']),
        'baseline_old_action_differences':len(v['actual_quality']['baseline']['old_baseline_action_difference_positions']),
        'no_live_modification':True,'no_NDU_OOS_or_live_promotion':True,'exact_solver_optimality_claimed':False,
        'private_terminal_pins':{'parent':pin(E/'PARENT_RESULT.json'),'verify':pin(E/'verify/RESULT.json'),
            'direct_candidate':pin(E/'direct/QUARANTINED_CANDIDATE.safetensors'),
            'bp_candidate':pin(E/'bp/QUARANTINED_CANDIDATE.safetensors')},
        'summary_generation_new_model_solver_training_calls':0}
    save(R/'SCALAR_COMPARISON.json',summary)
    files=[{'path':str(x.relative_to(E)),**pin(x)} for x in sorted(E.rglob('*')) if x.is_file()]
    save(R/'EXECUTION_ARTIFACT_MANIFEST.json',{'files':files,'file_count':len(files),
        'total_bytes':sum(x['bytes'] for x in files),'scientific_key':p['key'],'no_scientific_rerun':True})
    print(json.dumps({'summary':pin(R/'SCALAR_COMPARISON.json'),'execution_files':len(files),
        'execution_bytes':sum(x['bytes'] for x in files),'loss_reductions':summary['loss_relative_reduction_from_baseline'],
        'direct_loss_reduction_vs_BP':summary['direct_loss_relative_reduction_from_bp'],
        'total_run_CPU_seconds':summary['parent_plus_children_CPU_seconds']},sort_keys=True))

if __name__=='__main__':main()
