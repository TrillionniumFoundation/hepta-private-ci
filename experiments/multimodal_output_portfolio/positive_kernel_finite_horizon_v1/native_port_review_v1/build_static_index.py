"""Local read-only source identity/AST audit and create-only report assembly.

This script imports only the Python standard library. It does not import any
candidate, evaluate its functions, run Rust/H/CI, fetch data, or mutate refs.
"""
from pathlib import Path
import ast
import hashlib
import json
import os
import subprocess

BASE = Path('/workspace/scratch/29c21622cfa1')
OUT = BASE / 'runtime_hia_positive_kernel_native_port_v1'
REPO = BASE / 'hepta-private-ci'
E = REPO / 'experiments/multimodal_output_portfolio'
ANCHOR = '73d8db04659bb8df13aada7ab6f213bc08a90d66'
B = E / 'four_modal_training_20261227/recovery_source_v2r2/source'
N = E / 'native_c0_real_tree_qualification_20261226/source'
NC = N / 'build_seed/sensitivity-check/src'
M = E / 'multinoise_native_20261227/reference_source_v1/source'
W = E / 'runtime_worker_20261227/constructor_closure_v3/worker_v6'
TYPES = E / 'runtime_hia_main_integration_20261226/bounded_numeric_worker_v4/source/pinned_main/codex-rs/hepta-types/src'
H = E / 'repository_audit_20261227/main_dae7_to_1dc6_v1/read_sources/research/hcsn_audit_20261227/runtime'
P = E / 'positive_drift_kernel_v1'

