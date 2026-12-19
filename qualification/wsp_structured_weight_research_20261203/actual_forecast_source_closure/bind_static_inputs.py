"""Hash/metadata binding only. No scientific module is imported or executed."""
from pathlib import Path
import ast
import hashlib
import json
import math
import shutil

ROOT=Path(__file__).resolve().parent
RESTORED=Path('/workspace/scratch/20a6b66edb68/neuron_forecast_source_restore_v1')
PREFIX=ROOT.parent/'declared_prefix_readonly_v1'

def sha(b): return hashlib.sha256(b).hexdigest()
def pin(p):
    b=p.read_bytes();return {'bytes':len(b),'sha256':sha(b)}
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(v):return sha(canonical(v))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
def copy(source,destination):
    destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.exists():raise FileExistsError(destination)
    shutil.copyfile(source,destination)
    assert pin(source)==pin(destination)
    return {'source_path':str(source),'copied_path':str(destination.relative_to(ROOT)),**pin(destination)}

sources={}
for name in ['model.py','resident_model.py','dataset.py','tokenizer.py','upstream_laya_common.py','integrity.py','resident_owner_predict.py','resident_predict.py','resident_price_input.py','resident_training_v2.py','resident_action_v2_research.py']:
    sources[name]=copy(RESTORED/'source_closure/reviewed_sources'/name,ROOT/'bound_laya_sources'/name)
common=(ROOT/'bound_laya_sources/upstream_laya_common.py').read_bytes()
assert hashlib.sha1(b'blob '+str(len(common)).encode()+b'\0'+common).hexdigest()=='45b5e2a43d437cb50e4ac41320c4c18181749cda'
financial=ROOT.parent/'financial_utility_weight_independence_v1/financial_value_train.py'
sources['financial_value_train.py']=copy(financial,ROOT/'bound_laya_sources/financial_value_train.py')

models={}
for source,name in [(RESTORED/'capture_plan/bound_inputs/original_base_manifest.json','base_manifest.original.json'),(RESTORED/'capture_plan/bound_inputs/candidate.json','current_candidate.private.json'),(RESTORED/'capture_plan/bound_inputs/current_adapter.safetensors','current_adapter.safetensors')]:
    models[name]=copy(source,ROOT/name)
base=json.loads((ROOT/'base_manifest.original.json').read_bytes())
base_id=digest(base)
assert base_id=='24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7'
for case in ('parent','current'):
    p=ROOT/f'{case}_candidate.private.json';v=json.loads(p.read_bytes());a=ROOT/f'{case}_adapter.safetensors'
    assert v['candidate_id']==digest({k:x for k,x in v.items() if k!='candidate_id'})
    assert v['base_id']==base_id and v['adapter_sha256']==pin(a)['sha256']
    b=a.read_bytes();n=int.from_bytes(b[:8],'little');h=json.loads(b[8:8+n]);count=0;end=0
    for name,item in sorted(h.items(),key=lambda z:z[1]['data_offsets'][0]):
        assert item['dtype']=='F32';k=math.prod(item['shape']);lo,hi=item['data_offsets']
        assert lo==end and hi-lo==k*4;end=hi;count+=k
    assert end==len(b)-8-n and count==(2313 if case=='parent' else 2379)
    models[case]={'manifest':pin(p),'adapter':pin(a),'candidate_id':v['candidate_id'],'base_id':base_id,'header':h,'stored_F32_parameters':count,'scope':'header/layout and complete byte identity, no tensor arithmetic'}
assert json.loads((ROOT/'current_candidate.private.json').read_bytes())['parent_id']==models['parent']['candidate_id']

base_old=RESTORED/'base_audit_original/actual_v1/RESULT.json'
old=json.loads(base_old.read_bytes())
models['prior_complete_base_audit']={'result_path':str(base_old),**pin(base_old),'checkpoint':old['checkpoint'],'status':old['status'],'successful_cost_gate_passed':old['successful_cost_gate_passed'],'total_parameters':old['total_parameters'],'new_scan_performed':False,'complete_library_id':'libfile_fde3_f-4a91d8ce017c8191bd253d961272e2ca_2a707b49f4e88191b36ca8a6f555e3a2'}
assert old['total_parameters']==321908998 and old['successful_cost_gate_passed']
assert base['files']['model.safetensors']['sha256']=='9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204'
assert old['checkpoint']['sha256']==base['files']['model.safetensors']['sha256'] and old['checkpoint']['bytes']==base['files']['model.safetensors']['size']

