"""Frozen saved-data compiler; no model or solver invocation."""
import copy,gzip,io,json,zipfile
from value_io import need,checked_file,Inputs,sha
KEY='wsp4f65-bp4-common-safe-protected-groups177-20261221-v1'
STATUS='COMPLETE_BP4_COMMON_SAFE_PROTECTED_GROUPS'
SCHEMA='wsp.bp4.common-safe.saved-compiler.v1'
EXPECTED=dict(worlds_completed=177,world_JSON_parses=177,saved_H48_rows=76984,
 hidden_F64_values_checked=3695232,uncompressed_hidden_bytes=29561856,
 saved_action_files=177,saved_action_words=76984,saved_A_table_JSON_parses=354,
 saved_A_table_rows=153968,mask_A_None_checks=923808,legal_A_Fraction_decodes=578332,
 advantage_sign_classifications=578332,baseline_zero_advantage_checks=153968,
 original_required_rows_bridged=76984,state_group_assignments=76984,
 minimum_advantage_update_attempts=578332,row_protection_intersections=76984,
 mapping_files=531,root_action_records=1062,new_reference_Q_computations=0,
 new_advantage_computations=0,new_Actor_calls=0,new_model_JSON_parses=0,
 new_parameter_candidates=0,new_head_evaluations=0,DP_calls=0,solver_calls=0,
 training_steps=0,native_HIA_calls=0,original_R3_hidden_rows_decoded=0)
def validate_protocol(p):
 need(p['scientific_key']==KEY and p['review_complete'] is True,'one reviewed key')
 c=p['expected_counts'];need(type(c) is dict and set(c)==set(EXPECTED),'fixed count names')
 need(all(type(v) is int and v>=0 for v in c.values()) and c==EXPECTED,'typed exact counts')
 need(p['group_key']=='H48_raw384_plus_legal_bool6','complete decision-input group')
 need(p['laws']==['independent','learned'] and p['families']==['plain','protected'],'fixed axes')
 need(p['all_worlds_already_exposed'] is True and p['Fresh6_read'] is False,'exposed only')
 need(p['automatic_retry'] is False and p['new_parameter_candidates']==0,'no candidate or retry')
 need(p['policy_value_improvement_claimed'] is False and p['source_required_allowed_retained'] is True,'scope')

def load_support(p):
 s=json.loads(checked_file(p['support_binding']));r=s['input_roles']
 need(s['worlds']==177 and s['states']==76984 and len(s['cases'])==177,'full support')
 parent=json.loads(checked_file(r['FACTORIAL_PARENT']));result=json.loads(checked_file(r['FACTORIAL_RESULT']))
 need(parent['scientific_completed'] is True and parent['terminal']['reaped'] is True
  and parent['terminal']['exit_code']==0 and parent['protocol']==r['FACTORIAL_PROTOCOL'],'complete factorial')
 need(result['scientific_completed'] is True and result['counts']['DP_completed']==2124,'same saved references')
 review=json.loads(checked_file(r['FACTORIAL_REVIEW']))
 need(review['review_status']=='PASS_SAVED_FACTORIAL_SUBSTITUTION'
  and review['author_parent_sha256']==r['FACTORIAL_PARENT']['sha256']
  and review['author_worker_sha256']==r['FACTORIAL_RESULT']['sha256'],'independent saved references')
 old=json.loads(checked_file(r['INPUT_BINDING']));trans=copy.deepcopy(old)
 need(old['bundle']['path']==s['original_binding_bundle_path'],'original transport')
 need(all(old['bundle'][k]==r['INPUT_BUNDLE'][k] for k in ('bytes','sha256')),'same world bundle')
 trans['bundle']['path']=r['INPUT_BUNDLE']['path']
 return s,Inputs(trans)
def load_required_rows(s):
 r=s['input_roles'];old=json.loads(checked_file(r['ORIGINAL_REQUIRED_SOURCE_PROTOCOL']))
 need(old['shared_inputs']['groups']==r['ORIGINAL_REQUIRED_GROUP_ARCHIVE'],'same required-allowed archive')
 review=json.loads(checked_file(r['ORIGINAL_REQUIRED_SOURCE_REVIEW']))
 need(review['status']=='PASS' and review['scientific_protocol_sha256']==r['ORIGINAL_REQUIRED_SOURCE_PROTOCOL']['sha256'],'reviewed original provenance')
 with zipfile.ZipFile(io.BytesIO(checked_file(r['ORIGINAL_REQUIRED_GROUP_ARCHIVE']))) as z:
  m=json.loads(z.read('MANIFEST.json'))
  need(m==s['required_archive_manifest'] and set(z.namelist())==set(m)|{'MANIFEST.json'},'exact original members')
  target=None
  for name,pin in m.items():
   raw=z.read(name);need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'original protected archive bytes')
   if name=='TARGET_ROWS.private.json.gz':target=raw
 need(target is not None,'original row member')
 rows=json.loads(gzip.decompress(target));need(type(rows) is list and len(rows)==76984,'all original protection rows')
 return rows