# Semantic read scope is independent of whole-file identity/AST verification.
SOURCES = [
 ('B2_MANIFEST', B/'SOURCE_MANIFEST.json', 'manifest_structure_and_selected_members', None),
 ('B2_BINDING', B/'bindings/NATIVE_ORIGIN.json', 'full', 'B2'),
 ('B2_ADAPTER', B/'core/modal_native_adapter.py', 'full_including_exact_delta_from_vendor', 'B2'),
 ('B2_VENDOR_ADAPTER', B/'vendor/native_weighted_adapter.py', 'full', 'B2'),
 ('B2_CLIENT', B/'vendor/native_c0_client.py', 'full', 'B2'),
 ('B2_STATE_ADAPTER', B/'vendor/hcsn_weighted_adapter.py', 'full', 'B2'),
 ('B2_WEIGHTED_DRIVER', B/'vendor/ndu_weighted_driver.py', 'lines_1_166_and_function_signatures_only', 'B2'),
 ('B2_OBJECTIVE', B/'core/modal_finite_objective.py', 'full', 'B2'),
 ('B2_EXECUTION', B/'core/modal_execution.py', 'lines_110_340_and_function_signatures_only', 'B2'),
 ('B2_CRITIC', B/'core/visible_modal_critic.py', 'full', 'B2'),
 ('B2_TABLE', B/'core/modal_finite_table.py', 'lines_1_122_and_function_signatures_only', 'B2'),
 ('B2_TRAINING', B/'research/mm4_training.py', 'full', 'B2'),
 ('B2_STAGE_B', B/'research/mm4_stage_b.py', 'lines_1_180_only', 'B2'),
 ('B2_FEES', B/'research/mm4_fees.py', 'full', 'B2'),
 ('B2_RECORDING', B/'core/modal_recording.py', 'full', 'B2'),
 ('B2_QVI', B/'vendor/qvi_batch.py', 'lines_143_203_261_330_and_definitions_only', 'B2'),
 ('B2_KERNEL', B/'vendor/natural400_kernel.py', 'full', 'B2'),
 ('B2_CE', B/'vendor/natural400_objective_adaptive_actor_native.py', 'lines_62_112_and_definitions_only', 'B2'),
 ('B2_ARCHIVE', B/'runner/mm4_archive.py', 'full', 'B2'),
 ('NATIVE_MANIFEST', N/'SOURCE_MANIFEST.json', 'manifest_structure_and_selected_members', None),
 ('SCALAR_WIRE', NC/'bin/ndu-finite-law-numeric.rs', 'full', 'NATIVE'),
 ('COVARIANCE_PROFILE', NC/'covariance_profile.rs', 'full', 'NATIVE'),
 ('COVARIANCE', NC/'covariance.rs', 'full', 'NATIVE'),
 ('WEIGHTED_MOMENTS', NC/'weighted_conditional_moments.rs', 'full', 'NATIVE'),
 ('FINITE_SENSITIVITY', NC/'finite_law_sensitivity.rs', 'full', 'NATIVE'),
 ('MULTINOISE_MANIFEST', M/'SOURCE_MANIFEST.json', 'manifest_structure_and_selected_members', None),
 ('MULTINOISE_PROFILE', M/'PROFILE.json', 'full', 'MULTINOISE'),
 ('MULTINOISE_C0', M/'rust/c0.rs', 'full', 'MULTINOISE'),
 ('MULTINOISE_WIRE', M/'rust/protocol.rs', 'full', 'MULTINOISE'),
 ('MULTINOISE_DYADIC', M/'rust/dyadic.rs', 'full', 'MULTINOISE'),
 ('MULTINOISE_PRIOR_REVIEW', E/'multinoise_native_20261227/independent_readback_actual_v1/ROOT_COMPLETE_REVIEW.json', 'full_prior_report_not_new_archive_execution', None),
 ('RUNTIME_MANIFEST', W/'SOURCE_MANIFEST.json', 'manifest_structure_and_selected_members', None),
 ('RUNTIME_ENVELOPE', W/'rust/src/runtime_envelope.rs', 'full', 'RUNTIME'),
 ('RUNTIME_WORKER', W/'rust/src/bounded_worker.rs', 'lines_1_267_only', 'RUNTIME'),
 ('RUNTIME_REQUEST_TYPES', W/'rust/src/research_contract.rs', 'lines_1_145_and_definitions_only', 'RUNTIME'),
 ('MAIN_EXECUTION_TYPES', TYPES/'execution_contract.rs', 'lines_205_385_only', None),
 ('MAIN_NUMERIC_PROFILES', TYPES/'numeric_profile.rs', 'lines_1_220_only', None),
 ('RUNTIME_PRIOR_REVIEW', E/'runtime_worker_20261227/typed_native_root_review_v1/RESULT.json', 'full_prior_report_not_new_execution', None),
 ('HIA_MANIFEST', E/'proofs_20261227/multinoise_c0_vjp_v1/sources/hia_manifest.json', 'full_saved_observation_not_live_refresh', None),
 ('HIA_BACKEND', H/'hia-backend-profile-observation.json', 'full_saved_observation_not_live_refresh', None),
 ('HIA_LANGUAGE_PAGE', H/'hia-language-observation.json', 'saved_first_page_only_next_cursor_present', None),
 ('POSITIVE_KERNEL', P/'source/positive_kernel.py', 'full', None),
 ('POSITIVE_DESIGN', P/'DESIGN_ZH.md', 'full', None),
 ('POSITIVE_RESULTS', P/'RESULTS_ZH.md', 'full_prior_report_not_new_execution', None),
 ('POSITIVE_EXPERIMENT', P/'source/experiment.py', 'lines_40_101_and_function_names_only', None),
 ('FINITE_HORIZON', BASE/'ndu_positive_kernel_finite_horizon_v1/error_bounds.py', 'full', None),
 ('FINITE_HORIZON_FEES', BASE/'ndu_positive_kernel_finite_horizon_v1/INTERFACE_AND_FEES_ZH.md', 'full', None),
 ('GAUSSIAN_CONSTANTS', BASE/'ndu_gaussian_proxy_remainder_v1/proxy_constants.py', 'full', None),
 ('GAUSSIAN_INTERFACE', BASE/'ndu_gaussian_proxy_remainder_v1/FINITE_HORIZON_INTERFACE_ZH.md', 'full', None),
 ('ACTION_CE_BOUNDS', BASE/'repo_audit_b2_action_ce_finite_horizon_v1/source/action_ce_error_bounds.py', 'full', None),
 ('ACTION_CE_INTERFACE', BASE/'repo_audit_b2_action_ce_finite_horizon_v1/INTERFACE_DESIGN_ZH.md', 'full', None),
 ('B2_RESULT', E/'four_modal_training_20261227/recovery_actual_v2r2/RESULT.original.json', 'selected_keys_counts_fee_and_routing_log_metadata_only', None),
 ('B2_PRIOR_ANALYSIS', E/'four_modal_training_20261227/recovery_actual_v2r2/RESULT_ANALYSIS_ZH.md', 'full_prior_analysis_not_recomputed', None),
 ('B2_TRANSPORT_REVIEW', E/'four_modal_training_20261227/recovery_actual_v2r2/RESULT_TRANSPORT_REVIEW.json', 'full_prior_report_not_new_archive_readback', None),
 ('B2_STAGE_A_RESULT', E/'four_modal_training_20261227/generation_A_actual_v2r1/RESULT.original.json', 'metadata_phase_refs_and_capture_locations_only', None),
]

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def descriptor(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}

