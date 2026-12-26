"""Summarize immutable experiments; zero model/optimizer calls."""
from pathlib import Path
from fractions import Fraction
from datetime import datetime, timezone
import json
import csv
import time
import hashlib
import sys


def read(path):return json.loads(path.read_text())
def fraction(x):return Fraction(int(x['numerator']),int(x['denominator']))
def mean(xs):return sum(xs)/len(xs)


def main():
    started=time.process_time();wall=time.perf_counter()
    root=Path(sys.argv[1]);out=Path(__file__).resolve().parent
    pgd=root/'diagnosis_matched_numpy_run_v1';cost=root/'diagnosis_matched_numpy_direct_cost_run_v1'
    old=root/'diagnosis_matched_cloud_v2/collected/extracted/science'
    protocol=read(root/'diagnosis_matched_numpy_v1/PROTOCOL.json')
    quality=read(pgd/'CACHED_QUALITY.json')
    full=read(pgd/'RESULT.json');new_direct=read(cost/'RESULT.json')
    rows=[];fits=[];fit_cases=[]
    for pin in protocol['cases']:
        case=pin['case'];fit_case=read(pgd/case/'FIT_RESULT.json');fit_cases.append(fit_case)
        for domain in ['full','row']:
            name=domain+'_NumPy_PGD';a=fit_case['candidates'][name];fits.append(a)
            b=read(old/case/(domain+'_direct.json'))
            c=read(old/case/(domain+'_Adam.json'))
            d=read(cost/case/(domain+'_direct_recompute.json'))
            choice=quality['choices'][case][name]
            final_test=quality['evaluation'][case]['exposed_test_repeat']['metrics'][name]
            source_test=quality['evaluation'][case]['exposed_test_repeat']['metrics']['source']
            test_gain=100*(fraction(final_test['validation_selected']['balanced_accuracy_exact'])-fraction(source_test['balanced_accuracy_exact']))
            stored_equal=a['serialization']['effective_norm2_exact']==d['serialization']['effective_norm2_exact']
            rows.append({'case':case,'domain':domain,'R':pin['radius']['radius'],
                         'direct_v2_J':float(fraction(b['continuous_J_exact'])),
                         'weak_Adam_v2_J':float(fraction(c['continuous_J_exact'])),
                         'NumPy_PGD_J':float(fraction(a['continuous_J_exact'])),
                         'same_hardware_direct_J':float(fraction(d['continuous_J_exact'])),
                         'direct_v2_gap':float(fraction(b['continuous_gap_exact'])),
                         'weak_Adam_v2_gap':float(fraction(c['continuous_gap_exact'])),
                         'NumPy_PGD_gap':float(fraction(a['continuous_gap_exact'])),
                         'same_hardware_direct_gap':float(fraction(d['continuous_gap_exact'])),
                         'all_four_tensor_bytes_equal':a['full_model_tensor_byte_gate']['all_four_tensor_bytes_equal_to_same_domain_direct'] and d['same_all_four_tensor_bytes_as_new_PGD'],
                         'stored_norms_exactly_equal_this_instance':stored_equal,
                         'selected':choice['selected'],
                         'validation_BA_gain_pp':100*float(fraction(choice['BA_gain_exact'])),
                         'selected_exposed_test_BA_gain_pp':float(test_gain),
                         'selected_test_old_correct_lost':final_test['validation_selected']['source_correct_lost'],
                         'selected_test_new_correct':final_test['validation_selected']['source_wrong_gained'],
                         'PGD_updates':a['fit']['actual_updates'],
                         'PGD_postprojection_byte_changes':a['fit']['post_projection_byte_change_count'],
                         'PGD_fit_CPU':a['fit']['CPU_seconds'],'PGD_callback_CPU':a['fit']['progress_callback_CPU_seconds_included'],
                         'PGD_gradient_CPU':a['fit']['explicit_gradient_update_CPU_seconds_included'],
                         'PGD_projection_CPU':a['fit']['projection_CPU_seconds_included'],
                         'direct_solver_CPU':d['fit']['CPU_seconds'],'direct_solver_wall':d['fit']['wall_seconds'],
                         'PGD_positive_loss_changes':a['fit']['positive_F64_loss_increase_count'],
                         'PGD_maximum_positive_loss_change':a['fit']['maximum_positive_F64_loss_increase']})
    with (out/'QUALITY_AND_COST.csv').open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    pgd_total=read(pgd/'RUN_RECEIPT.json');direct_total=read(cost/'RUN_RECEIPT.json')
    pc={'process_CPU_seconds':pgd_total['CPU_seconds'],'process_wall_seconds':pgd_total['wall_seconds'],
        'synthetic_qualification_CPU':full['qualification']['CPU_seconds'],
        'common_inputs_and_exact_statistics_CPU':full['input_bridges']['CPU_seconds'],
        'exact_statistics_subset_CPU':sum(x['statistics_CPU_seconds'] for x in full['input_bridges']['cases']),
        'retained_direct_bound_verification_CPU':sum(v['new_verification_CPU_seconds'] for case in fit_cases for v in case['retained_direct'].values()),
        'fit_CPU':sum(x['PGD_fit_CPU'] for x in rows),
        'explicit_gradient_update_CPU_subset':sum(x['PGD_gradient_CPU'] for x in rows),
        'exact_projection_CPU_subset':sum(x['PGD_projection_CPU'] for x in rows),
        'durable_callback_CPU_subset':sum(x['PGD_callback_CPU'] for x in rows),
        'final_verification_CPU':sum(x['exact_verification']['CPU_seconds'] for x in fits),
        'save_reload_CPU':sum(x['artifact_save_CPU_seconds'] for x in fits),
        'cached_quality_audit_CPU':full['cached_quality_CPU_seconds']}
    pc['fit_other_CPU_subset']=pc['fit_CPU']-pc['explicit_gradient_update_CPU_subset']-pc['exact_projection_CPU_subset']-pc['durable_callback_CPU_subset']
    pc['process_other_CPU']=pc['process_CPU_seconds']-sum(pc[k] for k in ['synthetic_qualification_CPU','common_inputs_and_exact_statistics_CPU','retained_direct_bound_verification_CPU','fit_CPU','final_verification_CPU','save_reload_CPU','cached_quality_audit_CPU'])
    dc={'process_CPU_seconds':direct_total['CPU_seconds'],'process_wall_seconds':direct_total['wall_seconds'],
        'common_inputs_and_exact_statistics_CPU':new_direct['input_bridge']['CPU_seconds'],
        'exact_statistics_subset_CPU':sum(x['statistics_CPU_seconds'] for x in new_direct['input_bridge']['cases']),
        'solver_CPU':new_direct['same_hardware_solver_CPU_seconds'],'solver_wall':new_direct['same_hardware_solver_wall_seconds'],
        'final_verification_CPU':new_direct['verification_CPU_seconds'],'save_reload_CPU':new_direct['save_reload_CPU_seconds'],
        'new_synthetic_qualification_updates':0,'new_validation_or_test_arrays_read':0}
    dc['process_other_CPU']=dc['process_CPU_seconds']-sum(dc[k] for k in ['common_inputs_and_exact_statistics_CPU','solver_CPU','final_verification_CPU','save_reload_CPU'])
    families={}
    for domain in ['full','row']:
        rr=[x for x in rows if x['domain']==domain]
        families[domain]={'selected_final':sum(x['selected']=='final' for x in rr),'cases':3,
                          'mean_validation_BA_gain_pp':mean([x['validation_BA_gain_pp'] for x in rr]),
                          'mean_selected_exposed_test_BA_gain_pp':mean([x['selected_exposed_test_BA_gain_pp'] for x in rr]),
                          'source_correct_lost':sum(x['selected_test_old_correct_lost'] for x in rr),
                          'source_wrong_gained':sum(x['selected_test_new_correct'] for x in rr)}
    summary={'at_utc':datetime.now(timezone.utc).isoformat(),'rows':rows,'families':families,
             'all_6_full_tensor_bytes_equal':all(x['all_four_tensor_bytes_equal'] for x in rows),
             'all_6_stored_norms_equal_in_this_instance':all(x['stored_norms_exactly_equal_this_instance'] for x in rows),
             'general_norm_contract_is_bounded_envelope_not_exact_equality':True,
             'new_real_explicit_gradient_updates':6144,'postprojection_byte_changes':sum(x['PGD_postprojection_byte_changes'] for x in rows),
             'new_direct_cost_solves':6,'new_model_forward_calls':0,'original_Torch_PGD_updates':0,
             'original_preparation_synthetic_NumPy_updates':128,'new_revision_synthetic_NumPy_updates':128,
             'PGD_timing':pc,'same_environment_direct_timing':dc,
             'direct_zero_CPU_readings':[{'case':x['case'],'domain':x['domain'],'wall_seconds':x['direct_solver_wall']} for x in rows if x['direct_solver_CPU']==0],
             'zero_CPU_caveat':'Zero per-arm process-time readings are timer/accounting observations, not zero work; retain nonzero wall measurements, aggregate once, do not rerun or infer per-arm speed ratios.',
             'positive_F64_loss_changes':sum(x['PGD_positive_loss_changes'] for x in rows),
             'maximum_positive_F64_loss_change':max(x['PGD_maximum_positive_loss_change'] for x in rows),
             'comparison_scope':'Same fixed-feature quadratic and parameter domain; PGD is explicit-gradient training, original weak Adam is historical. F32 quality reused under exact all-tensor identity and original Colab evaluation semantics. Existing tests already exposed.',
             'analysis_new_model_calls':0,'analysis_new_optimizer_updates':0,
             'analysis_CPU_seconds':time.process_time()-started,'analysis_wall_seconds':time.perf_counter()-wall}
    (out/'SUMMARY.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'all_bytes_equal':summary['all_6_full_tensor_bytes_equal'],'families':families,'PGD_timing':pc,'direct_timing':dc,'max_loss_increase':summary['maximum_positive_F64_loss_change']}))


if __name__=='__main__':main()
