import hashlib,json,os,subprocess,sys,time
from pathlib import Path
root=Path('/home/qian-qi/hepta-cell-main-0a2c-20261230')
source=root/'source'
prepared=json.loads((root/'PREPARED.json').read_text())
expected=json.load(sys.stdin)
assert prepared['base']==expected['base']
assert prepared['donor']==expected['donor']
def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
for f in expected['files']:
    assert digest(source/f['path'])==f['after_sha256'],f['path']
head=subprocess.check_output(['/usr/bin/git','rev-parse','HEAD'],cwd=source,text=True).strip()
assert head==expected['base']
status=subprocess.check_output(['/usr/bin/git','status','--porcelain','--untracked-files=all'],cwd=source,text=True)
changed=set(line[3:] for line in status.splitlines())
assert changed==set(f['path'] for f in expected['files']),(changed,expected)
subprocess.run(['/usr/bin/git','diff','--check'],cwd=source,check=True)
config_paths=['codex-rs/Cargo.toml','codex-rs/Cargo.lock','codex-rs/rust-toolchain.toml','justfile','scripts/run-nextest.py','scripts/format.py','codex-rs/.cargo/config.toml','codex-rs/.config/nextest.toml']
identities={}
for p in config_paths:
    file=source/p
    if file.is_file():
        original=subprocess.check_output(['/usr/bin/git','show',f"HEAD:{p}"],cwd=source)
        assert file.read_bytes()==original,p
        identities[p]=digest(file)
env=os.environ.copy()
env.update({'PATH':'/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin','RUSTUP_TOOLCHAIN':'1.96.0','CARGO_HOME':str(root/'cargo-home'),'CARGO_TARGET_DIR':str(root/'build-target'),'CARGO_BUILD_JOBS':'4'})
env.pop('HEPTA_COGNITIVE_TEST_CODEX_EXE',None)
assert not any(env.get(k) for k in env if k.startswith('CARGO_PROFILE_') or k in ['RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','CARGO_BUILD_TARGET']), 'unexpected ambient build profile/flags override'
index_record=root/'registry-index-restoration/RESULT.json'
recovery=json.loads(index_record.read_text())
assert recovery.get('complete') and recovery.get('failed')==0
assert recovery['cargo_lock_sha256']==digest(source/'codex-rs/Cargo.lock')
archive_record=root/'ARCHIVE_CACHE_RESTORE.json'
archive_recovery=json.loads(archive_record.read_text())
assert not archive_recovery['unavailable']
tool_versions={}
for name,argv in [('rustc',['/home/qian-qi/.cargo/bin/rustc','--version']),('cargo',['/home/qian-qi/.cargo/bin/cargo','--version']),('just',['/home/qian-qi/.cargo/bin/just','--version']),('nextest',['/home/qian-qi/.cargo/bin/cargo-nextest','--version'])]:
    tool_versions[name]=subprocess.check_output(argv,cwd=source/'codex-rs',env=env,text=True).strip()
record={'stage':'phase2-base76-typed-worker-seven-file-port','base':head,'port_files':expected['files'],'git_status_before':status,'workspace_configuration_sha256':identities,'tool_versions':tool_versions,'cargo_target_dir':env['CARGO_TARGET_DIR'],'cargo_home':env['CARGO_HOME'],'cargo_build_jobs':4,'feature_selection':'Cargo defaults; no manifest or lock projection','nextest_profile':'local (just test repository default)','runs':[]}
record['cache_recovery']={'official_index_result_sha256':digest(index_record),'archive_copy_result_sha256':digest(archive_record),'package_selection':'real Cargo --locked --offline, unchanged workspace manifests and lock'}
output=root/'PHASE2_VALIDATION_V4.json'
output.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'validated_source':head,'changed_files':len(changed),'tool_versions':tool_versions}),flush=True)
commands=[
('neuron-full',['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-neuron','--locked','--offline','--retries','0']),
('codex-cli-build',['/home/qian-qi/.cargo/bin/cargo','build','-p','codex-cli','--bin','codex','--locked','--offline']),
('worker-full',['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-infer-worker-host','--locked','--offline','--retries','0','--test-threads','2','--success-output','immediate'])]
for label,command in commands:
    if label=='worker-full':
        executable=root/'build-target/debug/codex'
        assert executable.is_file()
        env['HEPTA_COGNITIVE_TEST_CODEX_EXE']=str(executable)
        record['codex_cli_executable']={'path':str(executable),'sha256':digest(executable),'bytes':executable.stat().st_size,'built_from_frozen_workspace':True}
    logfile=root/(label+'-v4.log')
    entry={'label':label,'argv':command,'cwd':str(source/'codex-rs'),'log':str(logfile),'start_unix':time.time(),'status':'running'}
    record['runs'].append(entry)
    output.write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({'started':label,'argv':command,'log':str(logfile)}),flush=True)
    with logfile.open('wb') as log:
        result=subprocess.run(command,cwd=source/'codex-rs',env=env,stdout=log,stderr=subprocess.STDOUT)
    entry.update({'end_unix':time.time(),'exit_code':result.returncode,'status':'passed' if result.returncode==0 else 'failed','log_sha256':digest(logfile),'log_size':logfile.stat().st_size})
    output.write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({'completed':label,'exit_code':result.returncode,'log_size':entry['log_size']}),flush=True)
    print(logfile.read_bytes()[-12000:].decode('utf-8',errors='replace'),flush=True)
    if result.returncode:
        sys.exit(result.returncode)
record['git_status_after']=subprocess.check_output(['/usr/bin/git','status','--porcelain','--untracked-files=all'],cwd=source,text=True)
assert record['git_status_after']==status
for f in expected['files']:
    assert digest(source/f['path'])==f['after_sha256']
for p,sha in identities.items():
    assert digest(source/p)==sha
record['source_unchanged_after_tests']=True
record['completed_unix']=time.time()
output.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'complete':True,'record':str(output),'source_unchanged':True}),flush=True)
