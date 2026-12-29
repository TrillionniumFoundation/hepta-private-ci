"""Create-only revision assembly; source/AST only, no candidate imports."""
from pathlib import Path
import ast
import difflib
import hashlib
import json
import os

ROOT=Path(__file__).resolve().parent
PRIOR=ROOT.parent/'ndu_four_modal_actuator_v2r1_runner'
ACTUAL=ROOT.parent/'root_modal4_B_actual_v2r1'
REMOTE_OLD='/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r1'
REMOTE_NEW='/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r2'
OLD_SOURCE='d0001b60af78ef8d1a6e1d873a191f8616f9c83ae0136856d89c3652263c2850'
OLD_EXECUTOR='a3d11635ba4ee2fc25188077261f2dbe46e30762166a4d5b5be749fc277475dd'

def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def encoded(value):
    return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()

def create(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if path.read_bytes()!=raw:raise ValueError('Create-only full readback differs')

def replace(text,old,new):
    if text.count(old)!=1:raise ValueError('Unique exact patch required: '+old[:100])
    return text.replace(old,new,1)

def file_pin(local,remote):
    return {'path':remote,**identity(local.read_bytes())}

def patch_sources(originals):
    modified=dict(originals)
    name='source/research/mm4_targets.py';text=originals[name].decode()
    text=replace(text,"'scientific_target_release_has_not_occurred'}",
        "'scientific_target_release_has_not_occurred_in_this_recovery',\n            'prior_failed_B_target_source_record', 'prior_failed_B_job_id'}")
    text=replace(text,"operator_release['scientific_target_release_has_not_occurred'] is not True",
        "operator_release['scientific_target_release_has_not_occurred_in_this_recovery'] is not True\n                or operator_release['prior_failed_B_job_id'] != '1a2b70297f3-d253-3ccb1'\n                or operator_release['prior_failed_B_target_source_record']['descriptor_reads'] != 2\n                or operator_release['prior_failed_B_target_source_record']['payload_reads'] != 0\n                or operator_release['prior_failed_B_target_source_record']['decodes'] != 0")
    text=replace(text,"                    root = self.admitted['binding']['target_rows'][i]['files_root']\n                    pin = {'path': str(Path(root) / relative(item['name'])),\n                           'bytes': item['bytes'], 'sha256': item['sha256']}",
        "                    staged = self.admitted['binding']['target_rows'][i]\n                    # Source member name and transported destination are distinct.\n                    if item['name'] != 'private/targets/' + str(m) + '.raw':\n                        raise ValueError('Exact original descriptor member per modality')\n                    pin = staged['payloads'][m]\n                    if (set(pin) != {'path', 'bytes', 'sha256'}\n                            or pin['path'] != str(Path(staged['files_root'])/'targets'/(str(m)+'.raw'))\n                            or {k: pin[k] for k in ('bytes', 'sha256')}\n                                != {k: item[k] for k in ('bytes', 'sha256')}):\n                        raise ValueError('Verified destination and original payload identity')")
    text=replace(text,"'initial_scientific_target_gate_does_not_erase_operator_or_historical_exposure': True}",
        "'initial_scientific_target_gate_does_not_erase_operator_or_historical_exposure': True,\n            'source_retries_scope': 'this_once_only_recovery_attempt',\n            'prior_failed_B_job_id': self.operator_release['prior_failed_B_job_id'],\n            'prior_failed_B_target_source_record': self.operator_release['prior_failed_B_target_source_record']}")
    modified[name]=text.encode()
    name='source/runner/mm4_artifacts.py';text=originals[name].decode()
    text=replace(text,"    if (type(proof) is not dict or proof.get('schema')!='ndu.modal4.admitted-generation.v1'\n        or proof.get('passed') is not True or proof.get('source_manifest_sha256')!=admission['source_manifest_sha256']",
        "    # A retains its original source identity; only an explicit\n    # verified consumer revision can admit it under a different current MF.\n    compatible = type(proof) is dict and proof.get('source_manifest_sha256') == admission['source_manifest_sha256']\n    if not compatible and type(proof) is dict:\n        from mm4_recovery import require_consumer_bridge\n        compatible = require_consumer_bridge(proof, admission)\n    if (type(proof) is not dict or proof.get('schema')!='ndu.modal4.admitted-generation.v1'\n        or proof.get('passed') is not True or not compatible")
    modified[name]=text.encode()
    name='source/runner/run_modal4.py';text=originals[name].decode()
    text=replace(text,"ap.add_argument('--stage', choices=('A', 'B'), required=True)","ap.add_argument('--stage', choices=('B',), required=True)")
    text=replace(text,"name = 'first_generation_q1' if args.stage == 'A' else 'first_training_q1'","name = 'first_training_recovery_q1'")
    text=replace(text,"publication.get('schema') != 'ndu.modal4.publication.v2'","publication.get('schema') != 'ndu.modal4.publication.v2r2'")
    start=text.index('            from mm4_resume import admit_stage_a, restore, independent_readback, admit_target_release')
    end=text.index('            raw = read(args.native_binding, 65536)',start)
    text=text[:start]+'''            from mm4_recovery import admit_recovery
            bundle = admit_recovery(binding, source=SOURCE, source_sha=args.source_manifest,
                executor_sha=args.executor_manifest, source_files=source_files,
                output=out, publication=publication)
            prior, live, recovery = bundle['prior_A'], bundle['live'], bundle['restoration']
            admitted_targets, operator_release = bundle['admitted_targets'], bundle['operator_release']
            setup['prior_A_admitted'] = True; setup['restored_without_replay'] = True
            prior_seconds = prior['A_work_seconds'] + bundle['prior_failed_B']['work_seconds']
            save(out/'RECOVERY_CUMULATIVE_WORK_ADMISSION.json', {
                'actual_A_work_seconds': prior['A_work_seconds'],
                'actual_failed_B_work_seconds': bundle['prior_failed_B']['work_seconds'],
                'prior_work_seconds': prior_seconds, 'fixed_total_seconds': policy['science_seconds'],
                'failed_attempt_is_not_erased_or_called_success': True})
'''+text[end:]
    text=replace(text,"        setup['study_returned'] = True",'''        result = dict(result, two_predeclared_normal_jobs_not_an_automatic_retry=False,
            recovery_profile='ndu.modal4.stage-b-recovery.v2r2',
            original_A_source_manifest_sha256=bundle['prior_A']['source_manifest_sha256'],
            original_A_executor_manifest_sha256=bundle['prior_A']['executor_manifest_sha256'],
            actual_prior_failed_B=bundle['prior_failed_B'],
            actual_named_calls_total_scope='successful_original_A_plus_this_recovery_B_only',
            cumulative_named_attempts_including_failed_B=3895,
            cumulative_scientific_descriptor_returns_if_success=4,
            cumulative_scientific_payload_returns_if_success=8,
            original_failed_B_remains_FAILED=True, automatic_retry=False)
        setup['study_returned'] = True''')
    text=replace(text,"'prior_A_work_seconds': prior_seconds,\n            'A_plus_B_work_seconds': prior_seconds+work_seconds,",
        "'prior_A_work_seconds': prior['A_work_seconds'],\n            'prior_failed_B_work_seconds': bundle['prior_failed_B']['work_seconds'],\n            'A_plus_failed_B_plus_recovery_work_seconds': prior_seconds+work_seconds,\n            'A_plus_B_work_seconds': prior['A_work_seconds']+work_seconds,")
    modified[name]=text.encode()
    name='execution/execute_modal4.py';text=originals[name].decode()
    for old,new in [("ap.add_argument('--stage',choices=('A','B'),required=True)","ap.add_argument('--stage',choices=('B',),required=True)"),
        ("name='first_generation_q1' if stage=='A' else 'first_training_q1'","name='first_training_recovery_q1'"),
        ("plan['schema']!='ndu.modal4.execution-plan.v2'","plan['schema']!='ndu.modal4.execution-plan.v2r2'"),
        ("publication.get('schema')!='ndu.modal4.publication.v2'","publication.get('schema')!='ndu.modal4.publication.v2r2'")]:
        text=replace(text,old,new)
    modified[name]=text.encode()
    return modified

def main():
    source=ROOT/'source';execution=ROOT/'execution'
    source.mkdir(exist_ok=False);execution.mkdir(exist_ok=False)
    old_sm=(PRIOR/'source/SOURCE_MANIFEST.json').read_bytes()
    old_em=(PRIOR/'execution/EXECUTOR_MANIFEST.json').read_bytes()
    if identity(old_sm)['sha256']!=OLD_SOURCE or identity(old_em)['sha256']!=OLD_EXECUTOR:
        raise ValueError('Exact published V2R1 parents')
    old_files=json.loads(old_sm)['files'];old_exec=json.loads(old_em)['files'];originals={}
    for branch,files in (('source',old_files),('execution',old_exec)):
        for name,pin in files.items():
            raw=(PRIOR/branch/name).read_bytes()
            if identity(raw)!=pin:raise ValueError('Published original mismatch: '+name)
            originals[branch+'/'+name]=raw
    modified=patch_sources(originals)
    for path,raw in modified.items():
        if path!='execution/PLAN.json':create(ROOT/path,raw)
    create(source/'runner/mm4_recovery.py',(ROOT/'draft/mm4_recovery.py').read_bytes())
    create(source/'bindings/RECOVERY_PRIOR_SOURCE_MANIFEST.original.json',old_sm)
    create(source/'bindings/RECOVERY_PRIOR_EXECUTOR_MANIFEST.original.json',old_em)
    oldroot=REMOTE_OLD+'/first_training_q1'
    products={
        'process':('REMOTE_PROCESS.json',oldroot+'/science/PROCESS.json'),
        'study_failed_prefix':('REMOTE_STUDY_FAILED_PREFIX.json',oldroot+'/science/STUDY_FAILED_PREFIX.json'),
        'phase_control':('REMOTE_ACTUAL_PHASE_CONTROL.json',oldroot+'/science/ACTUAL_PHASE_CONTROL.json'),
        'science_receipt':('REMOTE_science.RECEIPT.json',oldroot+'/control/science.RECEIPT.json'),
        'outer_receipt':('REMOTE_OUTER_RECEIPT.json',oldroot+'/OUTER_RECEIPT.json')}
    normal={}
    for role,local in (('request','NORMAL_REQUEST.actual.json'),('start','START.original.tool.json'),
                      ('status','STATUS.latest.tool.json'),('logs','LOGS.latest.tool.json')):
        normal[role]=file_pin(ACTUAL/local,REMOTE_NEW+'/prior_failed_B_normal/'+role.upper()+'.original.json')
    fixed={'schema':'ndu.modal4.recovery-contract.v2r2',
        'prior_commit':'50ec1553d53cd2250db6d2b6e07a259aa9dcd371',
        'prior_source_manifest_sha256':OLD_SOURCE,'prior_executor_manifest_sha256':OLD_EXECUTOR,
        'prior_source_directory':REMOTE_OLD+'/source',
        'failed_B_job_id':'1a2b70297f3-d253-3ccb1','failed_B_root':oldroot,'failed_B_normal':normal,
        'failed_B_products':{k:file_pin(ACTUAL/n,p) for k,(n,p) in products.items()},
        'prior_input_binding':file_pin(ACTUAL/'ROOT_STAGE_B_INPUT_BINDING.json',REMOTE_OLD+'/ROOT_STAGE_B_INPUT_BINDING.json'),
        'prior_failed_B_work_seconds_from_PROCESS':79.78874542890117,
        'prior_failed_B_named_attempts':8,'prior_failed_B_completed_named_returns':6,
        'prior_failed_B_failed_named_returns':2,
        'prior_scientific_target_IO':{'descriptor_returns':2,'payload_attempts':1,'payload_returns':0,'codec_returns':0},
        'allowed_modified_source_members':['research/mm4_targets.py','runner/mm4_artifacts.py','runner/run_modal4.py'],
        'added_source_members':['bindings/RECOVERY_CONTRACT.json','bindings/RECOVERY_PRIOR_EXECUTOR_MANIFEST.original.json',
            'bindings/RECOVERY_PRIOR_SOURCE_MANIFEST.original.json','runner/mm4_recovery.py'],
        'no_new_A_or_R_generation':True,'no_new_operator_target_transfer':True,
        'all_11_core_modules_original':True,'current_B_named_calls':2785,
        'cumulative_named_attempts_with_A_and_failed_B_if_success':3895,
        'fixed_A_failedB_recovery_work_seconds':1200,
        'science_START_authority':'root_after_review_and_actual_publication_only'}
    for key,receipt_name in (('science_archive','REMOTE_science.RECEIPT.json'),('control_archive','REMOTE_OUTER_RECEIPT.json')):
        a=json.loads((ACTUAL/receipt_name).read_text())['archive']
        fixed[key]={'path':a['archive'],**a['archive_record']}
    create(source/'bindings/RECOVERY_CONTRACT.json',encoded(fixed))
    source_files={str(p.relative_to(source)):identity(p.read_bytes()) for p in sorted(source.rglob('*')) if p.is_file()}
    sm={'schema':json.loads(old_sm)['schema'],'files':source_files}
    create(source/'SOURCE_MANIFEST.json',encoded(sm));source_sha=identity(encoded(sm))['sha256']
    plan=json.loads(originals['execution/PLAN.json']);plan['schema']='ndu.modal4.execution-plan.v2r2'
    plan['root']=REMOTE_NEW;plan['source_manifest_sha256']=source_sha
    plan['stages']={'B':plan['stages']['B']};plan['stages']['B']['output']=REMOTE_NEW+'/first_training_recovery_q1'
    plan['scientific_stages']=1;plan['independent_zero_science_readback_stages']=0
    plan['independent_A_readback_reused_from_v2r1']=plan.pop('independent_A_readback')
    plan['same_owner_same_physics_unchanged_source']=False
    plan['same_owner_same_physics_same_all_11_core_sources']=True
    plan['explicit_source_revision_and_prior_failed_attempt']=fixed
    plan['stages']['B']['work_seconds_before_subtracting_actual_A_and_failed_B']=plan['stages']['B'].pop('work_seconds_before_subtracting_actual_A')
    create(execution/'PLAN.json',encoded(plan))
    exec_files={str(p.relative_to(execution)):identity(p.read_bytes()) for p in sorted(execution.rglob('*')) if p.is_file()}
    em={'schema':json.loads(old_em)['schema'],'files':exec_files}
    create(execution/'EXECUTOR_MANIFEST.json',encoded(em));exec_sha=identity(encoded(em))['sha256']
    templates=ROOT/'templates';templates.mkdir(exist_ok=False)
    binding={'schema':'ndu.modal4.stage-b-recovery-input.v2r2',
        'source_manifest_sha256':source_sha,'executor_manifest_sha256':exec_sha,
        'prior_input_binding':fixed['prior_input_binding'],
        'prior_failed_B':{k:fixed[k] for k in ('failed_B_job_id','failed_B_root','failed_B_normal','failed_B_products','science_archive','control_archive')},
        'no_new_operator_target_transfer':True}
    create(templates/'ROOT_RECOVERY_INPUT_BINDING.proposed.json',encoded(binding))
    pub=json.loads((ACTUAL/'ROOT_PUBLICATION_B.json').read_text())
    pub.update(schema='ndu.modal4.publication.v2r2',commit='PENDING_ROOT_PUBLICATION',tree='PENDING_ROOT_TREE',
        source_manifest_sha256=source_sha,executor_manifest_sha256=exec_sha,authorize_once='first_training_recovery_q1',
        previous_B_job_id=fixed['failed_B_job_id'],previous_B_preserved_as_FAILED=True,
        explicit_recovery_after_source_review=False,source_full_readback_passed=False,no_new_operator_target_transfer=True,
        original_A_source_manifest_sha256=OLD_SOURCE,original_A_executor_manifest_sha256=OLD_EXECUTOR)
    create(templates/'ROOT_PUBLICATION_B_RECOVERY.template.json',encoded(pub))
    request=json.loads((PRIOR/'templates/PENDING_NORMAL_REQUEST_B.json').read_text())
    request['cwd']=REMOTE_NEW;request['idempotency_key']='ndu-modal4-stage-b-recovery-first-29c21622-20261226-v2r2'
    request['args']=[x.replace(REMOTE_OLD,REMOTE_NEW).replace('first_training_q1','first_training_recovery_q1')
        .replace(OLD_SOURCE,source_sha).replace(OLD_EXECUTOR,exec_sha)
        .replace('ROOT_PUBLICATION_B.json','ROOT_PUBLICATION_B_RECOVERY.json')
        .replace('ROOT_STAGE_B_INPUT_BINDING.json','ROOT_RECOVERY_INPUT_BINDING.json') for x in request['args']]
    create(templates/'PENDING_NORMAL_REQUEST_B_RECOVERY.json',encoded(request))
    diff=[];changed=[];same=[]
    for path,raw in originals.items():
        actual=(ROOT/path).read_bytes()
        if raw==actual:same.append(path)
        else:
            changed.append({'name':path,'original':identity(raw),'revision':identity(actual)})
            diff.extend(difflib.unified_diff(raw.decode().splitlines(True),actual.decode().splitlines(True),
                fromfile='v2r1/'+path,tofile='v2r2/'+path))
    create(ROOT/'MINIMAL_V2R1_TO_V2R2.patch',''.join(diff).encode())
    checks=[]
    for branch in (source,execution):
        for p in sorted(branch.rglob('*.py')):
            raw=p.read_bytes();tree=ast.parse(raw,filename=str(p));compile(tree,str(p),'exec')
            checks.append({'path':str(p.relative_to(ROOT)),**identity(raw),'AST_compile_only':True})
    create(ROOT/'STATIC_REPORT.json',encoded({'schema':'ndu.modal4.recovery-local-static.v2r2','passed':True,
        'source_manifest_sha256':source_sha,'executor_manifest_sha256':exec_sha,
        'sources':len(source_files),'executor_files':len(exec_files),'python_files':len(checks),'AST':checks,
        'unchanged_original_members':same,'changed_original_members':changed,
        'candidate_imports':0,'scientific_calls':0,'new_target_body_reads':0,'START':0,
        'actual_normal_static_not_claimed':True}))
    print(json.dumps({'source_manifest_sha256':source_sha,'executor_manifest_sha256':exec_sha,
        'source_files':len(source_files),'executor_files':len(exec_files),'AST':len(checks),'changed':changed},sort_keys=True))

if __name__=='__main__':main()
