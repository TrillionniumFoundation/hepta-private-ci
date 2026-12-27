"""Read original saved outputs only; no candidate import, model, codec, score,
target access, exp/log, native call, or parameter update occurs in this review."""
from pathlib import Path
from fractions import Fraction as F
import hashlib, json, math
P=Path(__file__).resolve().parent
checks=[]
def ck(name, ok):
    checks.append({'name':name,'passed':bool(ok)})
    if not ok: raise AssertionError(name)
def read(n): return json.loads((P/n).read_text())
def pin(n):
    b=(P/n).read_bytes()
    return {'path':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def q(v): return F(int(v['numerator_decimal']),int(v['denominator_decimal']))
def qr(v): return {'numerator_decimal':str(v.numerator),'denominator_decimal':str(v.denominator)}
def run():
    r=read('RESULT.original.json');g=read('originals/science/GENERATION_CLOSED.json')
    t=read('originals/science/TARGET_RELEASE_RECEIPT.json');p=read('originals/PROCESS.json')
    outer=read('originals/OUTER_RESULT.json');rb=read('originals/READBACK.json')
    ck('original_RESULT',pin('RESULT.original.json')=={'path':'RESULT.original.json','bytes':106034,'sha256':'14a2fdf22e3fbefb903633cefedb5df2ce763190a457d40d76d145aa53b5a736'})
    ck('science_passed',r['status']=='PASSED')
    ck('source_commit',r['actual_source_commit']==p['actual_source_commit']=='1e5f5ab2039fd42b43124a0441edeb4f876d7b7d')
    ck('source_manifest',r['source_manifest_sha256']==p['source_manifest_sha256']=='bf6ee97c714432e53f594b57b787700d039ca52fd6b4f9ded7c695340c3bd254')
    ck('normal_identity',r['normal_job']==p['normal_job']=='1a2b51f09fe-d253-378a0')
    ck('process_success',p['exit_code']==0 and not p['timed_out'] and p['primary_error'] is None and p['finalization_errors']==[])
    ck('outer_success',outer['passed'] and outer['error'] is None and outer['finalization_errors']==[] and outer['readback']==rb)
    ck('outer_RESULT_binding',rb['RESULT']=={k:v for k,v in pin('RESULT.original.json').items() if k!='path'})
    gp={k:v for k,v in pin('originals/science/GENERATION_CLOSED.json').items() if k!='path'}
    ck('generation_before_target_binding',r['generation_closed']==t['generation_closed']==gp)
    ck('generation_complete',all(g[k] is True for k in ['complete','all_complete_typed_captures_read','group_acknowledged_complete','storage_closed_before_readback']))
    ck('generation_typed_readback_cardinality',g['full_capture_arrays_verified']==622 and g['full_capture_byte_objects_verified']==686)
    ck('target_release_counts',g['target_bodies_opened']==0 and t['complete'] and t['original_target_descriptor_reads']==16 and t['original_target_payload_reads']==64 and t['actual_decode_calls']==64)
    ck('target_all_rows',[x['ordinal'] for x in t['rows']]==list(range(16)) and all(len(x['target_payloads'])==4 for x in t['rows']))
    for k in ['actual_actor_calls','actual_c0_calls','actual_innovation_calls','actual_physical_ticks','new_foundation_forwards','parameter_updates']: ck('no_unexecuted_work/'+k,r[k]==0)
    ck('scope_flags',not r['Hepta_compatibility_executed'] and not r['population_claim'] and not r['same_policy_direct_separate_execution'] and not r['original_failed_producers_relabelled'] and r['fixed_algorithm_and_no_post_target_selection'])
    ck('counts',(r['actual_rows'],r['actual_bundles'],r['actual_hard_payloads'],r['actual_root_initializations'],r['actual_full_head_examples'])==(16,48,192,16,64))
    ck('captures',(r['actual_complete_captures'],r['actual_complete_frames'],r['actual_final_events'])==(2299,2303,4))
    ck('calls',(r['actual_generation_wrapper_calls'],r['actual_scoring_wrapper_calls'],r['total_actual_wrapper_calls'])==(848,176,1024))
    for phase,n in [('actual_generation',848),('actual_scoring',176)]:
        a=r[phase]
        ck(phase+'/retained',a['actual_returned_calls']==a['recorded_return_calls']==a['durable_return_calls']==n)
        for k in ['actual_returned_without_complete_capture_ids','logging_errors','open_call_ids','pending_return_ids']: ck(phase+'/'+k,a[k]==[])
        ck(phase+'/roles',sum(x['returned'] for x in a['calls'].values())==n)
        ck(phase+'/no_failures',all(x['failed']==x['refused_before_call']==0 for x in a['calls'].values()))
    ck('decode_count_scope',r['source_inferred_codec_decodes']==512 and r['codec_decode_count_is_source_inferred_not_a_new_instrumented_ledger'])
    records={(x['mode'],x['ordinal']):x for x in g['payload_records']}
    ck('all_payload_records',len(records)==len(g['payload_records'])==48 and sum(len(x['payloads']) for x in records.values())==192)
    nets={}
    for mode,rows in r['exact_rows'].items():
        ck(mode+'/rows',[x['ordinal'] for x in rows]==list(range(16)));nets[mode]=[];terms=[]
        for i,row in enumerate(rows):
            key=f'{mode}/{i}';quality=list(map(q,row['qualities_exact']));fee=row['fee']
            ck(key+'/bounded_scores',len(quality)==4 and all(0<=x<=1 for x in quality))
            gross=sum(quality,F(0))/8+min(quality)/2
            ck(key+'/joint_quality',gross==q(row['gross_exact']))
            units=15+int(mode!='fixed_no_repair')+int(mode=='paid_router')
            ck(key+'/units',fee['base_static_units']==15 and fee['physical_edge_units']==0 and fee['video_repair_units']==int(mode!='fixed_no_repair') and fee['router_units']==int(mode=='paid_router') and fee['total_abstract_units']==units)
            ck(key+'/operation_fee',q(fee['operation_fee'])==F(units,2000))
            ck(key+'/setup_copy',q(fee['setup_fee'])==F(1,1024) and q(fee['copy_fee'])>=0 and fee['copy_fee']==r['exact_rows']['fixed_no_repair'][i]['fee']['copy_fee'])
            total=q(fee['operation_fee'])+q(fee['setup_fee'])+q(fee['copy_fee'])
            ck(key+'/total_fee',q(fee['external_total_fee'])==total and fee['tariff_is_not_measured_runtime'])
            net=gross-total
            ck(key+'/net',net==q(row['net_exact'])==q(row['ndu_context_exact']) and row['stop_only_no_extra_cubic'])
            ck(key+'/generation_identity',row['generation_identity']==records[(mode,i)]['generation_identity'])
            word=row['external_term_f64'];val=word['display']
            ck(key+'/saved_word',math.isfinite(val) and val>0 and float.fromhex(word['float_hex']).hex()==val.hex())
            ck(key+'/summary_word',val.hex()==r['summaries'][mode]['terms_f64'][i].hex())
            terms.append(val);nets[mode].append(net)
        s=r['summaries'][mode];mean=sum((F.from_float(x) for x in terms),F(0))/16
        ck(mode+'/saved_mean',abs(F.from_float(s['moment_f64'])-mean)<=F(1,2**52))
        ck(mode+'/summary_scope',math.isfinite(s['external_ce_f64']) and s['external_ce_f64']==s['ndu_f64'] and s['complete_rows']==16 and not s['automatic_deployment_or_training'] and not s['population_guarantee'] and not s['strict_interval_certificate'])
    gains={'repair_minus_no':[],'router_minus_no':[],'router_minus_repair':[]}
    for i in range(16):
        a=records[('fixed_repair',i)]['payloads'];b=records[('paid_router',i)]['payloads']
        ck(f'paired/{i}/identical_payloads',[(x['bytes'],x['sha256']) for x in a]==[(x['bytes'],x['sha256']) for x in b])
        ck(f'paired/{i}/equal_quality',r['exact_rows']['fixed_repair'][i]['qualities_exact']==r['exact_rows']['paid_router'][i]['qualities_exact'])
        d=nets['fixed_repair'][i]-nets['fixed_no_repair'][i];e=nets['paid_router'][i]-nets['fixed_no_repair'][i];f=nets['paid_router'][i]-nets['fixed_repair'][i]
        ck(f'paired/{i}/repair_positive',d>0);ck(f'paired/{i}/router_vs_no_positive',e>0);ck(f'paired/{i}/router_cost_dominance',f==-F(1,2000))
        for k,v in [('repair_minus_no',d),('router_minus_no',e),('router_minus_repair',f)]: gains[k].append(v)
        a=r['analytic_matched_policy'][i]
        ck(f'counterfactual/{i}/unexecuted',a['H_actually_executed'] is False and a['matched_direct_actually_executed_as_separate_arm'] is False and a['H_actual_c0_calls']==a['H_actual_innovation_calls']==a['H_actual_physical_ticks']==0)
        ck(f'counterfactual/{i}/fee_gap',q(a['direct_minus_H_exact'])==F(9,1000) and q(a['matched_direct_external_net_exact'])-q(a['H_fee_counterfactual_external_net_exact'])==F(9,1000))
    ck('all_router_rows_repair',r['actual_paid_router_repairs']==g['actual_routed_repairs']==16)
    return {'schema':'hepta.root.generation-v3-saved-arithmetic-review.v2','status':'PASSED','check_count':len(checks),'recovery_note':'Newly written v2 root review after local workspace loss; no identity claim for the lost unpublished v1 review.','source_RESULT':pin('RESULT.original.json'),'review_source':pin('review_saved_generation.py'),'original_controls':[pin(str(x.relative_to(P))) for x in sorted((P/'originals').rglob('*')) if x.is_file()],'saved_summary_CE':{k:v['external_ce_f64'] for k,v in r['summaries'].items()},'exact_empirical_CE_difference_bounds':{k:{'lower':qr(min(v)),'upper':qr(max(v))} for k,v in gains.items()},'proof':'For CE_eta(X)=-(1/eta) log E exp(-eta X), eta>0, a<=Y-X<=b implies CE_eta(X)+a<=CE_eta(Y)<=CE_eta(X)+b by monotonicity and translation equivariance under the identical probability law. Every saved routed hard output equals its fixed-repair counterpart and costs exactly 1/2000 more. Hence the real CE difference router minus fixed repair is exactly -1/2000, independently of floating exp/log.','same_law':'Uniform empirical distribution over the same 16 development rows; no population or unseen-context conclusion.','scientific_conclusion':'The repair operator improves all 16 saved net row values. This fixed router makes the same choice for every row, gives no selective allocation benefit, and is strictly cost-dominated by fixed repair.','new_model_codec_score_target_native_or_parameter_calls':0,'root_full_archive_download_or_member_recheck':False,'archive_scope':'Independent full-archive/member/live/typed review is supplied separately. This script verifies original RESULT/direct controls and exact saved arithmetic.','new_Hepta_control_quality_or_training_adoption':False}
if __name__=='__main__':
    try: report=run()
    except Exception as e:
        report={'status':'FAILED','error_type':type(e).__name__,'error':str(e),'checks_completed':len(checks)}
        (P/'ROOT_SAVED_ARITHMETIC_FAILURE.v2.json').write_text(json.dumps(report,indent=2)+'\n')
        (P/'ROOT_SAVED_ARITHMETIC_CHECKS.v2.json').write_text(json.dumps(checks,indent=2)+'\n')
        raise
    (P/'ROOT_SAVED_ARITHMETIC_CHECKS.v2.json').write_text(json.dumps(checks,indent=2)+'\n')
    (P/'ROOT_SAVED_ARITHMETIC_REVIEW.v2.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'status':report['status'],'checks':report['check_count'],'CE_bounds':report['exact_empirical_CE_difference_bounds']},sort_keys=True))
