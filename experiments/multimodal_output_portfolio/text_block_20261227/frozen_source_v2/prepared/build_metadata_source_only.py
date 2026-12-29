"""Freeze text/source identities only. Never import or evaluate candidate modules."""
import ast,difflib,hashlib,json,operator
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'source'; EXECUTION=ROOT/'execution'
REMOTE='/home/qian-qi/work/ndu-text-block-development-n2-29c21622-20261226-v2'

def rawpin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def pin(p):return rawpin(p.read_bytes())
def save(p,v):
    raw=(json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
    with p.open('xb') as f:f.write(raw)
    return rawpin(raw)
def const(n):
    if isinstance(n,ast.Constant):return n.value
    if isinstance(n,(ast.Tuple,ast.List)):return [const(x) for x in n.elts]
    if isinstance(n,ast.Dict):return {const(k):const(v) for k,v in zip(n.keys,n.values)}
    if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):return -const(n.operand)
    if isinstance(n,ast.BinOp) and type(n.op) in (ast.LShift,ast.RShift,ast.Add,ast.Sub,ast.Mult,ast.Pow):
        return {ast.LShift:operator.lshift,ast.RShift:operator.rshift,ast.Add:operator.add,
                ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Pow:operator.pow}[type(n.op)](const(n.left),const(n.right))
    raise TypeError('Metadata literal-only expression: '+ast.dump(n))
def literal_assign(path,name):
    for n in ast.parse(path.read_text()).body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets):
            return const(n.value)
    raise KeyError(name)

