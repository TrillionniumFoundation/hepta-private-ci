"""Join existing hard scores, lower returns, fees and pair metrics.

Only saved byte comparisons, Fraction fee arithmetic and saved scalar
subtractions are used. No codec, model, CE/log/exp, cubic, VJP or training runs.
"""
from fractions import Fraction as F
import hashlib
import json
from reader_io import require, decode, exact, pin
from saved_tools import get, fields, at, public, same, words, fword, rational
from graphs_saved import PHASES

def data(arm,name):return decode(arm.evidence.archive.member(name,32<<20))

def digest_json(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()).hexdigest()

def endpoint(arm,position):
    label='modal.complete_endpoint_return_before_checks' if arm.arm=='joint' else 'mm4.direct.complete_endpoint_return_before_checks'
    e=arm.labels[label][position];_,view=arm.evidence.graph(e)
    try:
        scores=[];rows=[]
        for i in range(2):
            s=get(view,'scores',i,'scores');scores.append(s)
            bundles=[{'key':list(key),'joint_exact':str(item['joint']),'joint':float(item['joint']),
                      'per_modality_exact':[str(v) for v in item['per_modality']],
                      'per_modality':[float(v) for v in item['per_modality']]} for key,item in s.items()]
            if arm.arm=='joint':
                rows.append({'row_identity':get(view,'rows',i,'identity'),
                    'packet_identity':get(view,'rows',i,'packet','identity'),
                    'routing_policy':get(view,'rows',i,'policy_return','policy').tolist(),
                    'recursive_NDU':get(view,'objectives',i,'recursive_ndu'),
                    'external_CE':get(view,'objectives',i,'machine_raw_log_external_ce'),
                    'static_values':list(get(view,'objectives',i,'static_values')),
                    'action_values':get(view,'objectives',i,'action_values').tolist(),
                    'hard_bundles':bundles,
                    'whole_box_checks_passed':[x['passed'] for x in get(view,'objectives',i,'whole_box_checks')]})
            else:rows.append({'row_identity':get(view,'scores',i,'row_identity'),'bundles':bundles})
        if arm.arm=='joint':
            g=get(view,'global')
            result={'recursive_NDU':g['recursive_NDU'],'external_CE':g['external_CE'],
                'constant_static_values':[x['value'] for x in g['static_comparators']],
                'best_static_development_diagnostic':g['best_static_development_diagnostic'],
                'NDU_minus_best_static':g['NDU_minus_best_static'],'CE_minus_best_static':g['CE_minus_best_static'],
                'rows':rows,'hard_SSE_numeric_and_actual_edit_distance_text':True,
                'strongest_static_is_posthoc_development_diagnostic_not_router':True,
                'generation_identity':get(view,'generation_close','identity'),
                'target_law_identity':get(view,'release','returned','target_law_identity')}
        else:
            statics=get(view,'static_comparators');best=max(range(16),key=lambda k:(statics[k]['value'],-k))
            result={'constant_static_values':[x['value'] for x in statics],
                'fixed_static15_value':statics[15]['value'],'best_static_development_diagnostic':best,
                'best_static_value':statics[best]['value'],'best_static_not_used_as_training_objective':True,
                'generation_identity':get(view,'generation_close','identity'),'fee_identities':list(get(view,'fee_identities')),
                'target_law_identity':get(view,'target_cache_return','target_law_identity'),'rows':rows}
        output_ids={}
        for i,row_scores in enumerate(scores):
            for key in row_scores:output_ids[i,key]=get(view,'rows',i,'frames',key,'output','identity')
        return result,scores,output_ids,e
    finally:view.close()

