"""Package this review and its existing evidence; no scientific modules."""
from pathlib import Path
import hashlib
import json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ACTUAL=ROOT/'runtime_hia_adaptive_readout_pure_v1/actual_v1'
PRIOR=ROOT/'ndu_learned8_native_chain_review_20261226_v1'

def record(p):
    raw=p.read_bytes()
    return {'path':str(p),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def read(p):
    return json.loads(p.read_bytes())

def save(name,data):
    p=HERE/name
    with p.open('x') as f:
        json.dump(data,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n')
    return record(p)

evidence=read(HERE/'EVIDENCE_INSPECTION.json')
audit=read(ACTUAL/'INDEPENDENT_AUDIT.json')
old_handoff=read(ACTUAL/'HANDOFF.json')
source_paths=[
 ROOT/'runtime_hia_adaptive_readout_pure_v1/frozen_source/learned_mass_readout.py',
 ROOT/'runtime_hia_adaptive_readout_pure_v1/frozen_source/readout_pure_cases.py',
 ROOT/'runtime_hia_adaptive_readout_pure_v1/frozen_source/readout_fraction_reference.py',
 ROOT/'runtime_hia_adaptive_readout_pure_v1/frozen_source/PROTOCOL.json',
 ROOT/'runtime_hia_adaptive_readout_pure_v1/frozen_source/COUNT_CONTRACT.json',
 PRIOR/'candidate/natural400_objective_walsh_readout_native.py',
 PRIOR/'candidate/natural400_walsh_readout_core.py',
 PRIOR/'candidate/natural400_walsh_readout_adjoint.py',
 PRIOR/'candidate/natural400_learned_composed.py',
 PRIOR/'candidate/walsh_readout_parameters.py',
 PRIOR/'candidate/walsh_readout_math.py',
 PRIOR/'baseline/research/integration_math.py',
 PRIOR/'baseline/vendor_c0/research/native_weighted_adapter.py',
 PRIOR/'baseline/vendor_c0/legacy/natural400_terminal.py',
 ROOT/'runtime_hia_learned_ndu_plan_v1/source/learned_tree_plan.py',
 ROOT/'runtime_hia_learned_ndu_plan_v1/source/learned_tree_checks.py',
 ROOT/'repo_audit_adaptive_readout_v1/REVIEW_PACKET_V1.json',
 PRIOR/'REVIEW_PACKET.json',
]
pins=save('SOURCE_AND_EVIDENCE_PINS.json',{
 'schema':'ndu.learned8.evidence-and-chain.pins.v1',
 'actual_source_commit':old_handoff['source_commit'],
 'source_and_prior_review':[record(p) for p in source_paths],
 'evidence_index':record(HERE/'EVIDENCE_INSPECTION.json'),
 'actual_handoff':record(ACTUAL/'HANDOFF.json'),
 'normal_status':record(ACTUAL/'NORMAL_STATUS.original.json'),
 'normal_logs':record(ACTUAL/'NORMAL_LOGS.original.json'),
 'source_manifest':record(ACTUAL.parent/'frozen_source/SOURCE_MANIFEST.json'),
 'executor_manifest':record(ACTUAL.parent/'executor/EXECUTOR_MANIFEST.json'),
 'full_archive_attribution':old_handoff['archives'],
 'scope':'Local exact-source and existing-result inspection; no branch mutation, archive rescan or scientific replay.'})

contract=save('IMPLEMENTATION_CONTRACT.json',{
 'schema':'ndu.learned8.fixed-anchor-hard-risk.contract.v1',
 'status':'MATHEMATICAL_AND_IMPLEMENTATION_CONTRACT_ONLY',
 'implemented_by_this_review':False,
 'source_changed':False,
 'actual_scope':'Only already completed Pure8 is admitted here; no full NDU or hard-quality success claim.',
 'documentation':record(HERE/'FIXED_ANCHOR_AND_HARD_RISK_CONTRACT_ZH.md'),
 'anchor':{
  'create_count':1,'mutable_after_candidate_evaluation':False,'contexts':2,'dynamic_paths':21,
  'required_bindings':['source_profile_environment','public_input_packets_mask','owner_22_blocks',
    'new_nonzero_mix_anchor_head_words','old_G_and_M_source_words','fixed_coefficient_words',
    'kernel_and_native_identity','psi_mapping','cost_contract','path_order'],
  'G_expression':'G0 + sum_m <C_m, H_m(theta)-H_m(theta_star)>',
  'G_domain':[0,1],'M_contract':'positive original full-fee moment; fixed diagnostic only',
  'reanchor_per_perturbation':False,'old_G_is_new_hard_score':False},
 'reverse':{
  'objective':'recursive_ndu','external_ce_native_pullback_supported':False,
  'leaf_extension_attachment_count':1,'parameter_blocks':22,'parameter_words':829263,
  'C0_scalar_fullstate_returns':20,'C0_internal_node_action_batches':10,
  'dynamic_node_local_readout_bars':21,'physical_edge_pullbacks':20,
  'root_initial_pullbacks':1,'input_bridge_pullbacks':1,
  'embedding_total':'direct initial bar + encoded input bar, each once',
  'head_bar':'terminal_quality_bar * frozen C; never the physical path probability',
  'new_IEEE_derivative_or_full_Hessian_claim':False},
 'fees':{
  'dynamic_base_units':7,'static_base_units':6,'emit_units':9,'refine_per_layer_units':18,
  'refine_location':'after cubic inversion','root_extra_deductions':1,
  'M_includes_old_complete_path_fees':True,'subtract_old_fees_again_from_M':False,
  'extra_fee_bar':'minus actual context risk tilt',
  'fee_check_source':'obj.values[root] independently minus original base/setup/copy and extra once',
  'new_readout_hardware_fee_calibrated':False,
  'static_M_translation':'one explicitly recorded F64 exp(-4/2000), then two multiplies; no hard score recovery'},
 'hard_stage':{
  'authorized_by_this_contract':False,
  'generation_before_targets':True,'whole_declared_cohort_before_target_release':True,
  'new_hard_payloads_and_scores_required':True,'joint_target_law_required':True,
  'saved_M_reuse_as_candidate_risk':False,
  'G_hard':'sum_target_probability * exact_joint_quality',
  'M_hard':'sum_target_probability * exp(-4*(quality-complete_path_fee))',
  'future_conservative_risk_gate':'L(CE_hard(candidate)) >= U(frozen_B)',
  'future_conservative_gain_gate':'L(J_hard(candidate)) >= U(J_hard(incumbent)) + fixed_delta',
  'optional_CE_nondecrease_gate':'L(CE_hard(candidate)) >= U(CE_hard(incumbent))',
  'missing_or_overlap_or_failure':'unproven; keep incumbent, no infeasibility claim',
  'ordinary_F64_gate_scope':'numerical acceptance only unless a valid enclosure is supplied',
  'checkpoint_equals_deployment_choice':False,
  'same_owner_static_and_direct_information_cost_comparators_required':True},
 'conditional_bridge':{
  'premise':'all hard leaf G and continuous G at each endpoint differ by at most epsilon, same actual tree/law/psi/fees and common monotone C0 box L<=20/21',
  'root_error_bound':'epsilon (not L^2 epsilon because early Emit exists)',
  'gain_sufficient_condition':'continuous_gain > epsilon_old + epsilon_new + delta',
  'established_by_pure8':False}})

review=save('REVIEW.json',{
 'schema':'ndu.learned8.pure8-independent-peer.v1',
 'review_timing':'POST_ACTUAL_PURE8; PRE_FULL_NATIVE_NDU_QUALIFICATION_EVIDENCE',
 'verdict':'NO_DETERMINATE_BLOCKER_IN_REVIEWED_LOCAL_PURE8_SOURCE_AND_ACTUAL_EVIDENCE',
 'actual_job':evidence['normal_job'],
 'result':record(ACTUAL/'originals/science/RESULT.json'),
 'frames':record(ACTUAL/'originals/science/records/RETURNS.frames'),
 'actual_counts':{'cases':8,'attempted':20,'returned':16,'expected_rejections':4,
   'capture_frames':49,'group_flushes':9,'case_checks':22},
 'runtime_audit_attributed':{'record':record(ACTUAL/'INDEPENDENT_AUDIT.json'),
   'checks':340,'saved_R03_coordinate_comparisons':3992,'reexecuted_by_this_peer':False},
 'this_peer_actual_readonly_work':{'verified_evidence_records':len(evidence['verified_evidence_pins']),
   'verified_source_payloads':len(evidence['verified_source_pins']),
   'unchanged_original_scientific_members':3,'selected_captures':11,
   'independent_selected_rational_entries':6,
   'full_340_check_reimplementation_or_rerun':False},
 'case_scope_notes':{
   'R01':'Word-exact zero-mixture local endpoint and nonzero analytical mix bar; no full-tree or new endpoint FD.',
   'R02':'Actual old two-row F64 outputs equal; learned difference exact 1/256; no reachability/quality claim.',
   'R03':'3992 saved coordinates at one synthetic point/cotangent, not 3992 independent directions.',
   'R04':'Signed tiny mass and negative zero retained; no probability clipping.',
   'R05_R06':'One frozen mix and potential domain violation each.',
   'R07':'Isolated absolute-L1 helper refusal, not admitted State qualification.',
   'R08':'Stale-identity word-change refusal, not adversarial authentication.'},
 'remaining_full_NDU_conditions':[
   'Complete new study/retainer/runtime/input baseline binding; actual Pure8 does not execute seven graph modules.',
   'One immutable nonzero anchor and one attach_leaf_bars call for all candidate trees.',
   'Full 22-block, actor/kernel, all C0 state bars, physical/initial/input chain numerical validation.',
   'Independent root fee once check; fixed M diagnostic separated from actual risk; native CE pullback remains refused.',
   'Separate hard generation/scoring/cost/budget/actual risk acceptance before any deployment claim.'
 ],
 'substantive_followup_without_repeating_pure8':[
   'Use ACTUAL_SUCCESS_BINDING plus explicit original path map; do not pretend local mirrors are remote originals.',
   'Keep 3992-coordinate, endpoint and helper scope limitations in the full-tree protocol.',
   'Freeze anchor/head/C words once and include its identity in every objective and derivative return.',
   'Tag translated static M as a new fee diagnostic, not an original hard score.',
   'Return qualification success and hard-adoption eligibility as separate statuses.'
 ],
 'new_candidate_forward_VJP_reference_qualification_model_target_calls':0,
 'branch_or_scientific_source_mutations':0,
 'read_only_evidence':record(HERE/'EVIDENCE_INSPECTION.json'),
 'review_text':record(HERE/'REVIEW_ZH.md'),
 'contract':contract,'pins':pins})

command='python3 -B inspect_saved_evidence.py'
stdout=json.dumps({'evidence':record(HERE/'EVIDENCE_INSPECTION.json'),
                  'selected_entries':6,'selected_captures':11,'scientific_calls':0},sort_keys=True)+'\n'
control=save('READONLY_EXECUTION.json',{
 'schema':'ndu.local-readonly-evidence.execution.v1','tool':'exec_command',
 'cwd':str(HERE),'command':command,'exit_code':0,'stdout':stdout,'stderr':'',
 'source':record(HERE/'inspect_saved_evidence.py'),
 'scope':'Metadata and saved-word algebra only, actual observed local tool completion; no normal h job or new qualification.'})

members=['REVIEW_ZH.md','FIXED_ANCHOR_AND_HARD_RISK_CONTRACT_ZH.md',
         'REVIEW.json','IMPLEMENTATION_CONTRACT.json','SOURCE_AND_EVIDENCE_PINS.json',
         'EVIDENCE_INSPECTION.json','inspect_saved_evidence.py','READONLY_EXECUTION.json','assemble_review.py']
packet=save('REVIEW_PACKET.json',{
 'schema':'ndu.learned8.pure8-peer-and-anchor-contract.packet.v1',
 'files':{n:(HERE/n).read_text() for n in members},
 'members':{n:{k:v for k,v in record(HERE/n).items() if k!='path'} for n in members},
 'scientific_executions':0,'original_source_changes':0})
handoff=save('HANDOFF.json',{
 'schema':'ndu.learned8.pure8-peer-and-anchor-contract.handoff.v1',
 'packet':packet,'review':review,'contract':contract,'source_evidence_pins':pins,
 'read_only_execution':control,'actual_source_job':evidence['normal_job'],
 'local_Pure8_pass_scope_only':True,'full_NDU_pass_claimed':False,
 'new_science_or_candidate_imports':0})
print(json.dumps({'handoff':handoff,'packet':packet,'review':review},ensure_ascii=False,sort_keys=True))
