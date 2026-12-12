"""Independent read-only arithmetic and complete artifact checks on native evidence."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'circuit_audit/native_linux_qualification'
ROOT=BASE/'originals'
Q=1<<24
sha=lambda raw:hashlib.sha256(raw).hexdigest()
archive=BASE/'NATIVE_QUALIFICATION_V4_RAW.tar.gz'
assert sha(archive.read_bytes())=='4be678009a28bddbf47d1903e6e5ce2d3e448c3b8bc90e178f1c244758214505'
artifact_index=json.loads((BASE/'ARTIFACT_MANIFEST.normalized.json').read_bytes())['files']
assert len(artifact_index)==393 and len({r['path'] for r in artifact_index})==393
for item in artifact_index:
    raw=(ROOT/item['path']).read_bytes()
    assert len(raw)==item['bytes'] and sha(raw)==item['sha256'],item['path']

def read_case(name):
    root=ROOT/'qualify_port-v4'/name/'call-000000'
    values={}
    for field,path in (('profile','profile.json'),('call','CALL_RESULT.json'),
                       ('prepare','native/prepare.jsonl'),('resume','native/resume.jsonl')):
        raw=(root/path).read_bytes()
        value=json.loads(raw)
        values[field]=value
    return values


def head(head,x):
    width=head['input_width'];output=len(head['bias_q24'])
    assert width==len(x) and len(head['weights_q24'])==width*output
    result=[]
    for row in range(output):
        value=Fraction(head['bias_q24'][row])+sum(Fraction(head['weights_q24'][row*width+c]*x[c],Q) for c in range(width))
        assert value.denominator==1,'Qualification inputs have exact Q24 products'
        result.append(int(value))
    return result

cases={name:read_case(name) for name in ('positive','reordered-contract','greedy-router-tie',
                                        'greedy-child-tie','greedy-router-uncertainty')}
findings={}
for name,v in cases.items():
    p,prepare,resume,call=v['profile'],v['prepare'],v['resume'],v['call']
    x=p['cases'][0]['features_q24'];router=head(p['router'],x)
    assert prepare['router_logits_q24']==router[:p['router']['action_width']]
    schema=json.loads(p['output_schema'])
    if router[-1]>=p['router']['abstain_threshold_q24']:
        assert prepare['selected_edge']==p['abstain_edge']
        assert resume['child_evaluations']==0 and resume['circuit_state']=='abstained'
        assert call['action'] is None and call['semantic_abstain'] is True
        findings[name]={'independent_router_uncertainty_q24':router[-1],
            'actual_native_abstention':True,'actual_child_evaluations':0}
        continue
    logits=router[:p['router']['action_width']]
    index=max(range(len(logits)),key=lambda k:logits[k])
    assert prepare['selected_edge']==p['branches'][index]['edge_id']
    child=head(p['branches'][index]['head'],x)
    action_logits=child[:p['branches'][index]['head']['action_width']]
    assert resume['child_logits_q24']==call['logits_q24']==action_logits
    assert resume['decision_digest']==prepare['decision_digest']
    assert resume['recovered_exact_decision'] is True and resume['child_evaluations']==1
    maxima=[k for k,v in enumerate(action_logits) if v==max(action_logits)]
    action=schema['ordered_actions'][maxima[0]] if len(maxima)==1 and not resume['child_abstain'] else None
    assert call['action']==action and call['semantic_abstain'] is (action is None)
    findings[name]={'independent_router_logits_q24':logits,'independent_child_logits_q24':action_logits,
                    'independent_semantic_action':action,'actual_child_evaluations':1}
a,b=cases['positive'],cases['reordered-contract']
assert {k:v for k,v in a['profile'].items() if k!='output_schema'}=={k:v for k,v in b['profile'].items() if k!='output_schema'}
assert a['resume']['child_head_digest']==b['resume']['child_head_digest']
assert a['resume']['child_logits_q24']==b['resume']['child_logits_q24']
assert a['prepare']['policy_digest']!=b['prepare']['policy_digest']
assert a['resume']['decision_digest']!=b['resume']['decision_digest']
assert a['call']['action']=='A' and b['call']['action']=='B'
qual=json.loads((ROOT/'qualify_identity-v4/QUALIFICATION.json').read_bytes())
receipts=json.loads((ROOT/'qualify_identity-v4/PROCESS_RECEIPTS.json').read_bytes())
refused=qual['pre_execution_refusals']+qual['action_contract_pre_execution_refusals']
assert len(refused)==16
for label in refused:
    rows=[r for r in receipts if r['label']==label]
    assert len(rows)==1 and rows[0]['exit']!=0 and rows[0]['expected_error']
    error=(ROOT/'qualify_identity-v4'/(label+'.stderr')).read_text()
    assert rows[0]['expected_error'] in error,(label,error)
    assert not (ROOT/'qualify_identity-v4'/label).exists(),'Invalid profile created native work directory'
result={'schema':'independent-native-circuit-semantic-evidence-review.v1',
    'complete_archive_sha256':sha(archive.read_bytes()),'indexed_files_independently_verified':len(artifact_index),
    'actual_native_cases_checked_without_rerun':findings,
    'same_head_features_request_logits_with_AB_to_BA_changes_policy_decision_and_action':True,
    'all_16_identity_refusals_match_process_status_and_stderr':True,
    'all_16_invalid_profiles_have_no_native_work_directory':True,
    'new_model_or_native_process_calls':0,'production_authority_claimed':False,
    'binary_bytes_independently_downloaded':False,
    'binary_origin_scope':'Remote retained binary hash is in collected source/build/execution receipts; no malicious-host attestation.'}
with (HERE/'NATIVE_V4_INDEPENDENT_SEMANTIC_REVIEW.json').open('x') as f:
    json.dump(result,f,indent=2);f.write('\n')
print(json.dumps(result,indent=2))
