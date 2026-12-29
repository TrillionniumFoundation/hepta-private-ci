"""Admit a real successful compile-only producer and copy its actual ELFs."""
import hashlib,re
from pathlib import Path
from qio import parse,identity,read,write,save,retain_file,normal,relative,archive_verify

BUILD=Path('/home/qian-qi/work/ndu-multinoise-native-reference-29c21622-20261226-v1/first_compile_v1')
def retain_build(out,name,cap=4<<20):
    raw=read(BUILD/name,cap);write(out/'compile_originals'/name,raw);return parse(raw)
def admit(binding,config,out):
    if (binding.get('schema')!='ndu.multinoise.actual-compile-binding.v1' or binding.get('compile_output')!=str(BUILD)
        or binding.get('native_source_manifest_sha256')!=config['native_source_manifest_sha256']
        or binding.get('native_executor_manifest_sha256')!=config['native_executor_manifest_sha256']
        or re.fullmatch('[0-9a-f]{40}',binding.get('compile_commit','')) is None):raise ValueError('Actual compile binding schema/source')
    status=parse(retain_file(out,'compile_NORMAL_STATUS.original.json',binding['normal_status']))
    logs=parse(retain_file(out,'compile_NORMAL_LOGS.original.json',binding['normal_logs']))
    streams=normal(status,logs,binding['normal_job_id'])
    for name,raw in streams.items():write(out/('compile_normal_'+name+'.original'),raw)
    stdout=parse(streams['stdout']);receipt=parse(retain_file(out,'compile_RECEIPT.original.json',binding['receipt']))
    if (receipt.get('passed') is not True or receipt.get('finalization_errors')!=[]
        or stdout.get('passed') is not True or stdout.get('error') is not None or stdout.get('finalization_errors')!=[]
        or stdout.get('candidate_numeric_executions')!=0 or streams['stderr']!=b''):raise ValueError('Actual build terminal/receipt success')
    result=retain_build(out,'RESULT.json')
    if (result!=receipt['result'] or result.get('passed') is not True or result.get('error') is not None
        or result.get('normal_job_id')!=binding['normal_job_id'] or result.get('candidate_numeric_executions')!=0
        or result.get('test_executions')!=0 or result.get('model_native_target_calls')!=0 or len(result['children'])!=3):raise ValueError('Compile-only result original')
    for tag,declared in zip(('VERSION','WORKER_BUILD','TEST_BUILD'),result['children']):
        actual=retain_build(out,tag+'.PROCESS.json');request=retain_build(out,tag+'.REQUEST.json')
        if (actual!=declared or actual.get('exit_code')!=0 or actual.get('timed_out') is not False
            or actual.get('error') is not None or request.get('candidate_binary_execution') is not False
            or request.get('normal_job_id')!=binding['normal_job_id']):raise ValueError('Three real compiler process receipts')
        for stream in ('stdout','stderr'):
            raw=read(BUILD/(tag+'.'+stream+'.original'),16<<20)
            if write(out/'compile_originals'/(tag+'.'+stream+'.original'),raw)!=actual[stream]:raise ValueError('Complete compiler stream original')
    publication=retain_build(out,'PUBLICATION.original.json')
    if publication.get('publication_verified') is not True or publication.get('commit')!=binding['compile_commit'] or publication.get('files')!=config['native_published_files']:raise ValueError('Published exact native source')
    before=retain_build(out,'SOURCE_BEFORE.json');after=retain_build(out,'SOURCE_AFTER.json')
    if before.get('files')!=config['native_published_files'] or after.get('files')!=before['files'] or after.get('unchanged') is not True:raise ValueError('Complete source-before/after identity')
    for row in config['native_published_files']:
        if identity(BUILD/'frozen_source'/relative(row['name']),1<<20)!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('Frozen actual compiler input words')
    environment=retain_build(out,'SELECTED_BUILD_INPUTS_BEFORE.json')
    if retain_build(out,'SELECTED_BUILD_INPUTS_AFTER.json')!=environment:raise ValueError('Compile build input stability')
    mf_raw=read(BUILD/'FILE_MANIFEST.json',4<<20);write(out/'compile_originals/FILE_MANIFEST.json',mf_raw)
    rows=parse(mf_raw)['files']+[{'name':'FILE_MANIFEST.json','bytes':len(mf_raw),'sha256':hashlib.sha256(mf_raw).hexdigest()}]
    archive=binding['archive']
    if receipt['archive']!=stdout['archive'] or receipt['archive']['archive']!=archive['path'] or any(receipt['archive'][k]!=archive[k] for k in ('bytes','sha256','members')):raise ValueError('Actual complete build archive binding')
    saved_archive=archive_verify(archive['path'],archive,rows);save(out/'COMPILE_ARCHIVE_READBACK.json',saved_archive)
    artifacts=retain_build(out,'ARTIFACTS.json')
    if artifacts.get('candidate_executions')!=0 or artifacts.get('test_executions')!=0:raise ValueError('Unexecuted build artifacts')
    paths={}
    for role,name in [('worker','multinoise_reference'),('tests','multinoise_tests')]:
        desc=binding['artifacts'][role];pin=artifacts['files'][name]
        if desc['path']!=str(BUILD/'artifacts'/name) or {k:desc[k] for k in ('bytes','sha256')}!=pin:raise ValueError('Exact actual compiled artifact')
        raw=read(desc['path'],64<<20)
        if len(raw)<64 or raw[:6]!=b'\x7fELF\x02\x01' or int.from_bytes(raw[18:20],'little')!=62:raise ValueError('Actual x86_64 ELF artifact')
        p=out/'artifacts'/name
        if write(p,raw)!=pin:raise ValueError('Copied compiled ELF bytes')
        p.chmod(0o500);paths[role]=(p,pin)
    profile_raw=read(BUILD/'frozen_source/source/PROFILE.json');matrix_raw=read(BUILD/'frozen_source/source/TEST_MATRIX.json')
    if hashlib.sha256(profile_raw).hexdigest()!=config['native_profile_sha256']:raise ValueError('Compiled profile original')
    write(out/'NATIVE_PROFILE.original.json',profile_raw);write(out/'NATIVE_TEST_MATRIX.original.json',matrix_raw)
    save(out/'COMPILE_ADMISSION.json',{'passed':True,'job':binding['normal_job_id'],'actual_artifacts':binding['artifacts'],
        'native_source_manifest_sha256':config['native_source_manifest_sha256'],'compile_archive':saved_archive,'recompiled':False})
    return paths,parse(matrix_raw)