def main():
    c=SOURCE/'research/tb2_contract.py';counts=SOURCE/'research/tb2_counts.py'
    resources=literal_assign(c,'RESOURCES');semantic=literal_assign(c,'SEMANTIC_COUNTS')
    expected=literal_assign(counts,'EXPECTED')
    for mode,n in [('direct_T',2),('paid_state_T',8)]:
        for label in ('missing','input','initial','terminal_state','terminal_composed','block_forward','block_validate','compose','hard_check'):
            expected['T_'+mode+'_'+label]=n
    for label in ('routing_state','routing_readout','kernel_actor_features','innovation','event_cdf','driven'):
        expected['T_paid_state_T_'+label]=8
    expected['T_paid_state_T_physical_tick']=128
    snapshot=literal_assign(counts,'SNAPSHOT_BREAKDOWN')
    assert sum(expected.values())==1208 and sum(snapshot.values())==647
    assert 2*1208+647==3063 and 3063+2==3065
    dep=json.loads((ROOT/'DEPENDENCIES.json').read_text())
    original_public=ROOT/'input_audit/PRIVATE_DESCRIPTOR_ADMISSION.public.json.original'
    dep['source/bindings/PRIVATE_DESCRIPTOR_ADMISSION.original.json']={
        **pin(original_public),'origin':str(original_public),'arithmetic_modified':False}
    for rel,p in dep.items():assert pin(ROOT/rel)=={k:p[k] for k in ('bytes','sha256')}
    ce_old=ROOT.parent/'root_adaptive_actor_published_v1/source/natural400_objective_adaptive_actor_native.py'
    fragments={}
    for name in ('_ce','_context','_step_record'):
        def part(p):
            text=p.read_text();node=next(n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name==name)
            return ast.get_source_segment(text,node).encode()
        before=part(ce_old);after=part(SOURCE/'research/tb2_ce.py')
        assert before==after;fragments[name]=rawpin(before)
    save(SOURCE/'SOURCE_PINS.json',{'schema':'ndu.text-block.source-pins.v2','literal_inherited':dep,
        'CE_function_bodies':{'original':str(ce_old),'original_identity':pin(ce_old),'fragments':fragments},
        'range_target_source':pin(ROOT/'input_audit/range_target_release.py.original'),
        'target_metadata_source':pin(original_public),
        'scope':'Exact byte/source identity and bounded static parsing, not an import or numerical test.'})
    protocol={'schema':'ndu.text-block.protocol.v2','profile':literal_assign(c,'PROFILE'),
        'profile_root':REMOTE,'resources':resources,'named_calls':expected,'semantic_counts':semantic,
        'snapshot_breakdown':snapshot,'successful_counts':{'named_calls':1208,'snapshots':647,'captures':3063,'events':2,'frames':3065},
        'environment_discovery_sha256':pin(SOURCE/'bindings/SCIPY_ENVIRONMENT_DISCOVERY.original.json')['sha256'],
        'frozen_candidate_order':['base_static','zero_T_static','zero_T_dynamic','shared_T_static','shared_T_dynamic','strong_direct_T'],
        'fixed_rows':[0,1],'all_rows_previously_exposed_development':True,'old_Stop_observations_excluded_by_identity':True,
        'old_owner_parameter_words':829287,'new_T_parameter_words_per_owner':6392,
        'original_parameters_updated':False,'new_T_zero_initializations':1,'new_T_LP_calls':2,
        'DP_LP_are_supervised_proposals_not_NDU_or_hard_codec_gradients':True,
        'initial_bundle_seal_before_scientific_text_targets':12,
        'final_bundle_seal_before_remaining_scientific_targets':12,
        'actual_target_descriptors':2,'actual_target_payload_reads':8,'operator_target_staging_IO_is_separate':True,
        'fresh_C0_LINEARIZE':8,'fresh_C0_VJP':0,'old_handle_reuse':False,
        'new_initial_four_head_forwards':10,'new_QVI_ticks':128,
        'candidate12_reuse_this_run_fixed_state_and_head':True,'candidate12_have_new_T_and_actual_codec':True,
        'full_actual_hard_outputs_required':96,'new_encoder_calls':0,'new_FD':0,'new_global_VJP':0,
        'native_original_callbacks':{'worker_start':2,'HELLO_LINEARIZE_QUIT_request_return':20,'terminal':1,'scalar_request_return':16,'total':39},
        'budget_scope':{'normal':'one300s process tree / 1CPU quota / 2GiB memory controller',
            'child_work':'180s includes fixed scientific calls, recorder and complete typed readback',
            'child_wait':240,'child_CPU_soft_hard':[190,200],'native_CPU_soft_hard':[20,25],
            'CPU_limits_are_per_process_not_a_claim_of_additive_shared_limit':True,
            'exact_primitive_resource_receipts_and_wall_CPU_memory_IO_separately_recorded':True},
        'fee_scope':{'original_PRICE_and_psi_unchanged':True,'T_new_normative_units':1,
            'not_hardware_calibrated':True,'root_extra_once':True,'actual_full_tree_work_not_single_path_tariff':True,
            'Direct_same_capacity_and_upper_budget_can_use_less':True},
        'no_automatic_retry':True,'no_automatic_adoption':True,'candidate_gain_not_required_for_complete_experiment':True}
    save(SOURCE/'PROTOCOL.json',protocol)
    # Preserve the actual source-only change that fixes the inherited Range ABI.
    diff=''
    for name in ('tb2_inputs.py','tb2_targets.py'):
        a=ROOT/'pre_freeze'/(name+'.before_range_abi');b=SOURCE/'research'/name
        diff+=''.join(difflib.unified_diff(a.read_text().splitlines(True),b.read_text().splitlines(True),
             fromfile='pre_freeze/'+a.name,tofile='source/research/'+name))
    (ROOT/'RANGE_TARGET_ABI_ONLY.patch').write_text(diff)
    source_files={str(p.relative_to(SOURCE)):pin(p) for p in sorted(SOURCE.rglob('*')) if p.is_file()}
    sm=save(SOURCE/'SOURCE_MANIFEST.json',{'schema':'ndu.text-block.source-manifest.v2','files':source_files})
    observed=json.loads((SOURCE/'bindings/OBSERVED_MANIFEST.original.json').read_text())
    emb=json.loads((SOURCE/'bindings/EMBEDDING_MANIFEST.original.json').read_text())
    targets=json.loads((ROOT/'TARGET_PREPARATION_PLAN.json').read_text())
    inp=REMOTE+'/input'
    binding={'schema':'ndu.text-block.input-binding.v2','profile':protocol['profile'],
        'source_manifest_sha256':sm['sha256'],
        'development_exposure':{'all_16_previously_exposed':True,'selected_original_ordinals':[0,1],'not_new_holdout':True,'reward_based_filtering':False},
        'encoder_authority':{'normal_job':literal_assign(c,'ENCODER_JOB'),'source_commit':literal_assign(c,'ENCODER_COMMIT'),
            'successful_full_archive_previously_verified_by_root':True},
        'owner_authority':{'normal_job':literal_assign(c,'OWNER_ORIGIN_JOB'),'result_sha256':literal_assign(c,'OWNER_ORIGIN_RESULT_SHA'),
            'successful_full_archive_previously_verified_by_root':True},
        'owner_npz':{'path':'/home/qian-qi/work/ndu-missing-text-hard-head-29c21622-20261226-v2/first_hard_text_q1/science/OWNER_shared_all_paths.npz',**literal_assign(c,'OWNER_NPZ')},
        'kernel_npz':{'path':'/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2/first_qualification_q1/science/N2_INPUT_WORDS.npz',**literal_assign(c,'KERNEL_NPZ')},
        'kernel_members':['kernel_weight','kernel_bias'],'observed_files':[],'embedding_files':[],
        'target_rows':targets['target_binding_rows'],
        'operator_preparation':{'scope':'outside_scientific_target_gate',
            'record':{'path':'PENDING_ROOT_ORIGINAL_OPERATOR_PREPARATION_RECORD','bytes':'PENDING_ACTUAL_BYTES','sha256':'PENDING_ACTUAL_SHA256'},
            'target_descriptor_reads':'PENDING_ACTUAL_COUNT_AT_LEAST_2','target_payload_reads':'PENDING_ACTUAL_COUNT_AT_LEAST_8',
            'target_values_used_for_selection':False}}
    for i in (0,1):
        binding['observed_files'].append([{'path':inp+'/observed/%02d/%d.raw'%(i,m),
            **{k:observed['rows'][i]['inputs'][m][k] for k in ('bytes','sha256')}} for m in range(4)])
        binding['embedding_files'].append([{'path':inp+'/embeddings/%02d_%d.f32'%(i,m),
            **{k:emb['rows'][i]['modalities'][m]['file'][k] for k in ('bytes','sha256')}} for m in range(4)])
    save(EXECUTION/'ROOT_COHORT_INPUT_BINDING.template.json',binding)
    required=('source_full_readback_passed','original_owner_success_verified','original_encoder_success_verified',
        'cohort_exposure_and_exclusion_verified','all_public_input_words_staged_verified','target_preparation_io_disclosed',
        'environment_discovery_verified','native_binary_previous_success_verified','strict_actual_hard_acceptance_independent')
    publication={'schema':'ndu.text-block.publication.v2','commit':'PENDING_ROOT_PUBLICATION','tree':'PENDING_ROOT_TREE',
        'source_manifest_sha256':sm['sha256'],'executor_manifest_sha256':'PENDING_EXECUTOR_MANIFEST',
        'authorize_once':'first_t_block_q1','cohort_binding_sha256':'PENDING_ACTUAL_COHORT_BINDING_SHA256',
        'environment_discovery_sha256':protocol['environment_discovery_sha256'],'new_compile_runs':0,
        'automatic_retry':False,'automatic_adoption':False,**{k:True for k in required}}
    save(EXECUTION/'ROOT_PUBLICATION.template.json',publication)
    save(EXECUTION/'PLAN.json',{'schema':'ndu.text-block.execution.v2','source_manifest_sha256':sm['sha256'],
        'profile_root':REMOTE,'science_entry':'runner/run_text_block.py','resources':resources,
        'one_normal_one_child_only':True,'create_only':True,'expected_counts':protocol['successful_counts'],
        'source_preparation_is_not_scientific_execution':True,'automatic_retry':False,'automatic_adoption':False})
    ef={str(p.relative_to(EXECUTION)):pin(p) for p in sorted(EXECUTION.rglob('*')) if p.is_file()}
    em=save(EXECUTION/'EXECUTOR_MANIFEST.json',{'schema':'ndu.text-block.executor-manifest.v2','files':ef})
    request={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-S','-B',REMOTE+'/execution/execute_text_block.py',
        '--source',REMOTE+'/source','--executor',REMOTE+'/execution','--output',REMOTE+'/first_t_block_q1',
        '--publication',REMOTE+'/ROOT_ACTUAL_PUBLICATION.json','--cohort-binding',REMOTE+'/ROOT_COHORT_INPUT_BINDING.json',
        '--source-manifest',sm['sha256'],'--executor-manifest',em['sha256'],
        '--published-commit','PENDING_ROOT_PUBLICATION','--publication-sha256','PENDING_ACTUAL_PUBLICATION_SHA256',
        '--cohort-binding-sha256','PENDING_ACTUAL_COHORT_BINDING_SHA256'],
        'cwd':REMOTE,'idempotency_key':'ndu-text-block-development-n2-first-q1-29c21622-20261226-v2',
        'timeout_seconds':300,'cpu_quota_percent':100,'memory_max_bytes':2<<30,'nice':15}
    save(ROOT/'PENDING_SCIENCE_REQUEST.json',request)
    # No candidate imports: compile() only parses code into discarded code objects.
    ast_rows=[]
    for folder in (SOURCE,EXECUTION):
        for p in sorted(folder.rglob('*.py')):
            raw=p.read_bytes();ast.parse(raw,filename=str(p));compile(raw,str(p),'exec',dont_inherit=True)
            ast_rows.append({'path':str(p.relative_to(ROOT)),**rawpin(raw),'AST_and_compile_only':True})
    report={'schema':'ndu.text-block.local-static.v2','passed':True,'source_manifest':sm,'executor_manifest':em,
        'source_payload_files':len(source_files),'executor_payload_files':len(ef),'python_files':ast_rows,
        'literal_dependency_count':len(dep),'exact_inherited_CE_functions':fragments,
        'count_integer_checks':protocol['successful_counts'],'candidate_imports':0,'scientific_calls':0,
        'new_target_bodies_read':0,'is_ROG_static':False,'remote_environment_or_science_success_claimed':False}
    save(ROOT/'LOCAL_STATIC_REPORT.json',report)
    packet={'schema':'ndu.text-block.complete-source-packet.v2','profile_root':REMOTE,
        'source_manifest':sm,'executor_manifest':em,
        'source_files':{str(p.relative_to(SOURCE)):p.read_text() for p in sorted(SOURCE.rglob('*')) if p.is_file()},
        'executor_files':{str(p.relative_to(EXECUTION)):p.read_text() for p in sorted(EXECUTION.rglob('*')) if p.is_file()},
        'pending_science_request':request,'source_only':True,'scientific_calls':0}
    packet_pin=save(ROOT/'SOURCE_PACKET.json',packet)
    print(json.dumps({'packet':packet_pin,'source_manifest':sm,'executor_manifest':em,
        'AST':len(ast_rows),'source_payload':len(source_files),'executor_payload':len(ef),'scientific_calls':0},sort_keys=True))

if __name__=='__main__':main()
