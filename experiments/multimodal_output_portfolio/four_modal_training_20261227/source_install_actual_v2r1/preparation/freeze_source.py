"""Create-only source/AST freeze; never imports a candidate or opens data."""
import ast
import hashlib
import json
import operator
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REMOTE='/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r1'
WORKSPACE=ROOT.parent

def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def encoded(value):return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
def put(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(raw)
    if path.read_bytes()!=raw:raise ValueError('Complete create-only metadata write')
    return identity(raw)
def save(path,value):return put(path,encoded(value))

# Only literal declarations and bounded arithmetic on small configuration
# constants are interpreted. No candidate function/import/code is executed.
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,
     ast.Div:operator.truediv,ast.LShift:operator.lshift}
def literal(node,names):
    if isinstance(node,ast.Constant):return node.value
    if isinstance(node,ast.Name):return names[node.id]
    if isinstance(node,(ast.List,ast.Tuple)):
        seq=[literal(x,names) for x in node.elts]
        return tuple(seq) if isinstance(node,ast.Tuple) else seq
    if isinstance(node,ast.Dict):return {literal(k,names):literal(v,names) for k,v in zip(node.keys,node.values)}
    if isinstance(node,ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](literal(node.left,names),literal(node.right,names))
    raise ValueError('No arbitrary candidate expression execution: '+ast.dump(node))

