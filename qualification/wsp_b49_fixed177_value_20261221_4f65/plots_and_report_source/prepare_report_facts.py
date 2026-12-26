"""Extract reported scalars only; no model, native, training or value DP calls."""
from pathlib import Path
from fractions import Fraction
import hashlib,json,time

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
VALUE=BASE/'owner_inputs/b49_fixed177_value_preparation'

def sha(raw):return hashlib.sha256(raw).hexdigest()
PINS={}
def read(path,key):
    raw=path.read_bytes();PINS[key]={'path':str(path.relative_to(BASE)),'bytes':len(raw),'sha256':sha(raw)}
    return json.loads(raw)
def scalar(v):return v['float_for_display']
def write(name,value):
    (HERE/name).write_text(json.dumps(value,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

def main():
    start=time.process_time();wall=time.monotonic()
    matched=read(BASE/'b49_matched_execution_preparation/SCALAR_COMPARISON.json','matched_scalars')
    geometry=read(BASE/'b49_matched_execution_preparation/common_inputs_v2/EXACT_BOX_R4_REDUNDANCY.json','matched_geometry')
    historical=BASE/'b49_training/historical_sources/B49_OUTER_EXCLUSION_REPORT_ZH.md'
    historical_raw=historical.read_bytes()
    PINS['historical_B49_exclusion_report']={'path':str(historical.relative_to(BASE)),'bytes':len(historical_raw),'sha256':sha(historical_raw)}
    summary=read(VALUE/'execution_v1/worker/STRATIFIED_VALUE_SUMMARY.json','value_summary')
    parent=read(VALUE/'execution_v1/PARENT_RESULT.json','value_parent')
    worker=read(VALUE/'execution_v1/worker/RESULT.json','value_worker')
    review=read(BASE/'research_literature/b49_fixed177_protocol_review/INDEPENDENT_EXECUTION_REVIEW.json','value_independent_review')
    diag=read(VALUE/'four_case_diagnostic_v1/RESULT.json','four_case_diagnostic')
    diag_review=read(BASE/'pocket4_audit/b49_four_case_review/execution_v2/INDEPENDENT_REVIEW.json','four_case_independent_review')
    diag_failed=read(BASE/'pocket4_audit/b49_four_case_review/execution_v1/INDEPENDENT_REVIEW.json','four_case_independent_failed_v1')
    identity1=read(VALUE/'identity_v1/RESULT.json','identity_failed_v1')
    identity2=read(VALUE/'identity_v2/RESULT.json','identity_v2')
    identity_review=read(BASE/'pocket4_audit/b49_fixed177_identity_review/execution_v1/INDEPENDENT_REVIEW.json','identity_independent_review')
    pre=read(BASE/'research_literature/b49_fixed177_protocol_review/INDEPENDENT_REVIEW_V2.json','value_pre_review')
    control1=read(VALUE/'control_preflight_v1/RESULT.json','control_v1')
    control2=read(VALUE/'control_preflight_v2/RESULT.json','control_v2')
    if parent['scientific_completed'] is not True or not review['review_status'].startswith('PASS'):
        raise ValueError('value execution/review not complete')
    if not diag_review['review_status'].startswith('PASS'):
        raise ValueError('four-case diagnostic review not complete')
    rows=[]
    for group,entry in summary.items():
        for law,pairs in entry['laws'].items():
            for pair,item in pairs.items():
                rows.append({'group':group,'worlds':entry['worlds'],'states':entry['states'],'law':law,'pair':pair,
                    'root_mean':item['root_delta_mean_float_for_display'],'root_mean_exact':item['root_delta_mean_exact'],
                    'root_sign_counts':item['root_sign_counts'],'state_sign_counts':item['all_state_sign_counts'],
                    'worst_root_case':item['worst_root_case_id'],'worst_root_exact':item['worst_root_delta_exact'],
                    'worst_root_display':float(Fraction(item['worst_root_delta_exact'])),
                    'worst_state_location':item['worst_state_location'],'worst_state_exact':item['worst_state_delta_exact'],
                    'worst_state_display':float(Fraction(item['worst_state_delta_exact']))})
    cases=[]
    for case in diag['cases']:
        item={'case_id':case['case_id'],'state_index':case['state_index'],'is_root':case['is_root'],
            'baseline_action':case['forward']['baseline']['action'],'direct_action':case['forward']['direct']['action'],
            'bp_action':case['forward']['bp']['action'],'joint_nonnegative_actions':case['joint_nonnegative_reference_advantage_actions'],
            'linear_forms':{},'laws':{},'selected_scores':{}}
        for arm,v in case['forward'].items():
            item['selected_scores'][arm]={'belief':v['belief'],'logit':v['logit'],'WAIT':v['q'][1],
                'SUBMIT_0':v['q'][4],'SUBMIT_1':v['q'][5]}
        for law,v in case['value_explanation'].items():
            item['laws'][law]={'reference_posterior':v['stored_reference_posterior'],
                'baseline_value':scalar(v['baseline_value']),
                'choices':{arm:{k:(scalar(z) if isinstance(z,dict) else z) for k,z in q.items()}
                    for arm,q in v['choices'].items()}}
        for pair,v in case['weight_difference_explanation'].items():
            # Keep aggregate explanations, not private coordinates, hidden words or weight deltas.
            item['linear_forms'][pair]={k:scalar(v[k]) for k in ['exact_linear_difference',
                'stored_logit_difference','difference_of_stored_readout_rounding_errors']}
        cases.append(item)
    facts={'schema':'hepta.b49-fixed177.report-scalars.v1','matched':matched,'matched_geometry':geometry,
        'value_rows':rows,'action_changes':{g:x['action_changes'] for g,x in summary.items()},
        'value_counts':worker['counts'],'baseline_observer_counts':worker['baseline_observer_counts'],
        'value_costs':{'wait4_child_CPU_seconds':parent['terminal']['child_CPU_seconds'],
            'parent_CPU_seconds':parent['parent_CPU_seconds'],'parent_wall_seconds':parent['parent_wall_seconds'],
            'review_CPU_seconds':review['measured_reviewer_CPU_seconds'],
            'review_process_total_CPU_seconds':review['reviewer_process_total_CPU_seconds'],
            'review_wall_seconds':review['measured_reviewer_wall_seconds']},
        'value_review_counts':review['counts'],'review_preclaim_failure':review['preclaim_failure_retained'],
        'four_cases':cases,'diagnostic_counts':diag['counts'],
        'diagnostic_costs':{'author_CPU_seconds':diag['CPU_seconds'],'author_wall_seconds':diag['wall_seconds'],
            'reviewer_CPU_seconds':diag_review['independent_CPU_seconds'],
            'reviewer_wall_seconds':diag_review['independent_wall_seconds'],
            'failed_review_v1_CPU_seconds':diag_failed['independent_CPU_seconds'],
            'failed_review_v1_wall_seconds':diag_failed['independent_wall_seconds']},
        'preparation_costs':{'identity_v1_CPU_seconds':identity1['CPU_seconds'],
            'identity_v1_status':identity1['status'],'identity_v1_error':identity1['error'],
            'identity_v2_CPU_seconds':identity2['CPU_seconds'],'identity_v2_counts':identity2['counts'],
            'identity_review_CPU_seconds':identity_review['independent_cpu_seconds'],
            'control_v1_parent_CPU_seconds':control1['parent_CPU_seconds'],'control_v1_child_CPU_seconds':control1['fake_child_CPU_seconds'],
            'control_v2_parent_CPU_seconds':control2['parent_CPU_seconds'],'control_v2_child_CPU_seconds':control2['fake_child_CPU_seconds']},
        'source_pins':PINS,'scope':{'new_Actor_calls':0,'new_DP_calls':0,'new_model_parses':0,
            'new_candidates':0,'only_saved_scalar_extraction_and_fraction_display_conversion':True}}
    write('REPORT_FACTS.json',facts)
    example=next(c for c in cases if c['case_id']=='exposed128_ood_28')
    figure={'schema':'hepta.b49-fixed177.figure-data.v1',
        'proxy_loss':{a:matched['metrics'][a]['interval_squared_loss_float'] for a in ['baseline','direct','bp']},
        'protection_failed_states':{a:matched['metrics'][a]['protection_failure_states'] for a in ['baseline','direct','bp']},
        'all177':[x for x in rows if x['group']=='all_exposed_177'],
        'wait_example':example,'diagnostic_independently_reviewed':True,
        'source_pins':{k:PINS[k] for k in ['matched_scalars','value_summary','value_independent_review',
            'four_case_diagnostic','four_case_independent_review']},
        'all177_already_exposed':True,'no_deployment_admission':True}
    write('B49_VALUE_FIGURE_DATA.json',figure)
    write('FACT_EXTRACTION_RECEIPT.json',{'CPU_seconds':time.process_time()-start,'wall_seconds':time.monotonic()-wall,
        'saved_JSON_documents_read':len(PINS)-1,'saved_report_files_hashed':1,'new_Actor_calls':0,'new_DP_calls':0,'new_native_calls':0,
        'new_model_JSON_parses':0,'new_candidates':0,'operation':'report scalar extraction only'})
    print(json.dumps({'files':['REPORT_FACTS.json','B49_VALUE_FIGURE_DATA.json','FACT_EXTRACTION_RECEIPT.json'],
        'source_pins':len(PINS),'groups':len(summary),'diagnostic_review_status':diag_review['review_status']}))

if __name__=='__main__':main()
