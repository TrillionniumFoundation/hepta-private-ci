import fcntl, hashlib, json, os, pathlib, re, resource, stat, subprocess, sys, time, traceback
root=pathlib.Path('/home/qian-qi/hepta-memory-current-cut-dcd208d0bfcd')
source=root/'source'
out=root/'native-attempt-01'
out.mkdir()
projection=json.loads((root/'SOURCE_PROJECTION_RECEIPT.json').read_text())
allowed=set(projection['candidate_paths'])
known_automatic={'codex-rs/hepta-agentd/src/cell_split_owner_tests.rs','codex-rs/hepta-memory/src/cognitive_context.rs'}
cache=pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1')
lock=cache.parent/'runner.lock'
env=os.environ.copy()
env.update({'PATH':'/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:'+env['PATH'],'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_TARGET_DIR':str(cache),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_DEV_DEBUG':'0','RUSTFLAGS':'','CARGO_ENCODED_RUSTFLAGS':''})
receipt={'schema':'hepta.current-cut-native-qualification.v1','baseline_commit':projection['baseline_commit'],'composition_commit':projection['composition_commit'],'projection_commit':projection['projection_commit'],'source_projection_verified_blobs':11451,'complete_product_delta':28,'source':str(source),'candidate_paths':sorted(allowed),'declared_test_count':8,'custody':'authored isolated local test directories; no attestation or real-user claim','frontier_limit':'16 MiB each, complete history validation; no reset/truncation and no 20-hour high-frequency daemon claim','lock':str(lock),'stages':[],'automatic_scope_repairs':[]}
start=time.monotonic(); usage=resource.getrusage(resource.RUSAGE_CHILDREN)
fd=None
def write_json(path,value):
    with path.open('w') as f:
        json.dump(value,f,indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def git(*args): return subprocess.check_output(['git',*args],cwd=source)
def changed():
    data=git('diff','--name-only','-z')+git('ls-files','--others','--exclude-standard','-z')
    return {p.decode() for p in data.split(b'\0') if p}
def snapshot(name):
    d=out/name; d.mkdir()
    result={}
    for p in sorted(allowed):
        b=(source/p).read_bytes(); (d/pathlib.Path(p).name).write_bytes(b)
        result[p]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    write_json(out/(name+'.json'),result)
    return result
def scope_guard(stage,repair_known=False):
    unexpected=changed()-allowed
    if unexpected:
        (out/(stage+'-outside-scope.diff')).write_bytes(git('diff','--',*sorted(unexpected)))
        if repair_known and unexpected<=known_automatic:
            for p in sorted(unexpected):
                current=(source/p).read_bytes(); baseline=git('show',projection['projection_commit']+':'+p)
                entry={'path':p,'observed_sha256':hashlib.sha256(current).hexdigest(),'restored_sha256':hashlib.sha256(baseline).hexdigest(),'reason':'scoped clippy --fix modified a pre-existing file outside this candidate; preserve diff then restore exact tested composition bytes in own copy'}
                (source/p).write_bytes(baseline); receipt['automatic_scope_repairs'].append(entry)
        else: raise RuntimeError('unexpected source mutation '+repr(sorted(unexpected)))
    assert changed()<=allowed
def stage(name,command):
    before=snapshot(name+'-before'); t=time.monotonic(); r0=resource.getrusage(resource.RUSAGE_CHILDREN)
    with (out/(name+'.stdout.log')).open('wb') as stdout, (out/(name+'.stderr.log')).open('wb') as stderr:
        result=subprocess.run(command,cwd=source/'codex-rs',env=env,stdout=stdout,stderr=stderr,check=False)
        stdout.flush(); os.fsync(stdout.fileno()); stderr.flush(); os.fsync(stderr.fileno())
    r1=resource.getrusage(resource.RUSAGE_CHILDREN); after=snapshot(name+'-after')
    item={'name':name,'command':command,'exit_code':result.returncode,'wall_seconds':time.monotonic()-t,'child_user_seconds':r1.ru_utime-r0.ru_utime,'child_system_seconds':r1.ru_stime-r0.ru_stime,'source_changed':[p for p in before if before[p]!=after[p]],'logs':{s:{'bytes':(out/(name+'.'+s+'.log')).stat().st_size,'sha256':sha(out/(name+'.'+s+'.log'))} for s in ['stdout','stderr']}}
    receipt['stages'].append(item);write_json(out/'progress.json',receipt); print(json.dumps(item),flush=True)
    if result.returncode: raise RuntimeError(name+' failed with exit '+str(result.returncode))
    return after
tests=['just','test','--locked','--offline','-p','codex-hepta-agentd','--lib','-E','test(cognitive_current_cut_host::tests::current_cut_)','--test-threads','2','--retries','0']
exit_code=1
try:
    fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW); meta=os.fstat(fd)
    assert (meta.st_dev,meta.st_ino)==(2050,55876396) and stat.S_ISREG(meta.st_mode)
    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    receipt['lock_identity']=[meta.st_dev,meta.st_ino]
    receipt['rustc']=subprocess.check_output(['rustc','--version'],env=env,text=True).strip()
    receipt['started_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    assert git('rev-parse','HEAD').decode().strip()==projection['projection_commit']
    for p,h in projection['candidate_source_sha256'].items(): assert sha(source/p)==h,p
    scope_guard('initial')
    write_json(out/'started.json',receipt)
    stage('fmt-before',['just','fmt'])
    scope_guard('fmt-before')
    tested=stage('test-01',tests)
    scope_guard('test-01')
    stage('scoped-fix',['just','fix','--locked','--offline','-p','codex-hepta-agentd','--lib'])
    scope_guard('scoped-fix',repair_known=True)
    final=stage('fmt-after',['just','fmt'])
    scope_guard('fmt-after')
    if final!=tested:
        stage('test-final-after-source-change',tests)
        scope_guard('test-final')
    receipt['final_source']=snapshot('final-source')
    receipt['complete']=True;exit_code=0
except BaseException as error:
    receipt['error_type']=type(error).__name__;receipt['error']=str(error);receipt['traceback']=traceback.format_exc()
    print(receipt['traceback'],file=sys.stderr,flush=True)
finally:
    receipt['exit_code']=exit_code;receipt['wall_seconds']=time.monotonic()-start
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt['child_user_seconds']=r.ru_utime-usage.ru_utime;receipt['child_system_seconds']=r.ru_stime-usage.ru_stime
    receipt['final_changed_paths']=sorted(changed())
    write_json(out/'receipt.json',receipt);print(json.dumps(receipt),flush=True)
    if fd is not None: os.close(fd)
sys.exit(exit_code)