def verify_fee_words(arm,control_source,result,observe):
    price=arm.selected('paired.original_fixed_price.return')
    fees=tuple(arm.selected('paired.original_row%d_fees.return'%i) for i in range(2))
    policy=price['value'];price_nominal=F(1,2000)
    require(policy['schema']=='ndu.modal4.fixed-fee-policy.v1' and policy['price_nominal']=='1/2000'
            and policy['static_base_units']==6 and policy['dynamic_base_units']==7
            and policy['emit_units']==9 and policy['refine_units']==18 and policy['new_whole_modal_units']==(1,1,1,1)
            and policy['new_critic_units']==1 and policy['setup']=='1/1024' and policy['copy_price']=='1/16777216'
            and policy['hardware_time_calibrated'] is False and policy['old_preference_map_or_prices_changed'] is False,
            'original fixed normative fee contract, no data-dependent price')
    old_fee=control_source.member('frozen_source/dependencies/base/bindings/ORIGINAL_T_FEE_CONTRACT.txt',32<<20)
    require(pin(old_fee)['sha256']==policy['old_fee_source_sha256'] and digest_json(policy)==price['identity'],
            'original fee source and exact policy content identity')
    require(str(price['emit'])==policy['emit_actual_fraction'] and str(price['refine'])==policy['refine_actual_fraction']
            and str(price['extra'])==policy['extra_root_exact'],'actual old F64 fee words kept as exact fractions')
    visible=[]
    for i,actual in enumerate(fees):
        memories=arm.selected('paired.complete_original_input_return',path=('public','packets',i,'memories'))
        require(len(memories)==4,'four retained original observed Memory objects')
        count=sum(len(m['values'])-len(m['missing']) for m in memories);visible.append(count)
        common=F(1,1024)+F(count,1<<24)+price['extra']
        expected={'static_total':tuple(6*price_nominal+price['emit']+common+
                    sum((price_nominal for m in range(4) if mask&(1<<m)),F()) for mask in range(16)),
                  'terminal':(price['emit']+price_nominal,)*4,'current':(price['refine'],)*4,
                  'dynamic_root':7*price_nominal+common+4*price_nominal,'critic':price_nominal,
                  'resource_policy_sha256':price['identity'],'old_fee_record_sha256':policy['old_fee_source_sha256'],
                  'hardware_time_calibrated':False}
        require(exact(public(actual),public(expected)),'all exact original per-node fee placement and row visibility')
        observe({'kind':'same_original_fee_bookkeeping','row':i,'visible_count':count,'fees':public(actual)})
    require(exact(public(fees),result['fee_contracts']) and exact(data(arm,'FIXED_FEES.json')['fees'],public(fees)),
            'full actual result fee contracts bind retained Fraction returns')
    return {'visible_counts':visible,'policy':public(price),'fees':public(fees),
            'current_fee_outside_native_cubic':True,'no_new_utility_evaluation':True}