claims=json.loads((PREFIX/'CLAIMS.private.json').read_bytes());inputs=[]
for i,t in enumerate(claims['targets']):
    original=PREFIX/'actual_evidence_v1/unpacked/actual/raw'
    qpin=copy(original/f'{i}.REQUEST_OBJECT.private.json',ROOT/'bound_inputs'/f'{i}.REQUEST.private.json')
    fpin=copy(original/f'{i}.FORECAST_OBJECT.private.json',ROOT/'bound_inputs'/f'{i}.FORECAST.private.json')
    q=json.loads((ROOT/'bound_inputs'/f'{i}.REQUEST.private.json').read_bytes());f=json.loads((ROOT/'bound_inputs'/f'{i}.FORECAST.private.json').read_bytes())
    assert digest(q)==t['input_id'] and sha(q['prompt'].encode())==t['prompt_sha256'] and digest(f)==t['forecast_id']
    assert q['model_id']==f['model_id']=='gpt-6-luna' and q['model_controls']=={'json':True,'local':True,'model':'openai/gpt-5.6-luna','thinking':'low'}
    assert q['instrument']=='BTC.USD' and len(q['history_snapshot'])==24
    assert f['horizon_sec']==[900,1800][i]
    inputs.append({'index':i,'original_request_pin':qpin,'original_forecast_pin':fpin,'request_digest':t['input_id'],'forecast_digest':t['forecast_id'],'prompt_sha256':t['prompt_sha256'],'producer_manifest_sha256':t['producer_manifest_sha256'],'original_horizon_seconds':f['horizon_sec'],'new_probe_horizon_seconds':300,'history_count':24,'new_probe_is_original_forecast_replay':False,'original_source_prefix_pin':t['prefix']})

producer=[]
entry_reply=json.loads((ROOT/'SECOND_ENTRY_POLICY_METADATA.original.json').read_bytes())
entry_info=entry_reply.get('structuredContent') or json.loads(entry_reply['content'][0]['text'])
assert entry_info['sha256']==pin(ROOT/'hepta_btc_entry_policy.py')['sha256'] and entry_info['size']==7605
for tag,manifest_name in [('first_producer','manifest_first.private.json'),('second_producer','manifest_second.private.json')]:
    m=json.loads((ROOT/manifest_name).read_bytes());rp={}
    for name,expected in m['runtime_sha256'].items():
        path=ROOT/tag/name
        if not path.exists() and name in ('hepta_btc_entry_policy.py','hepta_verified_loader.py'):
            copy(ROOT/name,path)
        assert pin(path)['sha256']==expected
        rp[name]=pin(path)
    tree=ast.parse((ROOT/tag/'heptatrader_paper_driver.py').read_bytes())
    node=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='openclaw_model_ref')
    lines=(ROOT/tag/'heptatrader_paper_driver.py').read_text().splitlines()
    alias='\n'.join(lines[node.lineno-1:node.end_lineno])
    assert 'if model=="gpt-6-luna": return "openai/gpt-5.6-luna"' in alias
    producer.append({'tag':tag,'manifest':pin(ROOT/manifest_name),'declared_source_sha':m['source_sha'],'runtime_pins':rp,'same_entry_policy_second_actual_file_info':entry_info if tag=='second_producer' else None,'alias_source_excerpt':alias,'source_review_scope':'original launcher and complete Capture, BTC forecast wrapper, alias/run/strict-json source; unrelated broker command implementation not dynamically audited','same_process_or_provider_remote_attestation':False})

binding={'schema':'hepta.real-forecast-to-laya-static-source-binding.v1','status':'STATIC_SOURCE_AND_BYTE_IDENTITIES_BOUND_NO_NUMERICAL_REPLAY','models':models,'inputs':inputs,'laya_sources':sources,'historical_producer':producer,'work':{'new_original_prefix_reads':0,'new_base_weight_scans':0,'scientific_source_calls':0,'tokenizer_calls':0,'model_constructions':0,'neural_forwards':0,'backward':0,'optimizer_steps':0,'new_candidates':0,'new_outcome_data':0}}
save(ROOT/'SOURCE_AND_INPUT_BINDING.private.json',binding)