def main():
    declarations={}
    for node in ast.parse((ROOT/'source/research/mm4_contract.py').read_text()).body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            name=node.targets[0].id
            if name=='GAIN_MARGIN':continue
            declarations[name]=literal(node.value,declarations)
    matrix=declarations['SCIENCE_MATRIX'];resources=declarations['RESOURCES']
    assert matrix['stage_A_calls']+matrix['stage_B_calls']==3887
    phases={'inputs':{'stage':'A','kind':'training','calls':74,'snapshots':2,'native_callbacks':0,'logical_callbacks':152},
      'baseline_generation':{'stage':'A','kind':'full','split_role':'generation_only','calls':1028,'snapshots':158,'native_callbacks':0,'logical_callbacks':2216},
      'targets':{'stage':'B','kind':'training','calls':22,'snapshots':3,'native_callbacks':0,'logical_callbacks':49},
      'baseline_score':{'stage':'B','kind':'full','split_role':'score_saved','calls':463,'snapshots':9,'native_callbacks':39,'logical_callbacks':976},
      'training':{'stage':'B','kind':'training','calls':59,'snapshots':51,'native_callbacks':0,'logical_callbacks':171},
      'shared':{'stage':'B','kind':'full','calls':1491,'snapshots':164,'native_callbacks':39,'logical_callbacks':3187},
      'direct':{'stage':'B','kind':'direct','calls':749,'snapshots':97,'native_callbacks':0,'logical_callbacks':1597},
      'summary':{'stage':'B','kind':'training','calls':1,'snapshots':1,'native_callbacks':0,'logical_callbacks':5}}
    assert sum(x['calls'] for x in phases.values())==3887
    assert sum(x['logical_callbacks'] for x in phases.values())==8353
    assert all(x['logical_callbacks']==2*x['calls']+x['snapshots']+x['native_callbacks']+2 for x in phases.values())
    original=json.loads((ROOT/'INHERITED_SOURCE_COLLECTION.json').read_text())
    retention=json.loads((ROOT/'RETENTION_SOURCE_INHERITANCE.json').read_text())
    inherited=[]
    for row in original['files']:
        dest=row['destination'];raw=(ROOT/dest).read_bytes();prior=Path(row['original_path']).read_bytes()
        if raw!=prior or identity(raw)!={k:row[k] for k in ('bytes','sha256')}:raise ValueError(dest)
        inherited.append({'member':dest,'origin':row['original_path'],**identity(raw)})
    support=WORKSPACE/'runtime_hia_text_block_producer_v3r2/source/vendor/actor72_support.py'
    if support.read_bytes()!=(ROOT/'source/vendor/actor72_support.py').read_bytes():raise ValueError('Original support')
    inherited.append({'member':'source/vendor/actor72_support.py','origin':str(support),**identity(support.read_bytes())})
    for row in retention['members']:
        raw=(ROOT/'source'/row['member']).read_bytes()
        if raw!=Path(row['original_path']).read_bytes() or identity(raw)!={k:row[k] for k in ('bytes','sha256')}:raise ValueError(row['member'])
        inherited.append({'member':'source/'+row['member'],'origin':row['original_path'],**identity(raw)})
    receipt=json.loads((ROOT/'source/bindings/ROOT_PUBLIC_INPUT_REVIEW.original.json').read_text())
    if identity((ROOT/'source/bindings/ROOT_PUBLIC_INPUT_REVIEW.original.json').read_bytes())!={
        'bytes':18238,'sha256':'c12206ba14ec460a0a4a0a4aa1728640e99d1ac77a35aa461d75b191b27c4e02'}:raise ValueError('Actual public receipt')
    protocol={'schema':'ndu.modal4.protocol.v2','profile':declarations['PROFILE'],
        'science_matrix':matrix,'resources':resources,'phases':phases,
        'logical_callbacks_total':8353,'stage_A_logical_callbacks':2368,'stage_B_logical_callbacks':5985,
        'logical_callbacks_include_per_phase_admission_and_final_ledger':2,
        'physical_segment_and_frame_counts':'Report actual complete counts; do not equate with logical records.',
        'control_order':['A initial192 generation and close','R independent saved graph and192 readback',
                         'root controlled desktop target transfer','B restored score/train/shared192/Direct128'],
        'first_target_release_preceded_by_only_initial192':True,
        'later320_are_post_supervision_development':True,
        'retention_pure8_actual_success_required_before_A':True,
        'no_automatic_next_stage_retry_or_adoption':True,
        'whole_original11_core_and_original_vendor_implementations_unchanged':True,
        'normative_modal_fee_units':{'whole_modal_block':1,'critic':1,'measured_hardware_calibration':False},
        'finite_training':{'shared_named_calls':41,'independent_Direct_named_calls':18,
          'simultaneous_updates_each':1,'step_numerator':1,'step_denominator':16,
          'output_parameter_capacity_each':16120,'extra_shared_drive_words':20,'extra_shared_critic_words':115,
          'training_compute_identical_claimed':False,'global_gradient_claimed':False,
          'T_numeric_surrogates_are_actual_hard_objective_gradients':False},
        'evaluation':{'menus':50,'fixed_same_mask_across_contexts':True,'saved_F64_CE_non_decrease':True,
          'saved_F64_NDU_strict_gain_threshold':'1/16777216','strict_real_IEEE_certificate':False,
          'incumbent_retained_if_no_admissible_candidate':True,'new_unseen_population_claim':False},
        'whole_body_targets_are_desktop_only_before_root_post_A_R_transfer':True,
        'R_metadata_resources_separate_from_A_plus_B_work':True,
        'all_resources_are_upper_bounds_not_measured_usage_or_completion_guarantees':True}
    save(ROOT/'source/PROTOCOL.json',protocol)
    put(ROOT/'source/THEORY_AND_EXECUTION_ZH.md',(ROOT/'IMPLEMENTATION_CONTRACT_ZH.md').read_bytes())
    save(ROOT/'source/INHERITANCE_PINS.json',{'schema':'ndu.modal4.original-source-inheritance.v2',
        'members':inherited,'retention_source_manifest_sha256':retention['source_manifest_sha256'],
        'candidate_imports':0,'candidate_scientific_calls':0,'actual_qualification_is_separate':True})
    static=[]
    for folder in ('source','execution'):
        for p in sorted((ROOT/folder).rglob('*.py')):
            raw=p.read_bytes();tree=ast.parse(raw,filename=str(p));compile(tree,str(p),'exec')
            static.append({'path':p.relative_to(ROOT).as_posix(),**identity(raw),'AST_and_compile_only':True})
    source_files={p.relative_to(ROOT/'source').as_posix():identity(p.read_bytes())
        for p in sorted((ROOT/'source').rglob('*')) if p.is_file()}
    if not 1<=len(source_files)<=192 or any(x['bytes']>1<<20 for x in source_files.values()):raise ValueError('Source bounds')
    sm=save(ROOT/'source/SOURCE_MANIFEST.json',{'schema':'ndu.modal4.source-manifest.v2','files':source_files})
    stage_outputs={'A':REMOTE+'/first_generation_q1','B':REMOTE+'/first_training_q1'}
    plan={'schema':'ndu.modal4.execution-plan.v2','root':REMOTE,'source_manifest_sha256':sm['sha256'],
        'stream_bytes_each':resources['stream_bytes_each'],'stages':{
            stage:dict(resources['stage_'+stage],output=stage_outputs[stage]) for stage in ('A','B')},
        'independent_A_readback':dict(resources['independent_A_readback'],output=REMOTE+'/first_generation_readback_q1'),
        'science_never_automatically_retried':True,'automatic_stage_transition':False,
        'A_R_actual_normal_and_archives_required_before_private_transfer':True,
        'scientific_stages':2,'independent_zero_science_readback_stages':1,
        'same_owner_same_physics_unchanged_source':True}
    save(ROOT/'execution/PLAN.json',plan)
    executor_files={p.relative_to(ROOT/'execution').as_posix():identity(p.read_bytes())
        for p in sorted((ROOT/'execution').rglob('*')) if p.is_file()}
    em=save(ROOT/'execution/EXECUTOR_MANIFEST.json',{'schema':'ndu.modal4.executor-manifest.v2','files':executor_files})
    templates=ROOT/'templates';templates.mkdir(exist_ok=False)
    public={'schema':'ndu.modal4.public-input-binding.v2','profile':declarations['PROFILE'],
        'source_manifest_sha256':sm['sha256'],
        'development_exposure':{'all_16_previously_exposed':True,'selected_original_ordinals':[2,3],
          'episodes':['P18_08','P31_06'],'selection_rule':'next_two_original_ordinals_after_prior_0_1',
          'reward_based_filtering':False,'not_new_holdout':True,'P17_P37_reserved_no_access':True,
          'prior_P25_P30_negative_results_retained':True,'whole_annotation_CSV_historical_access_not_erased':True},
        'encoder_authority':{'normal_job':declarations['ENCODER_JOB'],'source_commit':declarations['ENCODER_COMMIT'],
          'successful_full_archive_previously_verified_by_root':True},
        'owner_authority':{'normal_job':declarations['OWNER_ORIGIN_JOB'],'result_sha256':declarations['OWNER_ORIGIN_RESULT_SHA'],
          'owner_identity':declarations['BASE_OWNER'],'successful_full_archive_previously_verified_by_root':True},
        'observed_files':[[next(v['destination_file'] for v in receipt['files'] if v['local_row']==i and v['mode']==m and v['role']=='observed') for m in range(4)] for i in range(2)],
        'embedding_files':[[next(v['destination_file'] for v in receipt['files'] if v['local_row']==i and v['mode']==m and v['role']=='embedding') for m in range(4)] for i in range(2)],
        'owner_npz':dict(declarations['OWNER_NPZ'],path='/home/qian-qi/work/ndu-missing-text-hard-head-29c21622-20261226-v2/first_hard_text_q1/science/OWNER_shared_all_paths.npz'),
        'kernel_npz':dict(declarations['KERNEL_NPZ'],path='/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2/first_qualification_q1/science/N2_INPUT_WORDS.npz'),
        'kernel_members':['kernel_weight','kernel_bias'],
        'public_preparation':{'record':{'path':REMOTE+'/source/bindings/ROOT_PUBLIC_INPUT_REVIEW.original.json',
          'bytes':18238,'sha256':'c12206ba14ec460a0a4a0a4aa1728640e99d1ac77a35aa461d75b191b27c4e02'},
          'files':16,'bytes':144846,'new_target_descriptor_payload_reads':0,'new_encoder_calls':0}}
    public_pin=save(templates/'ROOT_PUBLIC_INPUT_BINDING.proposed.json',public)
    def pending(path):return {'path':path,'bytes':'PENDING_ACTUAL_BYTES','sha256':'PENDING_ACTUAL_SHA256'}
    def normal(prefix):return {k:pending(prefix+'/'+k.upper()+'.original.json') for k in ('request','start','status','logs')}
    aroot=stage_outputs['A'];rroot=REMOTE+'/first_generation_readback_q1'
    stage_a={'root':aroot,'job_id':'PENDING_ACTUAL_A_JOB_ID','normal_originals':normal(REMOTE+'/normal_A'),
        'result':pending(aroot+'/science/RESULT.json'),'science_receipt':pending(aroot+'/control/science.RECEIPT.json'),
        'outer_receipt':pending(aroot+'/OUTER_RECEIPT.json'),'science_archive':pending(aroot+'/science.original.zip'),
        'control_archive':pending(aroot+'/control.original.zip'),'handoff_manifest_sha256':'PENDING_ACTUAL_A_HANDOFF_SHA256'}
    rb={'schema':'ndu.modal4.stage-a-readonly-input.v2','source_manifest_sha256':sm['sha256'],
        'executor_manifest_sha256':em['sha256'],'stage_A':stage_a}
    save(templates/'ROOT_STAGE_A_READBACK_BINDING.template.json',rb)
    independent={'root':rroot,'job_id':'PENDING_ACTUAL_R_JOB_ID','normal_originals':normal(REMOTE+'/normal_R'),
        'result':pending(rroot+'/RESULT.json'),'receipt':pending(rroot+'.RECEIPT.json'),'archive':pending(rroot+'.original.zip')}
    private=json.loads((ROOT/'source/bindings/PRIVATE_SOURCE_BINDING.metadata.json').read_text())
    staged=[];operator_files=[]
    for i,row in enumerate(private['rows']):
        target_root=REMOTE+'/private_after_A_R/'+str(row['original_ordinal']).zfill(2)
        desc=dict(row['descriptor'],path=target_root+'/TARGET_RETURN.json')
        staged.append({'descriptor':desc,'files_root':target_root})
        for mode in (-1,0,1,2,3):
            origin=row['descriptor'] if mode==-1 else row['targets'][mode]
            origin={k:origin[k] for k in ('path','bytes','sha256')}
            dest=desc if mode==-1 else dict(origin,path=target_root+'/targets/'+str(mode)+'.raw')
            operator_files.append({'local_row':i,'mode':mode,'source_host':'desktop','destination_host':'rog',
                'source_file':origin,'destination_file':dest,'full_destination_readback_equal':False,
                'source_return_original':pending(REMOTE+'/normal_target_release/source_'+str(i)+'_'+str(mode)+'.tool.json'),
                'destination_return_original':pending(REMOTE+'/normal_target_release/destination_'+str(i)+'_'+str(mode)+'.tool.json')})
    ledger={'schema':'ndu.modal4.after-stage-a-target-release.v2','passed':False,
        'source_manifest_sha256':sm['sha256'],'stage_A_job_id':'PENDING_ACTUAL_A_JOB_ID',
        'stage_A_result_sha256':'PENDING_ACTUAL_A_RESULT_SHA256','stage_A_generation_identity':'PENDING_ACTUAL_GENERATION_IDENTITY',
        'stage_A_normal_and_two_archives_verified_before_source_access':False,
        'stage_A_typed_192_payload_readback_verified_before_source_access':False,
        'independent_readback_job_id':'PENDING_ACTUAL_R_JOB_ID','independent_readback_result_sha256':'PENDING_ACTUAL_R_RESULT_SHA256',
        'independent_readback_normal_archive_verified_before_source_access':False,
        'source_descriptor_full_returns':0,'source_target_full_returns':0,'installer_local_validation_reads':0,
        'target_values_used_for_selection':False,'scientific_target_calls_before_stage_B':0,'files':operator_files,
        'this_template_is_not_evidence_of_actual_target_transfer':True}
    save(templates/'OPERATOR_AFTER_A_R_TARGET_RELEASE.template.json',ledger)
    bb={'schema':'ndu.modal4.stage-b-input-binding.v2','source_manifest_sha256':sm['sha256'],
        'executor_manifest_sha256':em['sha256'],'stage_A':stage_a,'independent_A_readback':independent,
        'target_release':{'operator_ledger':pending(REMOTE+'/OPERATOR_TARGET_RELEASE.json'),'rows':staged,
          'stage_A_job_id':'PENDING_ACTUAL_A_JOB_ID','stage_A_result_sha256':'PENDING_ACTUAL_A_RESULT_SHA256'}}
    save(templates/'ROOT_STAGE_B_INPUT_BINDING.template.json',bb)
    common_pub={'schema':'ndu.modal4.publication.v2','commit':'PENDING_ROOT_PUBLICATION','tree':'PENDING_ROOT_TREE',
        'source_manifest_sha256':sm['sha256'],'executor_manifest_sha256':em['sha256'],
        'source_full_readback_passed':False,'fragmentation_qualification_actual_verified':False,
        'public_input_actual_readback_verified':True,'old_owner_and_kernel_originals_verified':False,
        'automatic_followup':False,'new_compile_runs':0,
        'fragmentation_qualification_actual_binding':{'source_manifest_sha256':retention['source_manifest_sha256'],
          'job_id':'PENDING_ACTUAL_PURE8_JOB_ID','result_sha256':'PENDING_ACTUAL_PURE8_RESULT_SHA256'}}
    for stage in ('A','B'):
        pub=dict(common_pub,stage=stage,authorize_once=Path(stage_outputs[stage]).name)
        if stage=='B':pub.update(stage_A_normal_and_archives_verified=False,private_transfer_after_A_verified=False,
          stage_A_job_id='PENDING_ACTUAL_A_JOB_ID',stage_A_result_sha256='PENDING_ACTUAL_A_RESULT_SHA256',
          A_readback_job_id='PENDING_ACTUAL_R_JOB_ID',A_readback_result_sha256='PENDING_ACTUAL_R_RESULT_SHA256')
        save(templates/('ROOT_PUBLICATION_'+stage+'.template.json'),pub)
    save(templates/'ROOT_PUBLICATION_R.template.json',{'schema':'ndu.modal4.stage-a-readback-publication.v2',
        'commit':'PENDING_ROOT_PUBLICATION','tree':'PENDING_ROOT_TREE','source_manifest_sha256':sm['sha256'],
        'executor_manifest_sha256':em['sha256'],'authorize_once':'first_generation_readback_q1',
        'source_full_readback_passed':False,'fragmentation_qualification_actual_verified':False,
        'automatic_retry':False,'stage_A_job_id':'PENDING_ACTUAL_A_JOB_ID',
        'stage_A_result_sha256':'PENDING_ACTUAL_A_RESULT_SHA256'})
    env={k:'1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','PYTHONDONTWRITEBYTECODE')}
    for stage in ('A','R','B'):
        root=stage_outputs.get(stage,rroot)
        script='verify_stage_a.py' if stage=='R' else 'execute_modal4.py'
        pub_path=REMOTE+'/ROOT_PUBLICATION_'+stage+'.json'
        binding_path=REMOTE+('/ROOT_PUBLIC_INPUT_BINDING.json' if stage=='A' else '/ROOT_STAGE_A_READBACK_BINDING.json' if stage=='R' else '/ROOT_STAGE_B_INPUT_BINDING.json')
        argv=['-I','-B',REMOTE+'/execution/'+script]
        if stage!='R':argv+=['--stage',stage]
        argv+=['--source-root',REMOTE+'/source','--output',root,'--source-manifest',sm['sha256'],
          '--executor-manifest',em['sha256'],'--published-commit','PENDING_ROOT_PUBLICATION',
          '--publication',pub_path,'--publication-sha256','PENDING_ACTUAL_PUBLICATION_SHA256',
          '--input-binding',binding_path,'--input-binding-sha256',public_pin['sha256'] if stage=='A' else 'PENDING_ACTUAL_INPUT_BINDING_SHA256']
        key={'A':'ndu-modal4-stage-a-first-29c21622-20261226-v2r1','R':'ndu-modal4-stage-a-readback-first-29c21622-20261226-v2r1',
             'B':'ndu-modal4-stage-b-first-29c21622-20261226-v2r1'}[stage]
        spec=resources['independent_A_readback'] if stage=='R' else resources['stage_'+stage]
        save(templates/('PENDING_NORMAL_REQUEST_'+stage+'.json'),{'host':'rog','executable':'/usr/bin/python3.14',
            'args':argv,'cwd':REMOTE,'env':env,'idempotency_key':key,'timeout_seconds':spec['normal_seconds'],
            'memory_max_bytes':2<<30,'cpu_quota_percent':100,'nice':15})
    # Import graph inspection reads syntax only. All inherited numerical files
    # remain unimported, including the 11 frozen operator modules.
    names={p.stem for p in (ROOT/'source').rglob('*.py')}
    unresolved=[]
    import sys
    for p in (ROOT/'source').rglob('*.py'):
        for node in ast.walk(ast.parse(p.read_bytes())):
            modules=([v.name for v in node.names] if isinstance(node,ast.Import)
                else [node.module] if isinstance(node,ast.ImportFrom) and node.level==0 else [])
            for name in modules:
                first=name.split('.')[0]
                if first not in names and first not in sys.stdlib_module_names and first!='numpy':unresolved.append([str(p.relative_to(ROOT)),name])
    if unresolved:raise ValueError('Unclosed imports: '+str(unresolved))
    save(ROOT/'STATIC_REPORT.json',{'schema':'ndu.modal4.local-source-static.v2','passed':True,
        'source_manifest':sm,'executor_manifest':em,'source_members':len(source_files),
        'executor_members':len(executor_files),'python_files':static,'AST_compile_count':len(static),
        'inherited_exact_members':len(inherited),'unresolved_local_imports':unresolved,
        'calls_by_phase':{k:v['calls'] for k,v in phases.items()},'logical_by_phase':{k:v['logical_callbacks'] for k,v in phases.items()},
        'A_calls':1102,'B_calls':2785,'total_calls':3887,'A_logical':2368,'B_logical':5985,'total_logical':8353,
        'candidate_imports':0,'scientific_calls':0,'target_or_input_payload_reads':0,
        'AST_does_not_certify_runtime_return_or_scientific_success':True})
    packet={'schema':'ndu.modal4.complete-source-packet.v2','root':REMOTE,
        'source_manifest':sm,'executor_manifest':em,
        'source_files':{name:(ROOT/'source'/name).read_text() for name in (*source_files,'SOURCE_MANIFEST.json')},
        'executor_files':{name:(ROOT/'execution'/name).read_text() for name in (*executor_files,'EXECUTOR_MANIFEST.json')},
        'authorization':'SOURCE_ONLY; A/R/B require separate root publication and exact actual inputs',
        'scientific_calls':0}
    packet_pin=save(ROOT/'SOURCE_PACKET.json',packet)
    report={'schema':'ndu.modal4.frozen-source-handoff.v2','source_root':str(ROOT/'source'),
        'executor_root':str(ROOT/'execution'),'source_packet':dict(packet_pin,path=str(ROOT/'SOURCE_PACKET.json')),
        'source_manifest':sm,'executor_manifest':em,'remote_root':REMOTE,
        'source_member_count':len(source_files),'executor_member_count':len(executor_files),
        'AST_compile_count':len(static),'candidate_imports':0,'scientific_calls':0,
        'standalone_R_required_for_root_target_release':True,
        'scientific_A_B_count':2,'independent_readonly_R_count':1,
        'normal_static_preparation_actual_pending':True,'retention_pure8_actual_binding_pending_parent':True,
        'complete_public_inputs_actual_ready':True,'private_target_transfer_for_this_profile':0,
        'templates':{p.name:identity(p.read_bytes()) for p in sorted(templates.iterdir())},
        'documentation':dict(identity((ROOT/'IMPLEMENTATION_CONTRACT_ZH.md').read_bytes()),path=str(ROOT/'IMPLEMENTATION_CONTRACT_ZH.md')),
        'static_report':dict(identity((ROOT/'STATIC_REPORT.json').read_bytes()),path=str(ROOT/'STATIC_REPORT.json'))}
    save(ROOT/'SOURCE_HANDOFF.json',report)
    print(json.dumps({'packet':packet_pin,'source_manifest':sm,'executor_manifest':em,
        'source_members':len(source_files),'executor_members':len(executor_files),'AST':len(static),
        'scientific_calls':0},sort_keys=True))

if __name__=='__main__':main()
