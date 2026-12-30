import base64,hashlib,json,os,subprocess,time,zlib
from pathlib import Path
root=Path('/home/qian-qi/hepta-cell-main-0a2c-20261230')
source=root/'source'
def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def git(*args):
    return subprocess.check_output(['/usr/bin/git',*args],cwd=source,text=True)
prior_path=root/'PHASE2_VALIDATION_V4.json'
prior=json.loads(prior_path.read_text())
assert prior.get('source_unchanged_after_tests') is True
assert [r['label'] for r in prior['runs']]==['neuron-full','codex-cli-build','worker-full']
assert all(r.get('exit_code')==0 for r in prior['runs'])
payload_path=root/'PHASE3_PAYLOAD.json'
assert sha(payload_path)=='9f3ab3f91a1b935c41ea495fa21022f6f19c46552bcf66cc5370b593c3c068f3'
payload=json.loads(payload_path.read_text())
assert git('rev-parse','HEAD').strip()==payload['base']==prior['base']
worker=json.loads((root/'PREPARED.json').read_text())['port_files']
for f in worker:
    assert sha(source/f['path'])==f['after_sha256'],f['path']
allowed={f'codex-rs/hepta-agentd/src/{name}.rs' for name in ['intelligence_ingress','intelligence_product','intelligence_product_tests','objective_canonical_input','objective_canonical_input_tests','objective_input_tests','objective_runtime','state','lib']}
assert {f['path'] for f in payload['files']}==allowed
all_paths=allowed|{f['path'] for f in worker}
before_status=git('status','--porcelain','--untracked-files=all')
assert {line[3:] for line in before_status.splitlines()}<=all_paths
staged=[]
for f in payload['files']:
    target=source/f['path']
    raw=zlib.decompress(base64.b64decode(f['content_zlib_base64']))
    assert len(raw)==f['bytes'] and len(raw)<=65536
    assert hashlib.sha256(raw).hexdigest()==f['sha256']
    exists=subprocess.run(['/usr/bin/git','cat-file','-e','HEAD:'+f['path']],cwd=source,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
    original=subprocess.check_output(['/usr/bin/git','show','HEAD:'+f['path']],cwd=source) if exists else None
    current=target.read_bytes() if target.exists() else None
    assert current==original or current==raw,f['path']
    staged.append((f,target,raw,hashlib.sha256(original).hexdigest() if original is not None else None))
for p,expected in prior['workspace_configuration_sha256'].items():
    assert sha(source/p)==expected,p
for f,target,raw,before_sha in staged:
    if not target.exists() or target.read_bytes()!=raw:
        target.write_bytes(raw)
subprocess.run(['/usr/bin/git','diff','--check'],cwd=source,check=True)
status=git('status','--porcelain','--untracked-files=all')
assert {line[3:] for line in status.splitlines()}==all_paths
record={'stage':'phase3-base76-worker7-objective-material9','base':payload['base'],'objective_donor':payload['donor'],'phase2_record_sha256':sha(prior_path),'payload_sha256':sha(payload_path),'worker_files':worker,'objective_files':[{k:v for k,v in f.items() if k!='content_zlib_base64'}|{'before_sha256':before_sha} for f,target,raw,before_sha in staged],'git_status_before_tests':status,'workspace_configuration_sha256':prior['workspace_configuration_sha256'],'tool_versions':prior['tool_versions'],'runs':[]}
output=root/'PHASE3_VALIDATION.json'
output.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'prepared':True,'source_files':len(all_paths),'base':payload['base'],'record':str(output)}),flush=True)
env=os.environ.copy()
env.update({'PATH':'/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin','RUSTUP_TOOLCHAIN':'1.96.0','CARGO_HOME':str(root/'cargo-home'),'CARGO_TARGET_DIR':str(root/'build-target'),'CARGO_BUILD_JOBS':'4'})
env.pop('HEPTA_COGNITIVE_TEST_CODEX_EXE',None)
assert not any(env.get(k) for k in env if k.startswith('CARGO_PROFILE_') or k in ['RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','CARGO_BUILD_TARGET'])
record['build_configuration']={'cargo_build_jobs':4,'feature_selection':'Cargo defaults; no workspace manifest/lock changes','nextest_profile':'local (repository just test default)','cargo_target_dir':env['CARGO_TARGET_DIR'],'cargo_home':env['CARGO_HOME']}
commands=[
('phase3-codex-cli-build',['/home/qian-qi/.cargo/bin/cargo','build','-p','codex-cli','--bin','codex','--locked','--offline']),
('phase3-agentd-worker-full',['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-agentd','-p','codex-hepta-infer-worker-host','--locked','--offline','--retries','0','--test-threads','2','--success-output','immediate'])]
for label,command in commands:
    if label=='phase3-agentd-worker-full':
        executable=root/'build-target/debug/codex'
        assert executable.is_file()
        env['HEPTA_COGNITIVE_TEST_CODEX_EXE']=str(executable)
        record['codex_cli_executable']={'path':str(executable),'sha256':sha(executable),'bytes':executable.stat().st_size,'built_from_current_combined_source':True}
    log=root/(label+'.log')
    entry={'label':label,'argv':command,'cwd':str(source/'codex-rs'),'log':str(log),'start_unix':time.time(),'status':'running'}
    record['runs'].append(entry)
    output.write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({'started':label,'argv':command,'log':str(log)}),flush=True)
    with log.open('wb') as target:
        result=subprocess.run(command,cwd=source/'codex-rs',env=env,stdout=target,stderr=subprocess.STDOUT)
    entry.update({'end_unix':time.time(),'exit_code':result.returncode,'status':'passed' if result.returncode==0 else 'failed','log_sha256':sha(log),'log_size':log.stat().st_size})
    output.write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({'completed':label,'exit_code':result.returncode,'log_size':entry['log_size']}),flush=True)
    print(log.read_bytes()[-14000:].decode('utf-8',errors='replace'),flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
assert git('status','--porcelain','--untracked-files=all')==status
for f in worker:
    assert sha(source/f['path'])==f['after_sha256'],f['path']
for f,target,raw,before_sha in staged:
    assert sha(target)==f['sha256'],f['path']
for p,expected in prior['workspace_configuration_sha256'].items():
    assert sha(source/p)==expected,p
record['source_unchanged_after_tests']=True
record['completed_unix']=time.time()
output.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'complete':True,'record':str(output),'source_unchanged':True}),flush=True)
