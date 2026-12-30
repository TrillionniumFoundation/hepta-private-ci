import sys,json,base64,hashlib,os,subprocess,time,shutil
from pathlib import Path
def dump(path,value):
 temporary=path.with_name(path.name+'.tmp')
 with temporary.open('wb') as stream:
  stream.write((json.dumps(value,indent=2)+'\n').encode());stream.flush();os.fsync(stream.fileno())
 os.replace(temporary,path)
r=Path('/home/qian-qi/hepta-cell-main-0a2c-20261230');o=r/'continuation-rust';s=r/'source';raw=(o/'agentd_e4_source_payload_v2_final.json').read_bytes();assert hashlib.sha256(raw).hexdigest()==sys.argv[1];p=json.loads(raw)
assert not (o/'AGENTD_E4_STARTED_V2.json').exists();assert not (o/'AGENTD_E4_RESULT_V2.json').exists();assert shutil.disk_usage(r).free>=10*1024**3,'original-profile build disk'
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=s,text=True).strip()==p['workspace_git_head']
assert all(hashlib.sha256((s/n).read_bytes()).hexdigest()==v for n,v in p['baseline_sha256'].items())
assert all((hashlib.sha256((s/n).read_bytes()).hexdigest() if (s/n).exists() else None)==d['before_sha256'] for n,d in p['files'].items())
for n,d in p['files'].items():
 f=s/n;assert (hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else None)==d['before_sha256'],n
 b=base64.b64decode(d['base64'],validate=True);assert hashlib.sha256(b).hexdigest()==d['sha256'];f.write_bytes(b)
e=os.environ.copy();e.update(PATH='/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',RUSTUP_TOOLCHAIN='1.96.0',CARGO_HOME=str(r/'cargo-home'),CARGO_TARGET_DIR=str(r/'build-target'),CARGO_BUILD_JOBS='4');assert not any(k.startswith('CARGO_PROFILE_') or k in ['RUSTFLAGS','RUSTDOCFLAGS','CARGO_ENCODED_RUSTFLAGS'] for k in e)
v={'schema':'hepta.cell.agentd-e4-validation.v2','started_unix':time.time(),'source_files':{n:{k:d[k] for k in ['before_sha256','sha256','bytes']} for n,d in p['files'].items()},'phases':[],'disk_free_before':shutil.disk_usage(r).free,'baseline_sha256':p['baseline_sha256'],'local_source_head':p['local_source_head'],'workspace_git_head':p['workspace_git_head'],'payload_sha256':hashlib.sha256(raw).hexdigest()};dump(o/'AGENTD_E4_STARTED_V2.json',v)
commands=[('cli-build',['/home/qian-qi/.cargo/bin/cargo','build','-p','codex-cli','--bin','codex','--locked','--offline'],s/'codex-rs'),('agentd-worker-full',['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-agentd','-p','codex-hepta-infer-worker-host','-p','codex-hepta-learning-artifacts','--locked','--offline','--retries','0','--test-threads','2','--success-output','immediate'],s)]
rc=0
for label,c,cwd in commands:
 if label=='agentd-worker-full':e['HEPTA_COGNITIVE_TEST_CODEX_EXE']=str(r/'build-target/debug/codex')
 start=time.time();log=o/(label+'-e4-v2.log');print(json.dumps({'phase':label,'state':'started'}),flush=True)
 with log.open('wb') as f:rc=subprocess.run(c,cwd=cwd,env=e,stdout=f,stderr=subprocess.STDOUT).returncode
 cache=r/'build-target/debug/incremental'
 if cache.exists():shutil.rmtree(cache)
 phase={'label':label,'command':c,'exit_code':rc,'elapsed_seconds':time.time()-start,'log_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'log_bytes':log.stat().st_size};v['phases'].append(phase);print(json.dumps(phase),flush=True);dump(o/'AGENTD_E4_PROGRESS_V2.json',v)
 if rc:break
v.update(exit_code=rc,completed_unix=time.time(),elapsed_seconds=time.time()-v['started_unix'],source_unchanged=all(hashlib.sha256((s/n).read_bytes()).hexdigest()==d['sha256'] for n,d in p['files'].items()),baseline_unchanged=all(hashlib.sha256((s/n).read_bytes()).hexdigest()==d for n,d in p['baseline_sha256'].items()),disk_free_after=shutil.disk_usage(r).free);dump(o/'AGENTD_E4_RESULT_V2.json',v);print(json.dumps({k:v[k] for k in ['exit_code','elapsed_seconds','source_unchanged','disk_free_after']}));raise SystemExit(rc)