plan={'schema':'hepta.two-real-histories-laya-theta-dependence-plan.v1','status':'METHOD_AND_INPUTS_FOR_PARENT_REVIEW_NOT_EXECUTABLE','scientific_execution_authorized':False,'source_binding':pin(ROOT/'SOURCE_AND_INPUT_BINDING.private.json'),'method':pin(ROOT/'SOURCE_CLOSURE_AND_PROBE_PLAN_ZH.md'),'data_role':'TWO_ALREADY_SEEN_REAL_HISTORY_INPUTS_UNLABELLED_DIAGNOSTIC','original_GPT_forecasts_preserved':True,'new_horizon_seconds':300,'new_forecast_or_trade_issued':False,'fixed_checkpoint_ids':[models['parent']['candidate_id'],models['current']['candidate_id']],'fixed_forward_order':[[0,'parent'],[0,'current'],[1,'parent'],[1,'current']],'maximum_full_forwards':4,'full_model_constructions':1,'batch_size':1,'max_tokens':1024,'head_max_tokens':256,'options':7,'input_profile':'LEGACY_RAW_CAUSAL_QUOTES_V1','truncation_or_alternative_input_allowed':False,'training':False,'new_parameter_candidates':0,'native_NDU_policy_calls':0,'new_policy_DP':0,'future_outcome_reads':0,'backend_binding':None,'owner_source':None,'science_source':None,'result_checker_source':None,'proposed_resource_limits':{'combined_CPU_seconds':180,'acceptance_wall_seconds':240,'threads':1,'new_output_bytes':67108864,'minimum_actual_available_memory_bytes':8589934592,'model_parameter_FP32_payload_bytes':1287635992,'payload_is_RSS_bound':False,'original_base_bytes':643835514,'original_tokenizer_bytes':34363188,'transfer_or_install_costs_separate':True},'complete_success_label':'COMPLETED_NUMERICAL_DEPENDENCE_DIAGNOSTIC','can_mint_verified_prediction_quality':False,'can_mint_policy_value_or_deployment_acceptance':False,'conditional_parameter_attribution_gate':'same fixed input words, identical frozen upstream scorer/pooled words, complete protected parameter identity; otherwise mark backend/mismatch, never attribute to theta','postprocessing_changes_are_separate_from_raw_weight_effect':True,'no_automatic_retry':True,'all_four_outputs_or_all_failure_prefixes_retained':True,'next_binding_requirements':['legitimate reviewed resource owner with current resource admission','exact Python/Torch/Transformers/Tokenizers/Laya and numerical library/device pins','immutable complete base/tokenizer and source placements','complete fixed scientific source and cost owner','independent saved-output identity and parameter-dependence checker']}
save(ROOT/'PROBE_PLAN_FOR_REVIEW.json',plan)
save(ROOT/'STATIC_PREPARATION_RESULT.json',{'schema':'hepta.real-forecast-static-preparation-receipt.v1','status':'COMPLETE_STATIC_PREPARATION_NOT_SCIENTIFIC_EXECUTION','source':pin(Path(__file__)),'binding':pin(ROOT/'SOURCE_AND_INPUT_BINDING.private.json'),'plan':pin(ROOT/'PROBE_PLAN_FOR_REVIEW.json'),'method':pin(ROOT/'SOURCE_CLOSURE_AND_PROBE_PLAN_ZH.md'),'scientific_work':binding['work']})
print(json.dumps({'status':'COMPLETE_STATIC_PREPARATION_NOT_SCIENTIFIC_EXECUTION','binding':pin(ROOT/'SOURCE_AND_INPUT_BINDING.private.json'),'plan':pin(ROOT/'PROBE_PLAN_FOR_REVIEW.json'),'method':pin(ROOT/'SOURCE_CLOSURE_AND_PROBE_PLAN_ZH.md'),'work':binding['work']}))
