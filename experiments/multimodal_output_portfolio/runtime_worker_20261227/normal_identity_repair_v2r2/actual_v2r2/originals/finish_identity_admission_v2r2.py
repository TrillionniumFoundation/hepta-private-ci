"""Read the completed 4+1 prefix and finish artifact-only admission once.

No compilation or test replay. The previous preparation remains FAILED.
Only the corrected validate-only child limit is exercised; no scientific
worker, candidate, native model, codec, target or reverse pass is invoked.
"""
import argparse,ast,hashlib,importlib.util,io,json,os,resource,sys,time,traceback,zipfile
from pathlib import Path

ROOT=Path('/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v2')
SOURCE=ROOT/'source_v2r2'
RUN=ROOT/'runtime_identity_qualification_v2r2'
OLD_RUN=ROOT/'runtime_identity_qualification_v1'
OLD_SOURCE=ROOT/'source'
OLD_ARCHIVE={'bytes':21689264,'sha256':'942b3ba6bd40e999bd667ba5a73f943fae280b8f427b50c235631a68d06a48e7'}
OLD_HELPER={'bytes':17803,'sha256':'c6c06b126c017751c617f426a096ace10d941effb913e30c3e8cf54db72611de'}
OLD_JOB='1a2b5f2e2f9-d253-3a15d'
WORKER_MANIFEST={'bytes':34500,'sha256':'b05b2fa288605d4cecb64fe4111d9785408d603c0a45ef1f036b2e3a0d4adef7'}
OLD_HOST_MANIFEST={'bytes':1080,'sha256':'7890dde16f33f261c498e3bb1ab17e3c76fa8633d527186f0d1e40d7b11834a2'}
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(b):return {'bytes':len(b),'sha256':sha(b)}
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def helper():
    p=ROOT/'run_runtime_identity.py';b=p.read_bytes()
    if ref(b)!=OLD_HELPER:raise ValueError('Exact original inert IO/build helper')
    spec=importlib.util.spec_from_file_location('retained_identity_preparer',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m
def part(r):return {k:r[k] for k in ('bytes','sha256')}
def materialize(m,archive,expected):
    raw=Path(archive).read_bytes()
    if len(raw)>1<<20 or sha(raw)!=expected:raise ValueError('Fixed R2 source archive')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist();mf=json.loads(z.read('PREPARATION_MANIFEST.json'))
        if len(names)!=len(set(names)) or set(names)!={'PREPARATION_MANIFEST.json'}|set(mf['files']):raise ValueError('Exact R2 sources')
        SOURCE.mkdir(mode=0o700,exist_ok=False)
        for name in names:
            data=z.read(name)
            if len(data)>1<<20 or (name!='PREPARATION_MANIFEST.json' and ref(data)!=mf['files'][name]):raise ValueError('Exact source member')
            m.put(m.relative(SOURCE,name),data)
    if (SOURCE/'finish_identity_admission.py').read_bytes()!=Path(__file__).read_bytes():raise ValueError('Executed source differs')
    return mf
def source_rows(m,mf):return {n:part(m.record(m.relative(SOURCE,n))) for n in mf['files']}
def saved(m,name,value):return m.put(RUN/name,canonical(value))
def prior(m):
    status=json.loads((SOURCE/'provenance/NORMAL_IDENTITY_STATUS.original.json').read_bytes())
    logs=json.loads((SOURCE/'provenance/NORMAL_IDENTITY_LOGS.original.json').read_bytes())
    if (status['job_id']!=OLD_JOB or logs['job_id']!=OLD_JOB or status['state']!='failed' or status['exit_code']!=1
        or status['output_complete'] is not True or status['output_durable'] is not True or status['timed_out'] is not False):
        raise ValueError('Original failed normal terminal is required')
    streams={}
    for tag in ('stdout','stderr'):
        r=logs[tag];raw=bytes.fromhex(r['bytes_hex']);m.put(RUN/'prior_normal'/tag,raw)
        if (r['offset']!=0 or r['eof'] is not True or r['size']!=len(raw) or r['next_offset']!=len(raw)
            or status['log_bytes'][tag]!={'seen':len(raw),'stored':len(raw)} or status['log_synced'][tag] is not True
            or status['log_truncated'][tag] is not False or status['log_errors'][tag] is not None):raise ValueError('Original complete normal streams')
        streams[tag]=raw
    original_terminal=json.loads(streams['stdout'])
    if original_terminal['passed'] is not False or original_terminal['finalization_errors']:raise ValueError('Do not convert prior preparation to success')
    archive=ROOT/'RUNTIME_IDENTITY_QUALIFICATION.zip';actual=part(m.record(archive,64<<20))
    if actual!=OLD_ARCHIVE or part(original_terminal['archive'])!=OLD_ARCHIVE:raise ValueError('Exact original failed preparation archive')
    selected={};rows=[]
    with zipfile.ZipFile(archive) as z:
        names=z.namelist();mfraw=z.read('PREPARATION_FILE_MANIFEST.json');mf=json.loads(mfraw)
        expected={r['name']:r for r in mf['members']}
        if len(names)!=441 or len(names)!=len(set(names)) or set(names)!=set(expected)|{'PREPARATION_FILE_MANIFEST.json'}:raise ValueError('Exact original archive members')
        wanted=['qualification/ENVIRONMENT_CASES_RESULT.json','qualification/NORMAL_PARENT_CHAIN_RESULT.json',
            'qualification/CARGO_IDENTITY_TEST.PROCESS.json','qualification/CARGO_IDENTITY_TEST.stdout.original',
            'qualification/CARGO_IDENTITY_TEST.stderr.original','qualification/SOURCE_BEFORE.json','qualification/SOURCE_AFTER.json',
            'qualification/STATIC_RESULT.json','qualification/RESULT.json',
            'source/PREPARATION_MANIFEST.json','source/worker_v5/SOURCE_MANIFEST.json','source/host_profile_v2/SOURCE_MANIFEST.json',
            'source/host_profile_v2/run_dispatch.py','artifact_validation_v2/FAILURE.json']
        for name,r in expected.items():
            h=hashlib.sha256();count=0
            with z.open(name) as f:
                for block in iter(lambda:f.read(1<<20),b''):h.update(block);count+=len(block)
            got={'bytes':count,'sha256':h.hexdigest()}
            if got!=part(r):raise ValueError('Original member SHA/CRC/EOF')
            rows.append({'name':name,**got})
            if name in wanted:
                data=z.read(name);selected[name]=data;m.put(RUN/'prior_selected_originals'/name,data)
        if set(wanted)!=set(selected):raise ValueError('All original completed components retained')
    saved(m,'PRIOR_ARCHIVE_FULL_READBACK.json',{'passed':True,'archive':actual,'members':len(rows)+1,'member_hashes':rows,
        'all_member_SHA_CRC_EOF':True,'original_normal_passed':False,'old_scientific_attempt_reexecuted':False})
    result=json.loads(selected['qualification/RESULT.json'])
    cases=json.loads(selected['qualification/ENVIRONMENT_CASES_RESULT.json'])
    chain=json.loads(selected['qualification/NORMAL_PARENT_CHAIN_RESULT.json'])
    cargo=json.loads(selected['qualification/CARGO_IDENTITY_TEST.PROCESS.json'])
    oldmf=json.loads(selected['source/PREPARATION_MANIFEST.json'])
    before=json.loads(selected['qualification/SOURCE_BEFORE.json']);after=json.loads(selected['qualification/SOURCE_AFTER.json'])
    static=json.loads(selected['qualification/STATIC_RESULT.json'])
    if (result['passed'] is not False or result['scientific_calls']!=0 or result['finalization_errors']
        or result['error']['message']!='Retained command failed: ACTUAL_N2_VALIDATE_ONLY'):raise ValueError('Specific retained preparation failure')
    if (cases['passed'] is not True or cases['attempted']!=4 or cases['accepted']!=1 or cases['rejected']!=3
        or cases['processes_started']!=0 or len(cases['cases'])!=4 or not all(r['passed'] for r in cases['cases'])):raise ValueError('Four actually completed environment cases')
    if (chain['passed'] is not True or chain['normal_parent']!=OLD_JOB or chain['rust_parent']!=OLD_JOB
        or chain['python_child']['job_id']!=OLD_JOB or chain['scientific_imports']!=0 or chain['registered_worker_inspections']!=1
        or chain['old17_tests_replayed']!=0):raise ValueError('Actual normal to Rust to Python chain')
    if cargo['exit_code']!=0 or cargo['error'] is not None:raise ValueError('Actual Rust test exit')
    for tag in ('stdout','stderr'):
        if ref(selected['qualification/CARGO_IDENTITY_TEST.'+tag+'.original'])!=part(cargo[tag]):raise ValueError('Complete original Cargo streams')
    if b'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 17 filtered out;' not in selected['qualification/CARGO_IDENTITY_TEST.stdout.original']:raise ValueError('Exactly one original Rust test')
    if before!=oldmf['files'] or after!={'files':before,'unchanged':True} or static['passed'] is not True or static['candidate_imports']!=0:raise ValueError('Original complete sources/AST')
    if ref(selected['source/worker_v5/SOURCE_MANIFEST.json'])!=WORKER_MANIFEST or ref(selected['source/host_profile_v2/SOURCE_MANIFEST.json'])!=OLD_HOST_MANIFEST:raise ValueError('Exact tested source bindings')
    current=part(m.record(OLD_SOURCE/'worker_v5/SOURCE_MANIFEST.json'))
    if current!=WORKER_MANIFEST:raise ValueError('Current V5 manifest unchanged')
    current_mf=json.loads((OLD_SOURCE/'worker_v5/SOURCE_MANIFEST.json').read_bytes())
    for row in current_mf['members']:
        got=m.record(OLD_SOURCE/'worker_v5'/row['path'])
        if part(got)!=part(row) or got['nlink']!=1:raise ValueError('Actual worker source changed')
    # The exact tested propagation and production limits functions are reused.
    def functions(raw):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
    oldfun=functions(selected['source/host_profile_v2/run_dispatch.py']);newfun=functions((SOURCE/'host_profile_v2r2/run_dispatch.py').read_bytes())
    if any(newfun[n]!=oldfun[n] for n in ('dispatch_environment','child_limits')):raise ValueError('Tested environment and scientific limit functions must be unchanged')
    return {'completed_pure_cases':4,'completed_Rust_tests':1,'new_pure_cases':0,'new_Rust_tests':0,
        'original_failed_normal_job':OLD_JOB,'original_preparation_passed':False,'original_status_preserved':True,
        'archive':actual,'worker_manifest':WORKER_MANIFEST,'unchanged_environment_constructor_AST':True,
        'unchanged_scientific_child_limits_AST':True}
def archive(m,mf):
    selected=[(p,'source/'+p.relative_to(SOURCE).as_posix()) for p in sorted(SOURCE.rglob('*')) if p.is_file()]
    selected.extend((p,'run/'+p.relative_to(RUN).as_posix()) for p in sorted(RUN.rglob('*')) if p.is_file())
    validation=ROOT/'artifact_validation_v2r2'
    if validation.exists():selected.extend((p,'artifact_validation_v2r2/'+p.relative_to(validation).as_posix()) for p in sorted(validation.rglob('*')) if p.is_file())
    rows=[{'name':name,**m.record(p)} for p,name in selected]
    if any(row['nlink']!=1 for row in rows):raise ValueError('Single-link originals')
    manifest=ROOT/'R2_PREPARATION_FILE_MANIFEST.json';m.put(manifest,canonical({'members':rows}))
    target=ROOT/'RUNTIME_IDENTITY_QUALIFICATION_R2.zip'
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for p,name in selected:z.write(p,name)
        z.write(manifest,manifest.name)
    with target.open('rb') as f:os.fsync(f.fileno())
    with zipfile.ZipFile(target) as z:
        if len(z.namelist())!=len(rows)+1 or z.testzip() is not None:raise ValueError('Complete R2 archive CRC/members')
        for row in rows:
            if ref(z.read(row['name']))!=part(row):raise ValueError('Complete R2 archive SHA/EOF')
    receipt={'path':str(target),**m.record(target),'members':len(rows)+1,'full_SHA_CRC_EOF':True}
    m.put(ROOT/'R2_PREPARATION_ARCHIVE_RECEIPT.json',canonical(receipt));return receipt
def main():
    p=argparse.ArgumentParser();p.add_argument('--archive',required=True);p.add_argument('--sha256',required=True);a=p.parse_args()
    m=helper();RUN.mkdir(mode=0o700,exist_ok=False);os.umask(0o077);start=time.monotonic();mf=None;answer=None;error=None;final=[];receipt=None
    resource.setrlimit(resource.RLIMIT_CPU,(260,260));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    try:
        mf=materialize(m,a.archive,a.sha256);before=source_rows(m,mf);saved(m,'SOURCE_BEFORE.json',before)
        if before!=mf['files']:raise ValueError('Exact R2 source before')
        compiled=[]
        for name in mf['files']:
            if name.endswith('.py'):compile(ast.parse((SOURCE/name).read_bytes(),filename=name),name,'exec');compiled.append(name)
        saved(m,'STATIC_RESULT.json',{'passed':True,'AST_only':compiled,'candidate_imports':0})
        inherited=prior(m);saved(m,'PRIOR_COMPONENT_ADMISSION.json',inherited)
        host=SOURCE/'host_profile_v2r2';sys.path.insert(0,str(host))
        from run_dispatch import dispatch_environment
        parent=os.environ.get('HEPTA_RUNTIME_JOB_ID');env=dispatch_environment(parent)
        limits={'actual_parent_RLIMIT_CPU':list(resource.getrlimit(resource.RLIMIT_CPU)),
            'validation_child_RLIMIT_CPU':[60,60],'scientific_child_RLIMIT_CPU_unchanged_not_executed':[60,450],
            'normal_parent_job_id':parent,'production_budget_changed':False}
        saved(m,'LIMIT_COMPATIBILITY.json',limits)
        if limits['actual_parent_RLIMIT_CPU']!=[260,260] or 60>limits['actual_parent_RLIMIT_CPU'][1]:raise ValueError('Finite parent/child hard compatibility')
        h=m.load_helpers();hmf=part(m.record(host/'SOURCE_MANIFEST.json'))
        returned=h.command(RUN,'ACTUAL_N2_VALIDATE_ONLY',['/usr/bin/python3.14','-B',str(host/'run_dispatch.py'),
            '--mode','validate-only','--source-manifest-sha256',hmf['sha256']],env,60)
        validate=json.loads((ROOT/'artifact_validation_v2r2/OUTER_RESULT.json').read_bytes())
        actual=json.loads((ROOT/'artifact_validation_v2r2/ACTUAL_RETURN.json').read_bytes())
        if (validate['passed'] is not True or validate['execute'] is not False or validate['finalization_errors']
            or actual['new_python_child_calls']!=0 or actual['new_scientific_calls']!=0
            or actual['actual_body_summary']['tensor_words']!=835449 or actual['actual_body_summary']['leaf_words']!=84):raise ValueError('Complete original N2 artifact-only admission')
        answer={'pure_cases':4,'pure_accepted':1,'pure_rejected':3,'rust_tests_passed':1,'old17_tests_replayed':0,
            'new_pure_cases':0,'new_rust_tests':0,'inherited_component_admission':inherited,
            'normal_parent_job_id':parent,'propagation_test_normal_job_id':OLD_JOB,'actual_N2_validate_only':returned,
            'real_main_types':True,'stub_types':False,'registered_worker_inspections_new':0,
            'model_native_codec_FD_VJP_target_calls':0,'scientific_dispatches':0,'scientific_authorization':False}
    except BaseException as e:
        error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()};saved(m,'FAILURE.original.json',error)
    finally:
        if mf is not None:
            try:
                after=source_rows(m,mf);saved(m,'SOURCE_AFTER.json',{'files':after,'unchanged':after==mf['files']})
                if after!=mf['files']:raise ValueError('R2 source changed')
            except BaseException as e:final.append({'stage':'source_after','error':repr(e)})
        bindings={'worker_manifest':WORKER_MANIFEST,'host_manifest':part(m.record(SOURCE/'host_profile_v2r2/SOURCE_MANIFEST.json'))} if mf is not None else None
        saved(m,'RESULT.json',{'schema':'ndu.normal-parent-qualification.actual.v2r2','passed':error is None and not final,
            'result':answer,'error':error,'finalization_errors':list(final),'source_bindings':bindings,
            'wall_seconds':time.monotonic()-start,'scientific_calls':0,'no_automatic_retry':True,
            'original_preparation_failed_status_preserved':True})
        if mf is not None:
            try:receipt=archive(m,mf)
            except BaseException as e:final.append({'stage':'archive','error':repr(e)});saved(m,'FINALIZATION_FAILURE.json',final)
        terminal={'passed':error is None and not final,'result':m.record(RUN/'RESULT.json'),'archive':receipt,
            'error':error,'finalization_errors':final,'scientific_calls':0,'inherited_4_pure_plus_1_Rust_not_replayed':True}
        m.put(ROOT/'R2_PREPARATION_OUTER_RESULT.json',canonical(terminal));print(json.dumps(terminal,sort_keys=True),flush=True)
    return 0 if terminal['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
