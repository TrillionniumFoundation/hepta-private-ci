"""One bounded normal-host provenance qualification, zero scientific dispatch.

The four environment admission cases are pure. The one Rust test uses the
actual unchanged NativeExecutionAdapter and real artifact-inspection child.
The final existing dispatcher is used in validate-only mode, with no worker.
"""
from __future__ import annotations
import argparse,ast,hashlib,importlib.util,io,json,os,resource,shutil,stat,sys,time,tomllib,traceback,zipfile
from pathlib import Path

ROOT=Path('/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v2')
SOURCE=ROOT/'source'
RUN=ROOT/'runtime_identity_qualification_v1'
OLD_SOURCE=Path('/home/qian-qi/work/ndu-bounded-numeric-worker-interface-29c21622-20261226-v1/source')
OLD_MF='8d6fdd1a00a2b7620ff267869f8056c4f63d26edfa965c0899e35cbb975f99c5'
TEST='normal_runtime_identity_crosses_registered_worker_env_clear'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def record(path,cap=256<<20):
    path=Path(path)
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('Nonsymlink original')
    h=hashlib.sha256();n=0
    with path.open('rb') as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or not 0<=a.st_size<=cap:raise ValueError('Bounded regular original')
        for block in iter(lambda:f.read(1<<20),b''):h.update(block);n+=len(block)
        b=os.fstat(f.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if token(a)!=token(b) or n!=a.st_size:raise ValueError('Original changed')
    return {'bytes':n,'sha256':h.hexdigest(),'nlink':b.st_nlink}
def put(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if type(raw) is not bytes or any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('Owned source bytes')
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    ref=record(path,max(1,len(raw)))
    if (ref['bytes'],ref['sha256'],ref['nlink'])!=(len(raw),sha(raw),1):raise ValueError('Exact output readback')
    return ref
def save(name,value):return put(RUN/name,canonical(value))
def checked(path,ref,cap):
    actual=record(path,cap)
    if (actual['bytes'],actual['sha256'],actual['nlink'])!=(ref['bytes'],ref['sha256'],1):raise ValueError('Original identity')
    raw=Path(path).read_bytes()
    if len(raw)!=actual['bytes'] or sha(raw)!=actual['sha256']:raise ValueError('Readback identity')
    return raw
def relative(root,name):
    if type(name) is not str or name.startswith('/') or any(p in ('','.','..') for p in name.split('/')):raise ValueError('Canonical member')
    p=root/name
    if any(q.is_symlink() for q in (p,*p.parents)):raise ValueError('No symlink member')
    return p
def materialize(path,expected):
    raw=Path(path).read_bytes()
    if len(raw)>1<<20 or sha(raw)!=expected:raise ValueError('Exact source ZIP')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or len(names)>256:raise ValueError('Bounded unique sources')
        mf=json.loads(z.read('PREPARATION_MANIFEST.json'))
        if set(names)!={'PREPARATION_MANIFEST.json'}|set(mf['files']):raise ValueError('Exact complete source closure')
        SOURCE.mkdir(mode=0o700,exist_ok=False)
        for name in names:
            b=z.read(name)
            if len(b)>1<<20:raise ValueError('Source member cap')
            if name!='PREPARATION_MANIFEST.json' and {'bytes':len(b),'sha256':sha(b)}!=mf['files'][name]:raise ValueError('Source member hash')
            put(relative(SOURCE,name),b)
    if (SOURCE/'qualification/run_runtime_identity.py').read_bytes()!=Path(__file__).read_bytes():raise ValueError('Frozen executed preparer')
    return mf
def source_rows(mf):
    return {n:{k:record(relative(SOURCE,n))[k] for k in ('bytes','sha256')} for n in mf['files']}
def load_helpers():
    raw=(OLD_SOURCE/'SOURCE_MANIFEST.json').read_bytes()
    if sha(raw)!=OLD_MF:raise ValueError('Original published helper manifest')
    old=json.loads(raw);row=next(x for x in old['members'] if x['path']=='compile/run_worker_contracts.py')
    p=OLD_SOURCE/row['path'];checked(p,row,1<<20)
    spec=importlib.util.spec_from_file_location('original_compile_helpers',p);h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
    return h
def perform(mf):
    worker=SOURCE/'worker_v5';host=SOURCE/'host_profile_v2'
    before=source_rows(mf);save('SOURCE_BEFORE.json',before)
    if before!=mf['files']:raise ValueError('Complete source admission')
    compiled=[]
    for name in mf['files']:
        if name.endswith('.py'):
            raw=relative(SOURCE,name).read_bytes();compile(ast.parse(raw,filename=name),name,'exec');compiled.append(name)
    save('STATIC_RESULT.json',{'passed':True,'ast_compile_only':compiled,'candidate_imports':0})
    sys.path.insert(0,str(host))
    from run_dispatch import dispatch_environment
    parent=os.environ.get('HEPTA_RUNTIME_JOB_ID')
    save('PARENT_NORMAL_ENV.original.json',{'job_id':parent,'pid':os.getpid(),'ppid':os.getppid(),
        'source':'actual normal process environment','provenance_only':True,'authority':'DENY_ALL'})
    cases=[]
    for name,value,want in [('actual_parent',parent,True),('missing',None,False),('empty','',False),('malformed','not-a-normal-id',False)]:
        save('cases/'+name+'.request.json',{'input':value,'expected_accept':want,'synthetic_rejection':not want})
        result=None;error=None
        try:result=dispatch_environment(value)
        except BaseException as e:error={'type':type(e).__name__,'message':str(e)}
        returned={'result':result,'error':error};save('cases/'+name+'.return.json',returned)
        if want:
            if error is not None or result.get('HEPTA_RUNTIME_JOB_ID')!=parent:raise ValueError('Actual identity lost')
            if set(result)!={'PATH','PYTHONNOUSERSITE','PYTHONDONTWRITEBYTECODE','HEPTA_RUNTIME_JOB_ID','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'}:raise ValueError('Fixed environment allowlist')
        elif result is not None or error!={'type':'ValueError','message':'Original normal runtime job identity required'}:raise ValueError('Required pre-dispatch rejection')
        cases.append({'name':name,'passed':True,'accepted':want})
    save('ENVIRONMENT_CASES_RESULT.json',{'passed':True,'cases':cases,'attempted':4,'accepted':1,'rejected':3,'processes_started':0})
    h=load_helpers();tools={}
    for name,want in h.TOOLS.items():
        ref=h.identity(h.TOOLBIN/name);tools[name]={'path':str(h.TOOLBIN/name),**ref}
        if (ref['bytes'],ref['sha256'])!=want:raise ValueError('Pinned real Rust tool')
    save('TOOL_IDENTITIES.json',tools)
    py=record('/usr/bin/python3.14');save('PYTHON_IDENTITY.json',py)
    if (py['bytes'],py['sha256'])!=(7477160,'52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'):raise ValueError('Fixed actual Python')
    free=shutil.disk_usage(ROOT).free;save('RESOURCE_ADMISSION.json',{'free_bytes':free,'minimum':768<<20})
    if free<768<<20:raise ValueError('Build evidence disk boundary')
    lock=(worker/'pinned_main/codex-rs/Cargo.lock').read_bytes();main_lock=tomllib.loads(lock.decode())
    save('VENDOR_MANIFEST.json',{'packages':h.vendor(RUN,main_lock),'network_downloads':0})
    ws=RUN/'build';ws.mkdir();shutil.copytree(worker/'pinned_main/codex-rs/hepta-types',ws/'hepta-types');shutil.copytree(worker/'rust',ws/'worker')
    put(ws/'Cargo.toml',(worker/'compile/WORKSPACE_Cargo.toml').read_bytes());put(ws/'Cargo.lock',lock)
    ch=RUN/'cargo_home';ch.mkdir();put(ch/'config.toml',('[net]\noffline = true\n[source.crates-io]\nreplace-with = "pinned-local"\n[source.pinned-local]\ndirectory = '+json.dumps(str(RUN/'vendor'))+'\n').encode())
    if Path('/.cargo/config').exists() or Path('/.cargo/config.toml').exists():raise ValueError('Unexpected ancestor Cargo configuration')
    testroot=RUN/'worker_test_runs';testroot.mkdir()
    # Exactly the production host's allowlist constructor supplies the one
    # actual job value. The following additions are fixed compile/test paths.
    env=dispatch_environment(parent)
    env.update(PATH=str(h.TOOLBIN)+':/usr/bin:/bin',LANG='C.UTF-8',LC_ALL='C.UTF-8',CARGO_HOME=str(ch),
        CARGO_TARGET_DIR=str(RUN/'target'),CARGO_NET_OFFLINE='true',CARGO_BUILD_JOBS='1',CARGO_INCREMENTAL='0',
        RUSTC=str(h.TOOLBIN/'rustc'),RUST_BACKTRACE='0',WORKER_TEST_ROOT=str(testroot),WORKER_SOURCES=str(worker/'python'),WORKER_PYTHON='/usr/bin/python3.14')
    common=[str(h.TOOLBIN/'cargo'),'--color','never']
    metadata=h.command(RUN,'CARGO_METADATA',common+['metadata','--offline','--format-version','1','--manifest-path',str(ws/'Cargo.toml')],env,30)
    meta=json.loads((RUN/'CARGO_METADATA.stdout.original').read_bytes());paths={p['name']:p['manifest_path'] for p in meta['packages'] if p['source'] is None}
    if paths!={'codex-hepta-types':str(ws/'hepta-types/Cargo.toml'),'codex-hepta-bounded-numeric-worker-proposal':str(ws/'worker/Cargo.toml')}:raise ValueError('Actual real type paths')
    resolved=(ws/'Cargo.lock').read_bytes();put(RUN/'Cargo.lock.resolved.original',resolved)
    old={(p['name'],p['version']):p for p in main_lock['package']};packages=[]
    for p in tomllib.loads(resolved.decode())['package']:
        if p['name'] in paths:
            if p['version']!='0.0.0' or 'source' in p:raise ValueError('Local package identity')
            continue
        key=(p['name'],p['version'])
        if key not in h.CRATES or key not in old or p.get('source')!=old[key].get('source') or p.get('checksum')!=old[key].get('checksum'):raise ValueError('Pinned offline dependencies')
        packages.append({'name':key[0],'version':key[1],'checksum':p['checksum']})
    if len(packages)!=10:raise ValueError('Exactly ten original registry packages')
    save('RESOLVED_LOCK_CHECK.json',{'passed':True,'packages':packages,'real_local_paths':paths})
    cargo=h.command(RUN,'CARGO_IDENTITY_TEST',common+['test','--offline','--locked','--jobs','1','--message-format=json-render-diagnostics',
        '--manifest-path',str(ws/'Cargo.toml'),'--package','codex-hepta-bounded-numeric-worker-proposal',
        '--test','worker_integration',TEST,'--','--exact','--test-threads=1','--nocapture'],env,150)
    stdout=(RUN/'CARGO_IDENTITY_TEST.stdout.original').read_bytes()
    if b'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 17 filtered out;' not in stdout:raise ValueError('Only the one new propagation test must run')
    bins=[]
    for line in stdout.splitlines():
        if not line.startswith(b'{'):continue
        item=json.loads(line)
        if item.get('reason')=='compiler-artifact' and item.get('executable'):
            p=Path(item['executable'])
            if item['target']['name']!='worker_integration' or not p.is_relative_to(RUN/'target'):raise ValueError('One expected test executable')
            ref=record(p);copied=put(RUN/'retained_binary'/p.name,p.read_bytes())
            if (ref['bytes'],ref['sha256'])!=(copied['bytes'],copied['sha256']):raise ValueError('Binary readback')
            bins.append({'original_path':str(p),'original':ref,'retained':copied})
    if len(bins)!=1 or (ws/'Cargo.lock').read_bytes()!=resolved:raise ValueError('One binary and exact locked closure')
    save('COMPILED_ARTIFACTS.json',{'test_executables':bins})
    for src,dst in [(worker/'rust',ws/'worker'),(worker/'pinned_main/codex-rs/hepta-types',ws/'hepta-types')]:
        for p in src.rglob('*'):
            if p.is_file() and p.read_bytes()!=(dst/p.relative_to(src)).read_bytes():raise ValueError('Compiled real source differs')
    observed=json.loads((testroot/'NORMAL_PARENT_ID_CHILD.original.json').read_bytes())
    rust_id=(testroot/'NORMAL_PARENT_ID_RUST.original.txt').read_bytes().decode()
    if rust_id!=parent or observed['job_id']!=parent:raise ValueError('Normal/Rust/Python identity chain')
    selected=Path((testroot/'NORMAL_PARENT_ID_RETURN_ROOT.original.txt').read_bytes().decode())
    if not selected.is_relative_to(testroot):raise ValueError('Owned original return path')
    child_body=json.loads((selected/'science/BODY_RETURN.original.json').read_bytes())
    if any(child_body[k]!=0 for k in ('model_calls','native_calls','codec_calls','fd_calls','target_reads')) or child_body['scientific_entry_imported'] is not False:raise ValueError('Pure environment scope')
    save('NORMAL_PARENT_CHAIN_RESULT.json',{'passed':True,'normal_parent':parent,'rust_parent':rust_id,'python_child':observed,
        'child_output':str(selected),'registered_worker_inspections':1,'scientific_imports':0,'old17_tests_replayed':0})
    # Retained original N2 artifact admission through the same dispatcher ELF;
    # validate-only never starts its Python numeric worker.
    host_mf=record(host/'SOURCE_MANIFEST.json')
    admission=h.command(RUN,'ACTUAL_N2_VALIDATE_ONLY',['/usr/bin/python3.14','-B',str(host/'run_dispatch.py'),
        '--mode','validate-only','--source-manifest-sha256',host_mf['sha256']],dispatch_environment(parent),60)
    validated=json.loads((ROOT/'artifact_validation_v2/OUTER_RESULT.json').read_bytes())
    if validated['passed'] is not True or validated['execute'] is not False or validated['finalization_errors']:raise ValueError('Actual retained N2 admission')
    return {'pure_cases':4,'pure_accepted':1,'pure_rejected':3,'rust_tests_passed':1,'old17_tests_replayed':0,
        'cargo_metadata':metadata,'cargo_test':cargo,'actual_N2_validate_only':admission,'normal_parent_job_id':parent,
        'real_main_types':True,'stub_types':False,'registered_worker_inspections':1,
        'model_native_codec_FD_VJP_target_calls':0,'scientific_dispatches':0,'scientific_authorization':False}
def archive(mf):
    excluded={'build','target','vendor','registry_archives','cargo_home'}
    selected=[(p,'source/'+p.relative_to(SOURCE).as_posix()) for p in sorted(SOURCE.rglob('*')) if p.is_file()]
    selected.extend((p,'qualification/'+p.relative_to(RUN).as_posix()) for p in sorted(RUN.rglob('*')) if p.is_file() and p.relative_to(RUN).parts[0] not in excluded)
    admission=ROOT/'artifact_validation_v2'
    if admission.exists():selected.extend((p,'artifact_validation_v2/'+p.relative_to(admission).as_posix()) for p in sorted(admission.rglob('*')) if p.is_file())
    members=[{'name':name,**record(p)} for p,name in selected]
    for row in members:
        if row['nlink']!=1:raise ValueError('Archive original must be single-link')
    manifest=ROOT/'PREPARATION_FILE_MANIFEST.json';put(manifest,canonical({'members':members,'excluded_compile_intermediates':sorted(excluded)}))
    target=ROOT/'RUNTIME_IDENTITY_QUALIFICATION.zip'
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for p,name in selected:z.write(p,name)
        z.write(manifest,manifest.name)
    with target.open('rb') as f:os.fsync(f.fileno())
    with zipfile.ZipFile(target) as z:
        if len(z.namelist())!=len(members)+1 or z.testzip() is not None:raise ValueError('Full archive CRC/member count')
        for row in members:
            raw=z.read(row['name'])
            if (len(raw),sha(raw))!=(row['bytes'],row['sha256']):raise ValueError('Full archive SHA/EOF')
    ref={'path':str(target),**record(target),'members':len(members)+1,'full_SHA_CRC_EOF':True}
    put(ROOT/'PREPARATION_ARCHIVE_RECEIPT.json',canonical(ref));return ref
def main():
    p=argparse.ArgumentParser();p.add_argument('--archive',required=True);p.add_argument('--sha256',required=True);a=p.parse_args()
    if ROOT.resolve()!=ROOT or any(x.is_symlink() for x in (ROOT,*ROOT.parents)):raise ValueError('Owned preparation root')
    RUN.mkdir(mode=0o700,exist_ok=False);os.umask(0o077);start=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(260,260))
    mf=None;answer=None;error=None;final=[];receipt=None
    try:mf=materialize(a.archive,a.sha256);answer=perform(mf)
    except BaseException as e:
        error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()};save('FAILURE.original.json',error)
    finally:
        if mf is not None:
            try:
                after=source_rows(mf);save('SOURCE_AFTER.json',{'unchanged':after==mf['files'],'files':after})
                if after!=mf['files']:raise ValueError('Frozen source changed')
            except BaseException as e:final.append({'stage':'source_after','error':repr(e)})
        bindings=None
        if mf is not None:
            bindings={k:{f:record(SOURCE/p)[f] for f in ('bytes','sha256')} for k,p in
                [('worker_manifest','worker_v5/SOURCE_MANIFEST.json'),('host_manifest','host_profile_v2/SOURCE_MANIFEST.json')]}
        save('RESULT.json',{'schema':'ndu.normal-parent-qualification.actual.v1','passed':error is None and not final,
            'result':answer,'error':error,'finalization_errors':list(final),'wall_seconds':time.monotonic()-start,
            'scientific_calls':0,'no_automatic_retry':True,'source_bindings':bindings})
        if mf is not None:
            try:receipt=archive(mf)
            except BaseException as e:final.append({'stage':'archive','error':repr(e)});save('FINALIZATION_FAILURE.json',final)
        terminal={'passed':error is None and not final,'result':record(RUN/'RESULT.json'),'archive':receipt,
            'error':error,'finalization_errors':final,'scientific_calls':0}
        put(ROOT/'PREPARATION_OUTER_RESULT.json',canonical(terminal));print(json.dumps(terminal,sort_keys=True),flush=True)
    return 0 if terminal['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