def verify_relations(arm,control_source,arrays,observe):
    result=data(arm,'RESULT.json')
    typed=arm.selected('paired.complete_arm_result_before_final_gates')
    require(exact(result,public(typed)),'complete arm RESULT comes from full saved typed return')
    require(result['passed'] is True and result['arm']==arm.arm and result['run_identity']==arm.evidence.run_identity,
            'actual successful same-arm result identity')
    scope=result['scope']
    require(scope['same_fixed_step']=='1/16' and scope['old23_kernel_and_encoder_updates']==0
            and scope['new_foundation_encoder_calls']==0 and scope['N7_or_future_holdout_access'] is False
            and scope['new_private_target_source_reads']==0 and scope['original_export_body_reads']==3
            and scope['automatic_adoption'] is False and scope['negative_results_retained'] is True
            and scope['execution_pass_is_not_gain_or_adoption'] is True
            and scope['all640_payloads_not_called_pre_target_or_unseen'] is True,
            'original exposed-development scope and genuine negative observations retained')
    require(exact(data(arm,'BEFORE_WORDS.json'),result['before_words'])
            and exact(public(arm.selected('paired.same_original_before_words.return')),result['before_words']),
            'full complete BEFORE word descriptors')
    for which,stem in (('before','NEW11_BEFORE'),('after','NEW11_AFTER')):
        require(exact(result['checkpoints'][which],public(arrays[which])),'result checkpoint original binding')
        require(result[which+'_owner']==arrays[which]['actuator_identity']
                and result[which+'_control']==arrays[which]['critic_identity'],'all original owner/control identities')
    original_endpoints=[];all_scores=[];all_outputs=[]
    for position,name in enumerate(('BEFORE','AFTER')):
        summary,scores,outputs,entry=endpoint(arm,position)
        require(exact(data(arm,'HARD_'+name+'.json'),public(summary))
                and exact(result['hard_'+name.lower()],public(summary)),'all hard summary numbers are original complete endpoint returns')
        reference=result['hard_complete_return_references'][position]
        require(exact(reference['entry'],entry) and reference['all_return_bytes_already_durable'] is True
                and exact(reference['validation'],arm.validations[entry['sequence']]),'complete original outer-return graph reference')
        original_endpoints.append(summary);all_scores.append(scores);all_outputs.append(outputs)
        phase=PHASES[arm.arm][position]
        items=[{'row':i,'mask':mask,'mode':mode,**pin(arm.payloads[(phase,i,('static',mask),mode)])}
               for i in range(2) for mask in range(16) for mode in range(4)]
        require(exact(data(arm,name+'_STATIC_PAYLOADS.json'),items),'all128 static payload originals in this phase')
        observe({'kind':'complete_saved_hard_endpoint_summary','entry':entry,'original_summary':public(summary),
                 'hard_reward_or_CE_evaluations':0})
    changes=[];old,new=PHASES[arm.arm]
    for key,before in arm.payloads.items():
        phase,row,bundle,mode=key
        if phase!=old:continue
        after=arm.payloads[new,row,bundle,mode]
        if bundle==('static',0):require(before==after,'all8 unchanged frozen-base static0 payload bytes')
        changes.append({'row':row,'key':list(bundle),'mode':mode,'changed':before!=after,
            'before_bytes':len(before),'after_bytes':len(after),'before_sha256':pin(before)['sha256'],'after_sha256':pin(after)['sha256']})
    comparison=data(arm,'ALL_HARD_PAYLOAD_COMPARISONS.json')
    require(exact(comparison['pairs'],changes) and comparison['total_pairs']==len(changes)
            and comparison['changed_payloads']==sum(int(x['changed']) for x in changes)
            and comparison['all_eight_static0_payloads_unchanged'] is True
            and exact(public(arm.selected('paired.complete_hard_payload_comparison')),comparison)
            and exact(comparison,result['payload_comparison']),'whole320 before/after pair relations from640 actual payload bytes')
    for position,name in enumerate(('BEFORE','AFTER')):
        lower=data(arm,'LOWER_'+name+'.json');saved=arm.selected('paired.complete_terminal_hard_comparison',position)
        require(exact(public(saved),lower['pointwise_hard_comparison'])
                and lower['terminal_definition_identity']==result['terminal_definition_identity']
                and same(lower['value'],result[name.lower()+'_lower']),'saved lower scalar and full pointwise comparisons')
        phase=arm.arm+('_lower_update' if position==0 else '_lower_after')
        providers=[x for x in arm.providers if x['entry']['phase']==phase]
        checks=saved['checks'];require(len(providers)==len(checks)==(18 if arm.arm=='joint' else 2),'all actual provider values, no omitted terms')
        for c,p in zip(checks,providers):
            row,key=c['row'],c['key'];hard=all_scores[position][row][key];pv=p['value']
            require(same(c['hard'],hard['joint']) and same(c['modal_hard'],hard['per_modality'])
                    and same(c['lower'],pv['value']) and same(c['modal_lower'],pv['qualities'])
                    and pv['output_identity']==all_outputs[position][row,key]
                    and pv['terminal_definition_identity']==result['terminal_definition_identity']
                    and c['ordinary_derivative']==pv['ordinary_derivative'] is True,
                    'same actual output/target definition for each saved lower and hard reward')
            require(c['lower']<=c['hard'] and all(a<=b for a,b in zip(c['modal_lower'],c['modal_hard']))
                    and c['same_output'] is True and c['terminal_lower_observed'] is True
                    and c['each_modal_lower_observed'] is True,'saved exact pointwise lower inequalities, no codec recomputation')
        observe({'kind':'all_saved_terminal_hard_relations','position':position,'original':public(saved)})
    if arm.arm=='joint':
        steps=[v for _,v in sorted(arm.native.scalar_steps.items())]
        require(len(steps)==32,'8 hardBefore+8 lowerBefore+8 hardAfter+8 lowerAfter actual scalar contexts')
        for offset in (0,16):
            for i in range(8):
                for field in ('coefficients','weights','increments'):
                    require(same(steps[offset+i][field],steps[offset+8+i][field])
                            and same(steps[i][field],steps[16+i][field]),'actual same-law and same-utility words hard/lower/before/after')
        for position in range(2):
            p=arm.selected('paired.complete_hard_lower_preference_comparison',position)
            require(len(p['checks'])==8 and p['same_actual_preference_and_law_words'] is True
                    and p['all_original_common_box_gates_passed'] is True,'original hard diagnostic box flags preserved')
            for i,c in enumerate(p['checks']):
                for field in ('coefficients','weights','increments'):
                    wanted=tuple(fword(x) for x in steps[position*16+i][field])
                    require(same(c['fields'][field]['hard'],wanted) and same(c['fields'][field]['lower'],wanted),
                            'each original scalar word in saved preference report')
        preference=arm.selected('hard_lower.actual_preference_and_event_word_comparison')
        require(preference['same'] is True and same(preference['before'],preference['after']),
                'actual before-after coefficient/law/current-fee guard')
    fee_report=verify_fee_words(arm,control_source,result,observe)
    cache=arm.selected('paired.complete_target_cache_record')
    require(exact(public(cache),result['target_cache']) and cache['failed'] is False and cache['returned_reuses']==2
            and cache['full_export_reads']==3 and cache['new_private_descriptor_or_payload_source_reads']==0
            and cache['new_target_codec_decodes']==0 and cache['previous_exposure_not_erased'] is True
            and cache['new_holdout_or_blind_training_claim'] is False,'complete immutable exposed-target consumption record')
    require(same(result['lower_gain'],result['after_lower']-result['before_lower'])
            and result['lower_improved']==(result['lower_gain']>0),'saved lower difference without objective replay')
    before,after=original_endpoints
    expected_metrics=({'hard_recursive_NDU_gain':after['recursive_NDU']-before['recursive_NDU'],
        'hard_external_CE_gain':after['external_CE']-before['external_CE'],'after_fixed_static15':after['constant_static_values'][15]}
        if arm.arm=='joint' else {'hard_fixed_static15_CE_gain':after['fixed_static15_value']-before['fixed_static15_value'],
        'after_fixed_static15':after['fixed_static15_value']})
    require(exact(expected_metrics,result['hard_metrics']),'all actual metric deltas, including negative ones')
    definition=data(arm,'TERMINAL_DEFINITION.json')
    observe({'kind':'complete_saved_arm_metric_relations','result':result,'fees':fee_report,
             'terminal_definition':definition,'new_scientific_evaluations':0})
    return {'result':result,'fees':fee_report,'definition':definition,'hard_endpoints':original_endpoints}

