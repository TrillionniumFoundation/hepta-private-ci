"""Build and qualify a new CPU28 runtime interface without changing its method."""
from pathlib import Path
import ast
import base64
import gzip
import hashlib
import json
import os
import sys
import zipfile

OLD = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1')
ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-recovery-93254713-v1')
ENV = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-cpu28-runtime-93254713-v1')
OLD_SHA = '9279fbd4994e70a142cbbf3f79d42a672355d1223e0d7f396717ec707cae4825'
OLD_LOCK = {'path':str(OLD / 'ENCODER_LOCK.original.json'),'bytes':454845,'sha256':'93db30c583ed5b22ea5394308315c2fa9f77d6997e4c65b4ac6992c8bcd6d538'}
KEY = 'ndu-prospective-cpu28-runtime-recovery-93254713-v1'
ENV_KEY = 'ndu-prospective-cpu28-runtime-metadata-93254713-v1'


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def read(path, cap, expected=None):
    path=Path(path)
    assert path.is_absolute() and all(not p.is_symlink() for p in (path,*path.parents))
    before=path.stat();assert path.is_file() and before.st_nlink==1 and before.st_size<=cap
    raw=path.read_bytes();after=path.stat()
    assert all(getattr(before,k)==getattr(after,k) for k in ('st_dev','st_ino','st_nlink','st_size','st_mtime_ns','st_ctime_ns'))
    assert len(raw)==before.st_size
    if expected is not None:assert pin(raw)=={k:expected[k] for k in ('bytes','sha256')}
    return raw


def write(path,raw):
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    assert read(path,len(raw))==raw
    return {'path':str(path),**pin(raw)}


def decoded(raw):
    obj=json.loads(raw)
    if 'content' in obj:
        assert obj.get('isError') is not True
        return obj['structuredContent'] if obj.get('structuredContent') is not None else json.loads(next(x['text'] for x in obj['content'] if x['type']=='text'))
    return obj