def put(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    path = OUT/name
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    assert path.read_bytes() == raw
    return descriptor(path)

def git_blob_for(path):
    relative = path.relative_to(REPO).as_posix()
    result = subprocess.run(['git','--no-lazy-fetch','-C',str(REPO),'ls-tree',ANCHOR,'--',relative],
                            check=True,capture_output=True,timeout=20)
    rows = result.stdout.decode().splitlines()
    if len(rows)!=1:
        raise ValueError('Exact fixed-tree path required: '+relative)
    left, name = rows[0].split('\t',1)
    mode, kind, blob = left.split()
    if name != relative or kind!='blob':
        raise ValueError('Fixed-tree object kind/path differs')
    return {'commit':ANCHOR,'repository_relative_path':relative,'mode':mode,'blob':blob}

def table(manifest):
    data=json.loads(manifest.read_bytes())
    value=data.get('files',data.get('members'))
    if isinstance(value,dict): return value
    return {x.get('name',x.get('path')):x for x in value}

def build():
    roots={'B2':B,'NATIVE':N,'MULTINOISE':M,'RUNTIME':W}
    members={k:table(v/'SOURCE_MANIFEST.json') for k,v in roots.items()}
    sources=[]; checks=[]; syntax=[]; originals={}
    for identity,path,scope,manifest in SOURCES:
        raw=path.read_bytes(); originals[identity]=raw
        rec={'id':identity,**descriptor(path),'semantic_read_scope':scope,'line_count':len(raw.splitlines())}
        if path.is_relative_to(REPO):
            fixed=git_blob_for(path)
            actual=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            checks.append({'name':identity+'.fixed_git_blob','passed':actual==fixed['blob']})
            rec['fixed_git']=fixed
        if manifest:
            relative=path.relative_to(roots[manifest]).as_posix(); pin=members[manifest][relative]
            ok=pin['bytes']==len(raw) and pin['sha256']==sha(raw)
            checks.append({'name':identity+'.manifest_member','passed':ok})
            rec['source_manifest']={**descriptor(roots[manifest]/'SOURCE_MANIFEST.json'),'member':relative}
        if path.suffix=='.py':
            tree=ast.parse(raw,filename=str(path))
            syntax.append({'id':identity,'python_AST_parsed':True,'candidate_imported':False,
                           'definitions':[{'name':n.name,'line':n.lineno,'end_line':n.end_lineno}
                                          for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]})
        sources.append(rec)
    checks.append({'name':'all_original_source_bytes_unchanged_after_read',
                   'passed':all(path.read_bytes()==originals[identity] for identity,path,_,_ in SOURCES)})
    binding=json.loads(originals['B2_BINDING'])
    checks.append({'name':'B2_native_build_manifest_matches_actual_saved_manifest',
                   'passed':binding['binding']['build_source_manifest_sha256']==sha(originals['NATIVE_MANIFEST'])})
    result=json.loads(originals['B2_RESULT']); study=result['study']
    checks.append({'name':'B2_actual_saved_16_LINEARIZE_0_VJP','passed':study['native_LINEARIZE']==16 and study['native_VJP']==0})
    backend_outer=json.loads(originals['HIA_BACKEND'])
    backend=json.loads(backend_outer['result']['content'])
    checks.append({'name':'saved_HIA_backend_no_float_math_opcode',
                   'passed':not any(any(x in op for x in ('float','f64','tanh','exp','log','sqrt')) for op in backend['opcodes'])})
    checks.append({'name':'saved_HIA_backend_complete_page','passed':backend_outer['result']['next_cursor'] is None})
    assert all(x['passed'] for x in checks)

    put('SOURCE_PINS.json',{'schema':'ndu.hia-positive-native-source-pins.v1','fixed_repository_commit':ANCHOR,
                           'sources':sources,'semantic_scope_does_not_expand_from_hash_or_AST':True})
    put('READ_SCOPE.json',{'schema':'ndu.hia-positive-native-read-scope.v1','source_count':len(sources),
      'read_scope_is_per_source_id':True,'partial_semantic_files':[x['id'] for x in sources if not x['semantic_read_scope'].startswith('full')],
      'not_read_or_not_certified':['current live HIA catalog','complete HIA language pagination','whole production repository',
       'Gaussian THEORY_ZH and POSITIVE_DRIFT_BRIDGE_ZH full proofs','new root action-CE interval implementation',
       'large B2 journals/archives in this audit','new physical/model/target outputs','current Rust compile/CI',
       'Runtime bounded_worker tail after line 267','new positive-table numerical implementation'],
      'no_new_remote_read':True,'no_candidate_import':True,'no_candidate_or_numeric_execution':True})
    put('STATIC_CHECKS.json',{'schema':'ndu.hia-positive-native-static-checks.v1','passed':True,
       'identity_checks':checks,'identity_check_count':len(checks),'python_AST_count':len(syntax),'python_AST':syntax,
       'candidate_execution_count':0,'Rust_compile_count':0,'H_calls':0,'Git_ref_writes':0,
       'prior_actual_reports_are_not_new_reexecutions':True})
    put('SOURCE_AFTER.json',{'schema':'ndu.hia-positive-native-source-after.v1','all_unchanged':True,
                             'files':[{'id':identity,**descriptor(path)} for identity,path,_,_ in SOURCES]})
    source_ids={x['id']:x for x in sources}

    contract={
      'schema':'ndu.positive-table.native-port.design.v1','status':'DESIGN_ONLY_NOT_IMPLEMENTED_OR_EXECUTED',
      'new_profile':'ndu.native-positive-table.scalar.f64.v1.proposed',
      'baseline_source':source_ids['POSITIVE_KERNEL'],
      'intent':'Compute one fixed scalar finite drift game from supplied q, not integration or a hard-output graph.',
      'shape':{'spatial_dimension':1,'noise_dimension':1,'a_count':[2,257],'b_count':[2,129],
               'q':['b_count'],'a':['a_count'],'b':['b_count'],
               'matrix_order':'row-major [a_index,b_index]'},
      'new_bounded_domain':{'h':['2^-16','1'],'absolute_q_max':'4','absolute_a_b_max':'8',
                            'nu_rho_kappa_cost_rate':['0','8'],'root_bracket':['-4','4'],
                            'scope':'new profile subset, not a relaxation or full implementation of all old Python inputs'},
      'numeric_identity':{'word_format':'IEEE754 binary64 little-endian artifacts; 16-lowercase-hex scalars in control',
                          'h':'fixed exact F64 model word, no microsecond quantization','finite_domain':'all inputs finite; preserve signed zero',
                          'implicit_derivative_scope':'real finite mapping evaluated at returned F64 roots; not IEEE program AD',
                          'candidate_import_or_execution':False,'HIA_float_kernel':False,'Q24_Q32_substitution':False},
      'equations':{'energy':'q[j]+h*(-nu*tanh(a[i])^2-b[j]*a[i])',
                   'hard_score':'min_i max_j energy[i,j]',
                   'soft_temperature_a':'h^2/(100*log(a_count))','soft_temperature_b':'h^2/(100*log(b_count))',
                   'soft_score':'-tau_a*log(sum_i exp(-tau_b*log(sum_j exp(energy[i,j]/tau_b))/tau_a)) using shifted forms',
                   'root':'(1+h*rho)*y+h*kappa*y^3=score','output':'raw_root-h*cost_rate'},
      'hard_tie':{'rule':'first numeric-equal max in each row, then first numeric-equal minimum row; no isclose',
                  'derivative':'saved selector branch q derivative only; does not claim all directional derivatives or a real winner certificate'},
      'root_method':{'iterations':64,'midpoint_update':'same declared reference update and final midpoint',
                     'raw_root_retained_directly':True,'ordinary_F64_residual_is_real_interval_certificate':False,
                     'reject_outside_fixed_bracket':True},
      'sum_and_math_contract':{'summation_order_must_be_frozen':True,'Rust_sum_equals_Python_fsum_assumed':False,
                               'compiler_target_libm_FMA_policy_must_be_bound':True,'soft_underflow_zero':'retain and report, not a strict positive real-mass certificate',
                               'silent_post_normalization':False},
      'VJP':{'inputs':['soft_seed','hard_seed'],'outputs':['q_bar_soft[b_count]','q_bar_hard[b_count]','q_bar_sum[b_count]'],
              'soft':'soft_seed * sum_i outer[i]*conditional[i,j] / soft_root_slope',
              'hard':'hard_seed / hard_root_slope at saved selected b index, zero elsewhere',
              'not_implemented_in_v1':['a','b','h','sigma','nu','rho','kappa','cost_rate','Gaussian integration','upstream model','hard codec'],
              'fee':'fixed here; if a later version requests fee bars it must add the actual fee chain once'},
      'source_and_request_bindings':['protocol/source/binary/compiler/profile manifest digests','operation/generation/idempotency key/host scope',
                                    'all original array lengths/SHA/layout','upstream q-producer and law identity','fixed control-domain identity',
                                    'fee policy identity','explicit optional integration certificate identity (absence does not become zero error)'],
      'wire':{'new_namespace_required':True,'commands':['HELLO','TABLE_FORWARD','TABLE_VJP_Q','QUIT'],
              'control_line_cap_bytes':32768,'session_command_cap':32,'forward_cap':8,'private_primal_handle_cap':8,
              'VJP_per_handle':1,'same_session_and_request_binding':True,'automatic_retry':False,
              'old_scalar_multinoise_Learned22_tag_accepted':False},
      'artifacts':{'inputs':['q.f64le','a.f64le','b.f64le','request.original.json'],
                   'forward':['energies.f64le','conditional_weights.f64le','hard_rows.f64le','soft_rows.f64le','outer_weights.f64le',
                              'gradient_score.f64le','gradient_output.f64le','row_argmax_indices.u32le','forward.original.json'],
                   'scalar_return':['hard_score','soft_score','raw_hard_root','raw_soft_root','hard_output','soft_output',
                                    'root_bracket_endpoints','ordinary_residuals','root_slopes','temperatures','active_a_b','weight_sums','underflow_counts'],
                   'vjp':['q_bar_soft.f64le','q_bar_hard.f64le','q_bar_sum.f64le','vjp.original.json'],
                   'maximum_two_matrix_bytes':530448,'single_array_cap_bytes':1048576,'session_raw_cap_bytes':33554432,
                   'complete_array_readback_before_scientific_success':True,'inline_large_array_JSON':False},
      'resources_proposed_not_measured':{'worker_CPU_soft_hard_seconds':[20,25],'worker_wall_seconds':30,
                                        'worker_AS_bytes':134217728,'normal_wall_seconds':90,'normal_cpus':1,
                                        'normal_memory_bytes':268435456,'normal_stdout_stderr_caps_each_bytes':1048576,
                                        'archive_cap_bytes':67108864,'success_under_budget_proved':False},
      'admission_and_success':['real authorization plus new registered worker profile',
                               'full originals retained before post-return numerical rejection',
                               'normal terminal observed exit0 plus matching RuntimeReceipt/DENY_ALL',
                               'source-after, result catalog, requested/returned/recorded/durable counters',
                               'matching close/readback marker and complete physical original arrays',
                               'whole archive SHA and every member size/SHA/CRC/EOF'],
      'certificates_kept_on_host':['Gaussian integration and derivative/domain enclosures','exact fees and units',
                                   'Gaussian proxy/model-difference budget','finite-horizon complete-state kernel certificates',
                                   'fixed policy raw-log normalization and strict action-CE intervals'],
      'authority':'DENY_ALL','model_target_media_encoder_operations':0,'execution_authorized_by_this_design':False}
    put('PORT_CONTRACT.json',contract)

    plan={'schema':'ndu.hia-positive-native-port-plan.v1','status':'SOURCE_DESIGN_ONLY',
      'new_files_only':True,'frozen_sources_modified':False,
      'implementation_units':[
       {'new_file':'positive_table_contract.rs','new_APIs':['PositiveTableRequest::validate','ArrayRef::validate'],
        'reuse_pattern':['RUNTIME_REQUEST_TYPES'],'must_change':['new request enum/profile, not ModelVariant::Learned22','new exact shapes and admitted domain'],
        'not_reused':['old model parameter-count admission','CPU/N7 or T4 environment identity']},
       {'new_file':'positive_table.rs','new_APIs':['forward(&TableInput)->TablePrimal','vjp_q(&IssuedPrimal,soft_seed,hard_seed)->TableBars'],
        'reference':['POSITIVE_KERNEL'],'reuse_pattern':['MULTINOISE_C0 for finite-result checks only'],
        'must_change':['finite table energy/logsumexp, not a 2m stencil','retain raw roots and all actual array values']},
       {'new_file':'positive_table_wire.rs','new_APIs':['HELLO','TABLE_FORWARD','TABLE_VJP_Q','QUIT'],
        'reuse_pattern':['MULTINOISE_WIRE'],'must_change':['new namespace','artifact catalog rather than large inline arrays','bounded private context issuer']},
       {'new_file':'positive_table_runtime.rs','new_APIs':['prepare_positive_table','execute_positive_table','join_positive_table_return'],
        'reuse_pattern':['RUNTIME_ENVELOPE','MAIN_EXECUTION_TYPES'],'must_change':['new explicit authority registration and artifact admission','do not weaken existing worker restriction']},
       {'new_file':'positive_table_readback.py','new_APIs':['admit_complete_positive_table_return'],
        'reuse_pattern':['B2_RECORDING','B2_ARCHIVE'],'must_change':['new profile bounds and catalog schema','typed/full F64 readback and unknown/failed frontier semantics']},
       {'new_file':'hia_float_profile_and_lowering','status':'separate future work; no implementation or runtime endpoint claimed',
        'missing':['F64 numeric profile','transcendentals/root and rounding semantics','actual arithmetic opcodes/lowering','tensor ABI and bounds','backend numerical qualification'],
        'forbidden_shortcut':'u64 bit carrier does not implement floating arithmetic'}],
      'ordered_gates':['freeze new source/profile/domain','compile isolated real Rust without old source mutation',
                        'run finite synthetic qualification under separate explicit authorization','read all returns and archives',
                        'bind input q plus independent integration/error certificates','only then consider runtime registration or mathematical tree composition'],
      'performed_gates':['local existing-source hashing','selected fixed-tree blob comparison','Python AST-only','document and contract writing']}
    put('PORT_IMPLEMENTATION_PLAN.json',plan)

    cases=[
      ('P01','One small supplied-q hard/soft table','independent scalar real-formula reference; record actual arrays and roots'),
      ('P02','Largest admitted 257x129 table','all artifacts bounded and read back; no line-cap overflow; true resource timing retained'),
      ('P03','Hard ties including signed zero','numeric equality/first-index rule and saved selected-root word, not all directional derivatives'),
      ('P04','nu=rho=kappa=cost=0','no-risk and linear-inverse boundary; all ordinary words retained'),
      ('P05','Soft q-only VJP','independent formula and limited predeclared directional checks; no claim about unrequested parameter gradients'),
      ('P06','Hard selector q-only VJP away from ties and explicit tie fixture','selected-branch semantics only; fixed control arrays'),
      ('P07','Invalid finite/domain/bracket/shape/profile','preserve rejection raw bytes and zero undispatched computation; no clipping'),
      ('P08','Wrong/replayed/cross-session primal handle','reject without forwarding old factors; retain actual counters'),
      ('P09','Soft underflow and nonfinite returned intermediate','underflow report vs fatal nonfinite; no hidden renormalization'),
      ('P10','Return write/fsync/readback/close failures','returned vs recorded vs durable do not collapse; matching normal/receipt required'),
      ('P11','Missing/truncated/tampered artifact or archive member','full bytes/SHA/CRC/EOF reject; original failed producer remains failed'),
      ('P12','No integration certificate or incomplete state/support coverage','numeric table may be returned but mathematical tree/CE certificate is refused')]
    put('ACCEPTANCE_MATRIX.json',{'schema':'ndu.positive-table-acceptance.design.v1','status':'ALL_CASES_NOT_EXECUTED',
      'cases':[{'id':i,'new_fixture':name,'acceptance':condition,'actual_count':0} for i,name,condition in cases],
      'finite_difference_count_not_yet_frozen':True,'wire_call_count_not_yet_frozen':True,
      'no_run_request_created':True,'old_test_matrix_or_tolerances_modified':False,
      'model_target_native_or_candidate_execution_in_this_audit':False,
      'implementation_must_freeze_counts_before_first_qualification':True})

    a=json.loads(originals['B2_STAGE_A_RESULT']); phase=a['study']['phase_references']['baseline_generation']
    logs=[]
    for name in ('baseline','shared'):
        for i,row in enumerate(study[name]['local_objectives']):
            logs.append({'stage':name,'row_index':i,'JSON_pointer':f'/study/{name}/local_objectives/{i}/routing_log_words',
                         'saved_projection':row['routing_log_words'],
                         'not_pre_target_critic_values':True})
    put('B2_PRETARGET_WORD_LOCATORS.json',{
      'schema':'ndu.b2.saved-pretarget-word-locators.v1','metadata_only_no_new_target_or_remote_read':True,
      'stage_A_original':source_ids['B2_STAGE_A_RESULT'],
      'phase_original_reference':phase,'handoff_label':a['study']['handoff_label'],'handoff_receipt':a['study']['handoff_receipt'],
      'source_field_locations':{'critic_values':'live_handoff.rows[i].critic_return.values, F64 shape (1,5)',
                               'policy':'live_handoff.rows[i].policy_return.policy, F64 shape (5,)',
                               'log_policy':'live_handoff.rows[i].policy_return.log_policy, F64 shape (5,)',
                               'individual_return_labels':['modal.visible_critic:return','modal.visible_policy:return']},
      'local_full_typed_critic_five_values_confirmed':False,'local_journal_expansion_performed':False,
      'B2_summary_original':source_ids['B2_RESULT'],'summary_log_word_projections':logs,
      'scope':'Original pointers and available projections only. No reconstruction of critic values from policy/logs or use of true action values as critic.'})

    members_out=[descriptor(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.name not in ('HANDOFF.json','DELIVERY_MANIFEST.json')]
    manifest=put('DELIVERY_MANIFEST.json',{'schema':'ndu.hia-positive-native-delivery.v1','files':members_out,
                                        'file_count':len(members_out),'total_bytes':sum(x['bytes'] for x in members_out)})
    handoff=put('HANDOFF.json',{'schema':'ndu.hia-positive-native-handoff.v1','status':'COMPLETE_SOURCE_AUDIT_AND_DESIGN_ONLY',
      'root':str(OUT),'repository_anchor':ANCHOR,'delivery_manifest':manifest,
      'source_files_identity_checked':len(sources),'identity_checks_passed':len(checks),'python_AST_only':len(syntax),
      'key_findings':['B2 actual saved 16 LINEARIZE and 0 native VJP; nonlinearity/CE/state/fees remain host',
                      'separate existing multi-noise Rust F64 worker is not the positive-table or B2 law ABI',
                      'saved HIA backend is integer/bool/byte only, not current live evidence of F64 support',
                      'new concrete supplied-q positive-table native/runtime contract; no implementation/compile/execution claimed',
                      'Gaussian/finite-horizon/action-CE exact certificates remain separate; one inverse factor and outside fees coefficient one'],
      'unchanged_originals':True,'remote_calls':0,'candidate_imports':0,'numeric_runs':0,'Rust_runs':0,'Git_ref_writes':0,
      'next_implementation':'new positive_table_contract/engine/wire/runtime/readback modules after explicit source freeze',
      'scope_limit':'No new full IEEE, hard-codec-gradient, current-main CI, live-HIA, whole B2 archive, or full Gaussian proof claim.'})
    directory_fd=os.open(OUT,os.O_RDONLY)
    try:os.fsync(directory_fd)
    finally:os.close(directory_fd)
    print(json.dumps({'passed':True,'handoff':handoff,'manifest':manifest,'source_count':len(sources),
                      'identity_checks':len(checks),'AST_count':len(syntax)},sort_keys=True))

if __name__=='__main__':
    build()
