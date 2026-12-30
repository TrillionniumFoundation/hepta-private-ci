from pathlib import Path
import subprocess,os,json,time,sys,datetime,platform,hashlib
spec=json.load(sys.stdin)
root=Path('/Users/qianqi/hepta-continuation-b949-provider-library-20261230')
work=root/'codex-rs'; validation=root/spec['evidence_directory']
expected=spec['head'];tree=spec['tree']
env=os.environ.copy()
env.update({'PATH':'/opt/homebrew/bin:/opt/homebrew/opt/rustup/bin:/Users/qianqi/.cargo/bin:'+env.get('PATH',''),'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_TARGET_DIR':'/Users/qianqi/hepta-continuation-b949-cargo-target-20261230','CARGO_BUILD_JOBS':'2','CARGO_TERM_COLOR':'never','GIT_TERMINAL_PROMPT':'0'})
binary=Path(env['CARGO_TARGET_DIR'])/'debug'/'codex'
def git(*args):return subprocess.check_output(['/usr/bin/git',*args],cwd=root,env=env,text=True).strip()
def file_identity(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
 st=path.stat()
 return {'path':str(path),'bytes':st.st_size,'sha256':h.hexdigest(),'inode':st.st_ino,'mtime_ns':st.st_mtime_ns}
def assert_source():
 assert git('rev-parse','HEAD')==expected
 assert git('rev-parse','HEAD^{tree}')==tree
 assert not git('status','--porcelain','--untracked-files=no')
 assert hashlib.sha256((work/'Cargo.lock').read_bytes()).hexdigest()==spec['cargo_lock_sha256']
 assert hashlib.sha256((root/'MODULE.bazel.lock').read_bytes()).hexdigest()==spec['bazel_lock_sha256']
assert_source()
gate=json.loads((validation/'BAZEL_LOCK_RETRY4_STAGE.json').read_text())
assert gate['all_bazel_gates_passed'] and gate['source_head']==expected
assert gate['before']==gate['after'] and not gate['tracked_changes_after']
assert gate['after']['sha256']==spec['bazel_lock_sha256']
assert gate['cargo_lock']['sha256']==spec['cargo_lock_sha256']
source_after={'head':expected,'tree':tree,'cargo_lock_sha256':spec['cargo_lock_sha256'],'bazel_lock_sha256':spec['bazel_lock_sha256'],'bazel_gate_job_id':spec['bazel_gate_job_id'],'source_before_record':'SOURCE_BEFORE_BAZEL.json','bazel_gate_record':'BAZEL_LOCK_RETRY4_STAGE.json','generated_lock_change':False,'tracked_changes':'','note':'Both original just Bazel gates passed. No generated lock diff exists; the native source remains the fixed e468 commit.'}
with (validation/'SOURCE_AFTER_BAZEL.json').open('x') as f:json.dump(source_after,f,indent=2)

versions={}
for name,argv in [('cargo',['cargo','--version']),('just',['/opt/homebrew/bin/just','--version']),('nextest',['cargo','nextest','--version'])]:
 versions[name]=subprocess.check_output(argv,cwd=work,env=env,text=True).strip()
plan={**spec,'versions':versions,'platform':platform.platform(),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'failure_policy':'retain each failure; continue independent stages; Native Replay requires the same-source successful Codex build; original nextest limits unchanged'}
with (validation/'QUEUE_PLAN.json').open('x') as f:json.dump(plan,f,indent=2)
summaries=[];build_identity=None
for stage in spec['commands']:
 name=stage['name'];argv=stage['argv'];assert_source()
 log_path=validation/(name+'.log');record_path=validation/(name+'.json')
 assert not log_path.exists() and not record_path.exists(),name
 record={'name':name,'argv':argv,'source_head':expected,'source_tree':tree,'cwd':str(work),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'cargo_target_dir':env['CARGO_TARGET_DIR'],'cargo_build_jobs':2,'rustup_toolchain':env['RUSTUP_TOOLCHAIN'],'platform':platform.platform()}
 if stage.get('requires_codex') and build_identity is None:
  record.update({'status':'not_run','blocked_by':'same-source Codex build did not succeed','exit_code':None,'nextest_summary_lines':[]})
  with record_path.open('x') as f:json.dump(record,f,indent=2)
  summaries.append(record);print(json.dumps({'stage_not_run':record}),flush=True);continue
 stage_env=env.copy()
 if stage.get('requires_codex'):
  assert file_identity(binary)==build_identity
  stage_env['HEPTA_COGNITIVE_TEST_CODEX_EXE']=str(binary)
  record['codex_executable']=build_identity
 start=time.monotonic();print(json.dumps({'stage_started':record}),flush=True)
 with log_path.open('xb') as log:
  proc=subprocess.Popen(argv,cwd=work,env=stage_env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  for raw in iter(proc.stdout.readline,b''):
   log.write(raw);log.flush();sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
  code=proc.wait();log.flush();os.fsync(log.fileno())
 raw=log_path.read_bytes();decoded=raw.decode('utf-8',errors='replace')
 record.update({'status':'completed','nextest_summary_lines':[l for l in decoded.splitlines() if 'Starting ' in l or 'Summary [' in l],'exit_code':code,'elapsed_seconds':time.monotonic()-start,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'log_bytes':len(raw),'log_sha256':hashlib.sha256(raw).hexdigest(),'tracked_changes_after':git('status','--porcelain','--untracked-files=no')})
 if stage.get('builds_codex') and code==0:
  assert binary.is_file() and not binary.is_symlink()
  build_identity=file_identity(binary)
  record['codex_executable']=build_identity
  record['codex_source_head']=expected
  record['codex_source_tree']=tree
 with record_path.open('x') as f:json.dump(record,f,indent=2)
 summaries.append(record);print(json.dumps({'stage_completed':record}),flush=True)
 assert_source()
print(json.dumps({'queue_completed':True,'source_head':expected,'results':[{'name':r['name'],'exit_code':r['exit_code'],'status':r['status'],'summaries':r['nextest_summary_lines']} for r in summaries]}),flush=True)
sys.exit(0 if all(r['exit_code']==0 for r in summaries) else 100)
