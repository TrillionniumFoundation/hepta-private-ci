"""One fixed 2x2 calibration diagnostic, evaluated under both original laws."""
import copy, json
from value_io import need, checked_file, Inputs
KEY='wsp4f65-bp4-belief-continuation-factorial177-20261221-v1'
LAWS=('independent','learned')
MODES=('B1_C0','B0_C1','B1_C1')
STATUS='COMPLETE_BP4_PRIVILEGED_CALIBRATION_FACTORIAL'
SCHEMA='wsp.bp4.privileged-calibration.fixed177.v1'
EXPECTED={
 'worlds_completed':177,'world_JSON_parses':177,'saved_baseline_forward_rows':76984,
 'saved_baseline_F64_score_decodes':461904,'saved_baseline_argmax_rows':76984,
 'saved_baseline_value_Fraction_decodes':153968,'law_graphs_validated':354,
 'all_action_edges_validated':166956,'reference_Q_legal_values':578332,
 'reference_Q_continuation_edge_products':166956,'reference_advantage_differences':578332,
 'baseline_zero_advantage_checks':153968,'constant_STOP_identity_checks':153968,
 'privileged_policy_argmax_rows':461904,'policy_action_files':1062,
 'own_calibration_full_greedy_advantage_checks':153968,
 'DP_started':2124,'DP_completed':2124,'fresh_value_passes':2124,'fresh_value_updates':923808,
 'paired_state_value_differences':923808,'selected_advantage_lookups':923808,
 'exact_value_decomposition_checks':923808,'own_calibration_full_greedy_value_checks':153968,
 'factorial_interaction_rows':307936,'new_Actor_calls':0,'new_model_JSON_parses':0,
 'new_parameter_candidates':0,'solver_calls':0,'training_steps':0,'native_HIA_calls':0,
 'new_hidden_or_head_calls':0}

def policy_key(law,mode):return law+'__'+mode

def validate_protocol(p):
 need(p['scientific_key']==KEY and p['review_complete'] is True,'one reviewed diagnostic key')
 need(p['laws']==list(LAWS) and p['modes']==list(MODES) and p['expected_counts']==EXPECTED,'fixed factorial axes')
 need(p['all_policies_evaluated_under_both_laws'] is True,'complete cross-law evaluation')
 need(p['privileged_diagnostic_only'] is True and p['deployable_neural_policy_claimed'] is False,'oracle scope')
 need(p['new_parameter_candidates']==0 and p['automatic_retry'] is False,'no parameter generation or retry')
 need(p['all_worlds_already_exposed'] is True and p['Fresh6_read'] is False,'original exposed support')

def load_support(p):
 support=json.loads(checked_file(p['support_binding']))
 need(support['worlds']==177 and support['states']==76984,'whole original support')
 parent=json.loads(checked_file(support['input_roles']['MAIN_PARENT']))
 need(parent['scientific_completed'] is True and parent['terminal']['reaped'] is True
      and parent['terminal']['exit_code']==0 and not parent['terminal']['timed_out'],'completed baseline run')
 need(parent['protocol']==support['input_roles']['MAIN_PROTOCOL'],'same original protocol')
 review=json.loads(checked_file(support['input_roles']['MAIN_REVIEW']))
 need(review['review_status']=='PASS_SAVED_FIXED177_RESULTS_WITH_CAPTURE_LIMITS'
      and review['author_parent_result_sha256']==support['input_roles']['MAIN_PARENT']['sha256']
      and review['author_worker_result_sha256']==support['input_roles']['MAIN_RESULT']['sha256'],'independent baseline evidence')
 original=json.loads(checked_file(support['input_roles']['INPUT_BINDING']))
 transported=copy.deepcopy(original)
 need(original['bundle']['path']==support['original_binding_bundle_path'],'explicit unchanged archive transport')
 for key in ('bytes','sha256'):
  need(original['bundle'][key]==support['input_roles']['INPUT_BUNDLE'][key],'same original bundle')
 transported['bundle']['path']=support['input_roles']['INPUT_BUNDLE']['path']
 inp=Inputs(transported)
 need(len(support['cases'])==177 and sum(x['states'] for x in support['cases'])==76984,'complete cases')
 return support,inp