def verify_pair(joint,direct,j_arrays,d_arrays,j_rel,d_rel,control,observe):
    j,d=j_rel['result'],d_rel['result']
    for field in ('run_identity','source_manifest_sha256','before_words','before_owner','before_control',
                  'terminal_definition_identity','cohort_identity','fee_contracts'):
        require(exact(j[field],d[field]),'independent same BEFORE/utility/cohort field '+field)
    require(exact(j_rel['definition'],d_rel['definition']),'same complete lower target definition')
    require(j['target_cache']['target_law_identity']==d['target_cache']['target_law_identity'],'same original target law')
    for name in j_arrays['original']:require(same(j_arrays['original'][name],d_arrays['original'][name]),'same58 original word arrays in both arms')
    for name in j_arrays['new']['NEW11_BEFORE']:require(same(j_arrays['new']['NEW11_BEFORE'][name],d_arrays['new']['NEW11_BEFORE'][name]),'same11 actual BEFORE arrays')
    for row in range(2):
        for mask in range(16):
            for mode in range(4):
                require(joint.payloads[PHASES['joint'][0],row,('static',mask),mode]
                        ==direct.payloads[PHASES['direct'][0],row,('static',mask),mode],
                        'all128 actual BEFORE payload byte strings match, not only producer SHA summaries')
    require(same(j['hard_before']['constant_static_values'][15],d['hard_before']['fixed_static15_value']),
            'same saved BEFORE fixed static15 CE word')
    pair=decode(control.member('PAIR_COMPARISON.json',32<<20))
    require(exact(pair,decode(control.member('PAIR_COMPARISON.before_check.json',32<<20)))
            and all(type(x) is bool and x for x in pair['checks'].values()),'complete retained original pair gates')
    for arm,value in (('joint',j),('direct',d)):
        require(exact(pair[arm+'_hard_before'],value['hard_before']) and exact(pair[arm+'_hard_after'],value['hard_after'])
                and exact(pair[arm+'_lower_before_after'],[value['before_lower'],value['after_lower']]),'pair report uses complete arm originals')
    comparisons={'joint_recursive_minus_Direct_static15':j['hard_after']['recursive_NDU']-d['hard_after']['fixed_static15_value'],
        'same_external_CE_joint_minus_Direct_static15':j['hard_after']['external_CE']-d['hard_after']['fixed_static15_value'],
        'same_static15_joint_minus_Direct_static15':j['hard_after']['constant_static_values'][15]-d['hard_after']['fixed_static15_value']}
    for name,value in comparisons.items():require(same(pair[name],value),'saved pair metric arithmetic '+name)
    require(pair['heldout_or_generalization_claim'] is False and pair['previously_exposed_development_only'] is True
            and pair['no_after_model_selection_or_automatic_adoption'] is True
            and pair['all_negative_hard_results_are_valid_observations'] is True,'pair result scope retained')
    observe({'kind':'complete_independent_matched_pair','original':pair,'saved_differences':comparisons})
    return pair
