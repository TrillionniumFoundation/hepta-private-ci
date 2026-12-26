"""One saved-H/target analysis, never a model or value-function execution."""
import copy,json
from value_io import need,checked_file,Inputs
KEY='wsp4f65-bp4-shared-H-clock-calibration-ranges-20261221-v1'
STATUS='COMPLETE_BP4_SHARED_REPRESENTATION_RANGES'
SCHEMA='wsp.bp4.shared-representation.saved-ranges.v1'
EXPECTED=dict(worlds_completed=177,world_JSON_parses=177,saved_H48_rows=76984,
 hidden_F64_values_checked=3695232,uncompressed_hidden_bytes=29561856,
 saved_Q_table_JSON_parses=354,saved_Q_table_rows=153968,mask_Q_None_checks=769840,
 legal_nonSTOP_Q_Fraction_decodes=424364,interval_updates=848728,
 state_partition_assignments=153968,mapping_files=354,
 new_reference_Q_computations=0,new_Actor_calls=0,new_model_JSON_parses=0,
 new_parameter_candidates=0,new_head_evaluations=0,DP_calls=0,solver_calls=0,
 training_steps=0,native_HIA_calls=0)
def validate_protocol(p):
 need(p['scientific_key']==KEY and p['review_complete'] is True,'one reviewed key')
 need(p['expected_counts']==EXPECTED,'fixed saved-data work')
 need(p['partitions']==['H48_exact_words','H48_exact_words_and_tick'],'fixed two partitions')
 need(p['actions']==[1,2,3,4,5] and p['laws']==['independent','learned'],'fixed target axes')
 need(p['necessary_error_bound_only'] is True and p['policy_value_improvement_claimed'] is False,'representation scope')
 need(p['all_worlds_already_exposed'] is True and p['Fresh6_read'] is False,'exposed support only')
 need(p['automatic_retry'] is False and p['new_parameter_candidates']==0,'no parameter generation or retry')
def load_support(p):
 s=json.loads(checked_file(p['support_binding']));need(s['worlds']==177 and s['states']==76984,'full original support')
 parent=json.loads(checked_file(s['input_roles']['FACTORIAL_PARENT']))
 need(parent['scientific_completed'] is True and parent['terminal']['reaped'] is True
  and parent['terminal']['exit_code']==0 and parent['terminal']['timed_out'] is False,'complete factorial original')
 need(parent['protocol']==s['input_roles']['FACTORIAL_PROTOCOL'],'same factorial protocol')
 result=json.loads(checked_file(s['input_roles']['FACTORIAL_RESULT']))
 need(result['scientific_completed'] is True and result['completed_worlds']==177
  and result['counts']['DP_completed']==2124 and result['counts']['new_Actor_calls']==0,'saved complete reference generation')
 review=json.loads(checked_file(p['upstream_review']))
 need(review['review_status']=='PASS_SAVED_FACTORIAL_SUBSTITUTION'
  and review['author_parent_sha256']==s['input_roles']['FACTORIAL_PARENT']['sha256']
  and review['author_worker_sha256']==s['input_roles']['FACTORIAL_RESULT']['sha256']
  and review['protocol_sha256']==s['input_roles']['FACTORIAL_PROTOCOL']['sha256'],'independent complete saved-target review')
 old=json.loads(checked_file(s['input_roles']['INPUT_BINDING']));trans=copy.deepcopy(old)
 need(old['bundle']['path']==s['original_binding_bundle_path'],'unchanged source bundle transport')
 for key in ('bytes','sha256'):need(old['bundle'][key]==s['input_roles']['INPUT_BUNDLE'][key],'same bundle bytes')
 trans['bundle']['path']=s['input_roles']['INPUT_BUNDLE']['path']
 need(len(s['cases'])==177 and sum(x['states'] for x in s['cases'])==76984,'all case bindings')
 return s,Inputs(trans)
