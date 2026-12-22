"""Build exact legacy proof compatibility and run thirteen finite binder cases.

This is software qualification only. It does not launch the runtime server,
read a trained checkpoint, call HIA/native tools, install, or change old configs.
Ten new binder fixtures and three legacy contract fixtures execute no live HIA/native job.
"""
from pathlib import Path
import hashlib,json,os,stat,subprocess,sys,time

ROOT=Path('/tmp/wsp0b80-runtime-admission-20261221-v1/cohort3072_hia_owned_wsp601614_v86_proof_contract_v6')
GIT='/usr/bin/git'
CARGO='/home/qian-qi/.cargo/bin/cargo'
RUSTC='/home/qian-qi/.cargo/bin/rustc'
REPOSITORY='https://github.com/TrillionniumFoundation/hepta-runtime.git'
COMMIT='588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1'
TREE='4296da4b33b9e0b3c737d1c643cb73d63908d549'

def need(value,code):
    if not value:raise ValueError(code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def enc(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
def save(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    except BaseException:raise
def read(path,cap,single_link=True):
    for p in (path,*path.parents):need(not p.is_symlink(),'SYMLINK_REFUSED')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and (a.st_nlink==1 or not single_link) and a.st_size<=cap,'BOUNDED_REGULAR_INPUT')
        data=f.read(cap+1);b=os.fstat(f.fileno())
    fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode','st_nlink')
    need(len(data)==a.st_size and all(getattr(a,k)==getattr(b,k)==getattr(path.lstat(),k) for k in fields),'INPUT_CHANGED')
    return data

def main():
    os.umask(0o077)
    need(len(sys.argv)==2 and len(sys.argv[1])==64,'EXPECTED_PROTOCOL_SHA_REQUIRED')
    protocol_raw=read(ROOT/'BUILD_PROTOCOL_FROZEN.json',131072)
    need(sha(protocol_raw)==sys.argv[1],'PROTOCOL_CHANGED')
    protocol=json.loads(protocol_raw)
    need(protocol['schema']=='hepta-hia-legacy-owned-build-qualification-v86-proof-contract-v6','PROTOCOL_SCHEMA')
    need(protocol['base_commit']==COMMIT and protocol['base_tree']==TREE,'BASE_SOURCE_CHANGED')
    prior_failure=read(Path(protocol['prior_failed_build']['result_path']),65536)
    need(sha(prior_failure)==protocol['prior_failed_build']['result_sha256'],'PRIOR_FAILURE_CHANGED')
    for key in ['prior_qualified_build','prior_native_failure','prior_audit_qualified_build','prior_audit_tests','prior_descriptor_failure','prior_descriptor_qualified_build','prior_v84_native_result','prior_v85_qualified_build','prior_v85_tests','prior_v86_compile_failure','prior_v86_visibility_failure','prior_v86_fixture_qualified_build','prior_v86_fixture_tests','prior_v86_compatibility_qualified_build','prior_v86_compatibility_tests','prior_v86_canonical_identity_failure','prior_v86_canonical_qualified_build','prior_v86_canonical_tests','prior_v86_proof_report_failure']:
        prior=protocol[key]
        need(sha(read(Path(prior['result_path']),65536))==prior['result_sha256'],'PRIOR_RECORD_CHANGED')
    need(os.geteuid()!=0,'UNPRIVILEGED_PERMISSION_QUALIFICATION_REQUIRED')
    source_pins=protocol['candidate_files']
    for pin in source_pins:
        raw=read(ROOT/pin['overlay_path'],1048576)
        need((len(raw),sha(raw))==(pin['bytes'],pin['sha256']),'CANDIDATE_SOURCE_CHANGED')
    need(sha(read(Path(__file__),65536))==protocol['build_driver_sha256'],'BUILD_DRIVER_CHANGED')
    need(os.cpu_count() is not None and os.cpu_count()>=2,'BUILD_CPU_UNAVAILABLE')
    mem={k:int(v.split()[0])*1024 for k,v in (line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines()) if k=='MemAvailable'}
    need(mem.get('MemAvailable',0)>=10*1024**3,'BUILD_MEMORY_UNAVAILABLE')
    disk=os.statvfs(ROOT);need(disk.f_bavail*disk.f_frsize>=12*1024**3,'BUILD_DISK_UNAVAILABLE')
    env=os.environ.copy()
    # No caller-chosen rustc wrapper or flags may silently change the build.
    for key in ['RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS',
                'RUSTC_BOOTSTRAP','CARGO_BUILD_TARGET','GIT_TRACE','GIT_TRACE_PACKET','GIT_CURL_VERBOSE']:
        need(not env.get(key),'UNEXPECTED_COMPILER_OVERRIDE')
    env.update({'GIT_TERMINAL_PROMPT':'0','RUSTC':RUSTC,'CARGO_TARGET_DIR':str(ROOT/'target'),
        'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_DEV_DEBUG':'0',
        'CARGO_PROFILE_TEST_DEBUG':'0','CARGO_PROFILE_DEV_OPT_LEVEL':'0',
        'CARGO_PROFILE_TEST_OPT_LEVEL':'0','HEPTA_HIA_BUILD_CONTRACT_PROFILE':'legacy61325-owned-v1'})
    result_dir=ROOT/'build_actual';result_dir.mkdir(mode=0o700)
    save(result_dir/'RUN_ONCE_INTENT.json',enc({'protocol_sha256':sys.argv[1],
        'base_commit':COMMIT,'candidate_files':source_pins,'model_operations':0,'native_calls':0}))
    start=time.monotonic();commands=[]
    def run(name,args,cwd,cap=16*1024*1024):
        need(name.replace('_','').isalnum(),'LOG_NAME')
        out=result_dir/(name+'.stdout');err=result_dir/(name+'.stderr')
        t=time.monotonic()
        with out.open('xb') as stdout,err.open('xb') as stderr:
            cp=subprocess.run(args,cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                stdout=stdout,stderr=stderr,check=False)
        need(out.stat().st_size<=cap and err.stat().st_size<=cap,'BUILD_LOG_BOUND')
        record={'name':name,'argv':args,'cwd':str(cwd),'exit_code':cp.returncode,
            'wall_seconds':time.monotonic()-t,'stdout_bytes':out.stat().st_size,
            'stdout_sha256':sha(out.read_bytes()),'stderr_bytes':err.stat().st_size,
            'stderr_sha256':sha(err.read_bytes())}
        commands.append(record);save(result_dir/(name+'.receipt.json'),enc(record))
        need(cp.returncode==0,'COMMAND_FAILED_'+name)
        return out.read_bytes()
    terminal={'schema':'hepta-cohort3072-build-qualification-result-v1','protocol_sha256':sys.argv[1],
        'model_operations':0,'hia_calls':0,'native_parameter_calls':0,'installed':False,
        'old_source_binary_config_writes':0,'candidate_source_unchanged':False,
        'live_hia_owner_qualified':False,'new_join_runtime_executed':False}
    try:
        need(run('cargo_version',[CARGO,'--version'],ROOT).startswith(b'cargo 1.95.0 '),'CARGO_VERSION_CHANGED')
        need(run('rustc_version',[RUSTC,'--version'],ROOT).startswith(b'rustc 1.95.0 '),'RUSTC_VERSION_CHANGED')
        source=ROOT/'build-source';source.mkdir(mode=0o700)
        run('git_init',[GIT,'init','--quiet',str(source)],ROOT)
        run('git_fetch',[GIT,'-C',str(source),'-c','credential.interactive=never','fetch',
            '--no-tags','--depth=1','--filter=blob:none',REPOSITORY,COMMIT],ROOT)
        run('git_sparse_init',[GIT,'-C',str(source),'sparse-checkout','init','--cone'],ROOT)
        run('git_sparse_set',[GIT,'-C',str(source),'sparse-checkout','set','src','vendor','tests','.cargo','scripts','hia/authoring/worker_terminal_failure_v1'],ROOT)
        run('git_checkout',[GIT,'-C',str(source),'-c','core.hooksPath=/dev/null','checkout','--detach','FETCH_HEAD'],ROOT)
        need(run('git_head',[GIT,'-C',str(source),'rev-parse','HEAD'],ROOT).strip().decode()==COMMIT,'COMMIT_CHANGED')
        need(run('git_tree',[GIT,'-C',str(source),'rev-parse','HEAD^{tree}'],ROOT).strip().decode()==TREE,'TREE_CHANGED')
        need(not run('git_clean',[GIT,'-C',str(source),'status','--porcelain=v1','--untracked-files=all'],ROOT).strip(),'BASE_WORKTREE_NOT_CLEAN')
        for pin in protocol['base_file_pins']:
            raw=read(source/pin['path'],1048576)
            need((len(raw),sha(raw))==(pin['bytes'],pin['sha256']),'BASE_FILE_CHANGED')
        for pin in source_pins:
            path=source/pin['source_path'];raw=read(ROOT/pin['overlay_path'],1048576)
            if pin['source_path'] not in {p['path'] for p in protocol['base_file_pins']}:
                need(not path.exists(),'NEW_MODULE_ALREADY_EXISTS_IN_BASE')
            with path.open('wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        # Check the complete fixed repository include superset before compilation.
        # This reads source/fixtures only; no fixture is executed here.
        for item in protocol['compile_time_external_inputs']:
            raw=read(source/item['path'],4*1024*1024)
            need(len(raw)==item['bytes'],'COMPILE_INPUT_SIZE_CHANGED')
            git_blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            need(git_blob==item['git_blob'],'COMPILE_INPUT_GIT_BLOB_CHANGED')
            if 'sha256' in item:need(sha(raw)==item['sha256'],'COMPILE_INPUT_SHA_CHANGED')
        # Normal offline build: missing dependency cache is a preserved failure,
        # never a hidden online retry or source substitution.
        observed=[];combined=[]
        for index,group in enumerate(protocol['test_groups']):
            prefix=group['module_prefix'];expected=group['exact_test_names']
            raw=run('finite_group_'+str(index),[CARGO,'test','--locked','--offline','--jobs','2','--lib',
                prefix,'--','--test-threads=1'],source)
            text=raw.decode('utf-8');combined.append(raw)
            names=[line.split(' ... ')[0][5:] for line in text.splitlines()
                if line.startswith('test ') and prefix in line and line.endswith(' ... ok')]
            need(sorted(names)==sorted(expected),'EXACT_NEW_GROUP_NOT_CONFIRMED')
            need(str(len(expected))+' passed; 0 failed;' in text,'TEST_GROUP_SUMMARY_NOT_CONFIRMED')
            observed.extend(names)
        need(len(protocol['test_groups'])==2 and len(observed)==13,'EXACT_THIRTEEN_GROUP_SCOPE')
        need(sorted(observed)==sorted(protocol['exact_test_names']),'EXACT_THIRTEEN_LEGACY_PROOF_TESTS_NOT_CONFIRMED')
        save(result_dir/'finite_tests.stdout',b''.join(combined))
        run('native_binary',[CARGO,'build','--locked','--offline','--jobs','2','--bin','hepta-runtime'],source)
        for pin in source_pins:
            need(sha(read(source/pin['source_path'],1048576))==pin['sha256'],'BUILT_SOURCE_CHANGED')
        expected_existing={p['source_path'] for p in source_pins if p['source_path'] in {b['path'] for b in protocol['base_file_pins']}}
        changed=set(run('final_tracked_changes',[GIT,'-C',str(source),'diff','--name-only','-z'],ROOT).decode().strip('\0').split('\0'))
        need(changed==expected_existing,'UNEXPECTED_BASE_SOURCE_CHANGE')
        untracked=set(run('final_untracked',[GIT,'-C',str(source),'ls-files','--others','--exclude-standard','-z'],ROOT).decode().strip('\0').split('\0'))
        need(untracked=={p['source_path'] for p in source_pins}-expected_existing,'UNEXPECTED_UNTRACKED_BUILD_SOURCE')
        for pin in protocol['base_file_pins']:
            if pin['path'] not in expected_existing:
                need(sha(read(source/pin['path'],1048576))==pin['sha256'],'UNCHANGED_BASE_PIN_FAILED')
        binary=ROOT/'target/debug/hepta-runtime';raw=read(binary,512*1024*1024,single_link=False)
        # Cargo may hard-link its target output. Deliver an independent private
        # copy for a later separately approved native request.
        release=ROOT/'qualified-build';release.mkdir(mode=0o700)
        delivered=release/'hepta-runtime';save(delivered,raw);delivered.chmod(0o700)
        need(read(delivered,512*1024*1024)==raw,'DELIVERED_BINARY_READBACK_FAILED')
        terminal.update({'status':'BUILD_AND_FINITE_TESTS_COMPLETED','tests_passed':13,
            'tests_failed':0,'candidate_source_unchanged':True,
            'binary':{'path':str(delivered),'bytes':len(raw),'sha256':sha(raw)},
            'build_profile':'legacy61325-owned-v1; dev opt0 debug0 incremental0 default features; locked offline; two jobs'})
    except BaseException as exc:
        terminal.update({'status':'BUILD_OR_QUALIFICATION_FAILED','error_type':type(exc).__name__,
            'last_completed_command':commands[-1]['name'] if commands else None})
        save(result_dir/'RESULT.json',enc({**terminal,'commands':commands,'wall_seconds':time.monotonic()-start}))
        raise
    save(result_dir/'RESULT.json',enc({**terminal,'commands':commands,'wall_seconds':time.monotonic()-start}))
    print(json.dumps(terminal,sort_keys=True))
if __name__=='__main__':main()