def main():
    spec=json.load(sys.stdin)
    oldraw=read(OLD/'source/SOURCE_MANIFEST.json',1<<20)
    assert pin(oldraw)['sha256']==OLD_SHA
    oldmf=json.loads(oldraw)
    oldfiles={n:read(OLD/'source'/n,2<<20,v) for n,v in oldmf['files'].items()}
    oldfiles['SOURCE_MANIFEST.json']=oldraw
    envraw=read(ENV/'RESULT.json',1<<20,spec['environment_result'])
    env=json.loads(envraw)
    assert env['passed'] is True and env['all_package_code_and_native_bytes_identical'] is True
    assert env['all_metadata_differences_exactly_explained_by_explicit_path_relocation'] is True
    assert env['python']['executable']==str(ENV/'venv/bin/python')
    assert spec['environment_normal_request']['idempotency_key']=='ndu-cpu28-offline-environment-rebuild-93254713-v2'
    status=decoded(spec['environment_normal']['status'])
    assert status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] is True
    ROOT.mkdir(mode=0o700,exist_ok=False)
    source=ROOT/'source';source.mkdir(mode=0o700)
    evidence=ROOT/'recovery_evidence';evidence.mkdir(mode=0o700)
    (ROOT/'metadata_normals').mkdir(mode=0o700)
    write(ROOT/'BUILDER_INPUT.original.json',canonical(spec))
    files={n:b for n,b in oldfiles.items() if n!='SOURCE_MANIFEST.json'}
    evidence_files={}
    for k,raw in spec['failed_normal'].items():evidence_files['PRIOR_NORMAL_'+k.upper()+'.json']=raw.encode()
    for k,raw in spec['environment_normal'].items():evidence_files['ENVIRONMENT_NORMAL_'+k.upper()+'.json']=raw.encode()
    failed_receipt=json.loads(decoded(spec['failed_normal']['logs'])['stdout']['text'])
    assert failed_receipt['passed'] is False and failed_receipt['scientific_archive'] is None and failed_receipt['process']['child_exit_code'] is None
    evidence_files['PRIOR_CPU_CONTROLS.original.zip']=read(OLD/'first_encoder_v1/CPU_CONTROLS.original.zip',8<<20,failed_receipt['controls_archive'])
    evidence_files['ORIGINAL_PRESELECTION_LOCK.json']=read(OLD/'ENCODER_LOCK.original.json',2<<20,OLD_LOCK)
    evidence_files['ENVIRONMENT_RECOVERY_RESULT.json']=envraw
    evidence_files['ORIGINAL_VENV_MANIFEST.json']=read(ENV/'OLD_VENV_MANIFEST.original.json',8<<20,env['original_environment_manifest'])
    evidence_files['RECOVERED_VENV_MANIFEST.json']=read(env['complete_environment_manifest']['path'],8<<20,env['complete_environment_manifest'])
    evidence_files['WHEEL_RECOVERY_RESULT.json']=read(env['preceding_asset_recovery']['path'],1<<20,env['preceding_asset_recovery'])
    for name,raw in evidence_files.items():write(evidence/name,raw)
    original_packet=gzip.compress(canonical({'files':{n:base64.b64encode(b).decode() for n,b in oldfiles.items()}}),mtime=0)
    files['ORIGINAL_CPU_SOURCE.json.gz']=original_packet
    plan=json.loads(files['CPU_PLAN.json'])
    plan.update(root=str(ROOT),output='first_encoder_r1',python=str(ENV/'venv/bin/python'),idempotency_key=KEY,CPU_current_metadata_normal=None)
    files['CPU_PLAN.json']=canonical(plan)
    envreq=json.loads(files['ENVIRONMENT_REQUIREMENT.json'])
    envreq['python'].update(executable=str(ENV/'venv/bin/python'),path=str(ENV/'venv/bin/python'))
    files['ENVIRONMENT_REQUIREMENT.json']=canonical(envreq)
    for name in ('ENCODER_REQUEST.template.json','ENVIRONMENT_REQUEST.template.json'):
        q=json.loads(files[name])
        def newpath(text):
            return text.replace(str(OLD),str(ROOT)).replace('/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-recovery-20261226-v4/environment_v4/venv/bin/python',str(ENV/'venv/bin/python'))
        q['args']=[newpath(x) for x in q['args']]
        q['cwd']=str(ROOT);q['executable']=newpath(q['executable'])
        q['idempotency_key']=KEY if name.startswith('ENCODER') else ENV_KEY
        files[name]=canonical(q)
    profile={'schema':'ndu.cpu28.explicit-runtime-recovery-profile.v1',
             'original_source_manifest_sha256':OLD_SHA,'original_source_packet':pin(original_packet),
             'runtime_interface_members':['CPU_PLAN.json','ENVIRONMENT_REQUIREMENT.json','ENCODER_REQUEST.template.json',
                'ENVIRONMENT_REQUEST.template.json','cpu_lock.py','execute_cpu_encoder.py','admit_encoder.py','environment_probe.py'],
             'original_failed_job':'1a2b89204ea-49c7-52a','original_failure_message':failed_receipt['process']['error']['message'],
             'original_failed_controls_archive':failed_receipt['controls_archive'],
             'original_failed_normal':{k:pin(v.encode()) for k,v in spec['failed_normal'].items()},
             'environment_normal_originals':{k:pin(v.encode()) for k,v in spec['environment_normal'].items()},
             'environment_recovery_job':status['job_id'],
             'environment_recovery_key':spec['environment_normal_request']['idempotency_key'],
             'environment_recovery_result':spec['environment_result'],'recovery_python':str(ENV/'venv/bin/python'),
             'original_preselection_lock':OLD_LOCK,
             'preparation_plan_identity':'fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8',
             'evidence_members':{n:pin(b) for n,b in evidence_files.items()},
             'selection_already_fixed_before_runtime_recovery':True,'fixed_scientific_method_changed':False,
             'runtime_interface_is_a_new_version':True,'original_failed_once_key_replayed':False,
             'new_target_or_media_reads':0,'candidate_updates_or_reselection':0}
    files['RECOVERY_PROFILE.json']=canonical(profile)
    files['cpu_recovery.py']=spec['helper_source'].encode()

    text=files['cpu_lock.py'].decode()
    old="'resource_contract': plan, 'selector_has_not_run': True, 'seven_video_inputs_included': False,"
    new="""'resource_contract': plan, 'selector_has_not_run': False, 'seven_video_inputs_included': False,
            'selection_preserved_from_original_plan': True,
            'original_preselection_lock': parse(stable(source / 'RECOVERY_PROFILE.json',1<<20))['original_preselection_lock'],
            'runtime_recovery_profile': descriptor(stable(source / 'RECOVERY_PROFILE.json',1<<20)),"""
    assert text.count(old)==1;text=text.replace(old,new)
    files['cpu_lock.py']=text.encode()
    text=files['execute_cpu_encoder.py'].decode()
    old="before=source_gate(source,args.source_manifest_sha256);save('SOURCE_BEFORE.json',before)"
    new=old+"\n        from cpu_recovery import admit_before,admit_after\n        admit_before(source,controls)"
    assert text.count(old)==1;text=text.replace(old,new)
    old="and type(pub['commit']) is str and re.fullmatch('[0-9a-f]{40}',pub['commit'])"
    new="and pub['commit']=='sha256:'+args.source_manifest_sha256\n             and pub['source_publication_kind']=='immutable_runtime_source_package'"
    assert text.count(old)==1;text=text.replace(old,new)
    old="need(after==input_before,'All public input bytes unchanged');save('PUBLIC_INPUT_AFTER.json',after)"
    new=old+"\n        admit_after(source,controls)"
    assert text.count(old)==1;text=text.replace(old,new)
    files['execute_cpu_encoder.py']=text.encode()
    text=files['admit_encoder.py'].decode()
    old="admission = {'schema':'ndu.modal4.cpu-encoder-admission.v1'"
    new="""from cpu_recovery import saved_admission
    runtime_recovery = saved_admission(source, controls)
    admission = {'runtime_recovery':runtime_recovery,'schema':'ndu.modal4.cpu-encoder-admission.v1'"""
    assert text.count(old)==1;text=text.replace(old,new)
    files['admit_encoder.py']=text.encode()
    text=files['environment_probe.py'].decode()
    text=text.replace('Freeze actual CPU environment and assets before selection; zero model imports.',
                      'Qualify the recovered runtime for the already fixed cohort; zero model imports.')
    files['environment_probe.py']=text.encode()
    methods_unchanged={n:pin(files[n]) for n in oldmf['files'] if n not in profile['runtime_interface_members']}
    assert all(methods_unchanged[n]==oldmf['files'][n] for n in methods_unchanged)
    for name,raw in files.items():
        if name.endswith('.py'):ast.parse(raw,filename=name)
        write(source/name,raw)
    mf={'schema':oldmf['schema'],'files':{n:pin(b) for n,b in sorted(files.items())}}
    mfraw=canonical(mf);mfpin=write(source/'SOURCE_MANIFEST.json',mfraw)
    sys.path.insert(0,str(source))
    import cpu_recovery
    from cpu_environment import source_gate
    source_gate(source,mfpin['sha256'])
    preflight=ROOT/'preflight_v1';preflight.mkdir(mode=0o700)
    before=cpu_recovery.admit_before(source,preflight)
    after=cpu_recovery.admit_after(source,preflight)
    assert before['environment_before']==after
    source_gate(source,mfpin['sha256'])
    packet=canonical({'schema':'ndu.cpu28.runtime-recovery-source-packet.v1',
        'source_manifest_sha256':mfpin['sha256'],
        'files':{n:base64.b64encode(b).decode() for n,b in {**files,'SOURCE_MANIFEST.json':mfraw}.items()}})
    packet_pin=write(ROOT/'SOURCE_PACKET.json.gz',gzip.compress(packet,mtime=0))
    archive=ROOT/'SOURCE.original.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for name in sorted(files):z.write(source/name,name)
        z.write(source/'SOURCE_MANIFEST.json','SOURCE_MANIFEST.json')
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist())==set(files)|{'SOURCE_MANIFEST.json'}
        for name in z.namelist():
            assert z.read(name)==(mfraw if name=='SOURCE_MANIFEST.json' else files[name])
    review={'schema':'ndu.cpu28.runtime-recovery-static-and-zero-call-review.v1','passed':True,
        'source_manifest':mfpin,'original_source_manifest_sha256':OLD_SHA,
        'runtime_interface_changes':{n:{'old':pin(oldfiles[n]),'new':pin(files[n])} for n in profile['runtime_interface_members']},
        'numerical_and_retention_members_identical':methods_unchanged,
        'new_encoder_model_media_or_target_calls':0,
        'preflight_full_failure_and_environment_admission':before,
        'old_plan_identity_preserved':profile['preparation_plan_identity'],
        'new_runtime_contract':plan,'source_packet':packet_pin,
        'source_archive':{'path':str(archive),**pin(read(archive,4<<20))},
        'complete_source_and_archive_readback':True,
        'source_publication_kind':'immutable_runtime_source_package','preexecution_GitHub_commit':None}
    reviewpin=write(ROOT/'PREPARATION_RESULT.json',canonical(review))
    print(json.dumps({'passed':True,'source_manifest':mfpin,'source_packet':packet_pin,
                      'source_archive':review['source_archive'],'result':reviewpin,
                      'numerical_members_unchanged':len(methods_unchanged),
                      'new_model_calls':0,'original_once_key_replayed':False},sort_keys=True,separators=(',',':')))


if __name__=='__main__':
    main()

