"""Bind N2 retained observations and its original literal checkpoint, without new rounding."""
import copy,gzip,json,struct
from value_io import need,canonical,checked_file
from contract import CANDIDATE_SHA,N2_KEY,PROFILE_FIELDS

def same(a,b):return all(a.get(k)==b.get(k) for k in ('bytes','sha256'))
def parent_complete(p):
    return (p.get('child_reaped') is True and type(p.get('exit_code')) is int and p['exit_code']==0
        and p.get('child_state')=='exited_and_reaped' and p.get('timed_out') is False
        and p.get('failure') is None and p.get('cleanup_errors')==[]
        and p.get('result_parse_error') is None and p.get('unmatched_started_completed')==[]
        and p.get('work_accounting')=='complete_result_and_durable_intents')

def admit_upstream(d,pins):
    r,p,c,proto,review=(d[k] for k in ('result','parent','claim','protocol','review'))
    need(r['scientific_key']==p['key']==c['key']==proto['scientific_key']==N2_KEY,'one N2 execution')
    need(p['protocol_sha256']==c['protocol_sha256']==pins['protocol']['sha256'],'N2 original protocol chain')
    need(parent_complete(p),'complete N2 parent observations')
    artifacts={x['name']:x for x in p['artifacts']}
    need(same(artifacts['RESULT_PUBLIC.json'],pins['result']),'N2 parent binds result')
    need(same(artifacts['QUARANTINED_CANDIDATE_MODEL.json.gz'],pins['checkpoint']),'N2 parent binds whole candidate')
    need(r['scientific_completed'] is True and type(r['exit_code']) is int and r['exit_code']==0
         and r['status']=='STORED_EXACT_FULL_SAFE_FAILED','original N2 negative terminal retained')
    need(r['stored_original_contract_pass'] is True and r['original147_box_pass'] is True,'stored original parameter domain')
    g=r['original46686']
    need(g['passed'] is True and g['original_parent_R4_pass'] is True
         and g['all_original_constraint_checks_including_radius']==46686
         and g['old_failed_indices']==g['new_failed_indices']==[],'original46686 observations')
    need(r['projection']['clipped_coordinates']==0 and r['projection']['unique_stored_vector'] is True
         and r['native_R4']['fixed_B49_not_quantized'] is True,'unique original storage mapping')
    need(r['full_safe']['complete'] is True and r['full_safe']['all_groups_safe'] is False
         and r['full_safe']['unsafe_groups']==223 and r['full_safe']['unsafe_states']==289,
         'N2 all-state failure is neither erased nor upgraded')
    need(same(r['candidate'],pins['checkpoint']) and pins['checkpoint']['sha256']==CANDIDATE_SHA,'complete sole candidate')
    need(same(r['projection']['stored_Q147'],pins['q147_f32']),'original F32 word file')
    need(review['review_status']=='PASS_NEGATIVE_RESULT_VERIFIED'
         and review['candidate_sha256']==pins['checkpoint']['sha256']
         and review['result_sha256']==pins['result']['sha256']
         and review['parent_sha256']==pins['parent']['sha256']
         and review['protocol_sha256']==pins['protocol']['sha256'],'independent N2 posterior linkage')
    return {'upstream_status':r['status'],'original46686_and_parameter_domain_passed':True,
            'upstream_exact_fullsafe_passed':False,'upstream_unsafe_groups':223,'upstream_unsafe_states':289,
            'new_quality_or_deployment_admission':False,'candidate_reselected':False}

def bind_candidate(protocol,inp,binding,exact_lift,cost):
    pins=protocol['candidate_inputs'];raw={k:checked_file(v) for k,v in pins.items()}
    d={k:json.loads(raw[k]) for k in ('result','parent','claim','protocol','review')}
    report=admit_upstream(d,pins)
    need(len(raw['q147_f32'])==588 and len(raw['q147_lift'])==1176,'full original Q words')
    model=json.loads(gzip.decompress(raw['checkpoint']));ref=inp.obj(binding['models']['reference_r3']['name'])
    cost['candidate_model_JSON_parses']=1;cost['reference_model_JSON_parses']=1
    need(ref['schema']==model['schema']=='joint-policy-v1' and ref['head_dimensions']==model['head_dimensions']==[85,48,4]
         and ref['public_dimensions']==43 and ref['n_grid']==31 and ref['family']!='gru','same original analytic Actor')
    edited=copy.deepcopy(model)
    edited['network']['w2'][:3]=copy.deepcopy(ref['network']['w2'][:3])
    edited['network']['b2'][:3]=copy.deepcopy(ref['network']['b2'][:3])
    need(canonical(edited)==canonical(ref),'all non-Q literal fields remain original R3')
    q=b''.join(struct.pack('<d',v) for a in range(3) for v in model['network']['w2'][a]+[model['network']['b2'][a]])
    need(q==raw['q147_lift'],'all original stored Q147 exact lifts')
    for j in range(147):need(exact_lift(raw['q147_f32'][4*j:4*j+4])==q[8*j:8*j+8],'integer lift without new RN')
    cost.update(candidate_complete_nonQ_literal_bindings=1,candidate_original_F32_word_lift_checks=147,
                candidate_Q147_json_lift_word_checks=147)
    report.update(candidate=pins['checkpoint'],upstream_result=pins['result'],new_RN=0)
    return model,report

def bind_numeric_profile(current,old):
    need(all(current.get(k)==old.get(k) for k in PROFILE_FIELDS),'same original completed177 actual numeric profile')
    need(current['FE_TONEAREST'] is True,'actual round-to-nearest')
    return {'matched_fields':list(PROFILE_FIELDS),'resource_limits_separate':True,
            'global_DAZ_FTZ_qualification':False,'complete_OS_library_closure_claimed':False}
