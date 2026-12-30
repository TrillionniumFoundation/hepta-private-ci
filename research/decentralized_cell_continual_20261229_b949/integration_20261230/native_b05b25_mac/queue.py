from pathlib import Path
import subprocess,os,json,time,sys,datetime,platform,hashlib
spec=json.load(sys.stdin)
root=Path('/Users/qianqi/hepta-continuation-b949-provider-library-20261230')
work=root/'codex-rs'
expected=spec['head']; tree=spec['tree']
validation=root/spec['evidence_directory']
env=os.environ.copy()
env['PATH']='/opt/homebrew/bin:/opt/homebrew/opt/rustup/bin:/Users/qianqi/.cargo/bin:'+env.get('PATH','')
env['RUSTUP_TOOLCHAIN']='1.96.0'
env['CARGO_TARGET_DIR']='/Users/qianqi/hepta-continuation-b949-cargo-target-20261230'
env['CARGO_BUILD_JOBS']='2'
env['CARGO_TERM_COLOR']='never'
env['GIT_TERMINAL_PROMPT']='0'
def git(*args):return subprocess.check_output(['/usr/bin/git',*args],cwd=root,env=env,text=True).strip()
def assert_source():
 assert git('rev-parse','HEAD')==expected
 assert git('rev-parse','HEAD^{tree}')==tree
 assert not git('status','--porcelain','--untracked-files=no')
 assert hashlib.sha256((work/'Cargo.lock').read_bytes()).hexdigest()=='7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a'
assert_source()
assert json.loads((validation/'SOURCE.json').read_text())['head']==expected
versions={}
for name,argv in [('cargo',['cargo','--version']),('just',['/opt/homebrew/bin/just','--version']),('nextest',['cargo','nextest','--version'])]:
 versions[name]=subprocess.check_output(argv,cwd=work,env=env,text=True).strip()
plan={**spec,'versions':versions,'platform':platform.platform(),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'failure_policy':'record every stage, then continue independent scopes; do not alter repository timeout limits'}
with (validation/'QUEUE_PLAN.json').open('x') as f:json.dump(plan,f,indent=2)
summaries=[]
for name,argv in spec['commands']:
 assert_source()
 log_path=validation/(name+'.log');record_path=validation/(name+'.json')
 assert not log_path.exists() and not record_path.exists(),name
 start=time.monotonic()
 record={'name':name,'argv':argv,'source_head':expected,'source_tree':tree,'cwd':str(work),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'cargo_target_dir':env['CARGO_TARGET_DIR'],'cargo_build_jobs':2,'rustup_toolchain':env['RUSTUP_TOOLCHAIN'],'platform':platform.platform()}
 print(json.dumps({'stage_started':record}),flush=True)
 with log_path.open('xb') as log:
  proc=subprocess.Popen(argv,cwd=work,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  for raw in iter(proc.stdout.readline,b''):
   log.write(raw);log.flush()
   sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
  code=proc.wait()
  log.flush();os.fsync(log.fileno())
 raw=log_path.read_bytes()
 decoded=raw.decode('utf-8',errors='replace')
 record.update({'nextest_summary_lines':[line for line in decoded.splitlines() if 'Starting ' in line or 'Summary [' in line],'exit_code':code,'elapsed_seconds':time.monotonic()-start,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'log_bytes':len(raw),'log_sha256':hashlib.sha256(raw).hexdigest(),'tracked_changes_after':git('status','--porcelain','--untracked-files=no')})
 with record_path.open('x') as f:json.dump(record,f,indent=2)
 summaries.append(record)
 print(json.dumps({'stage_completed':record}),flush=True)
 assert_source()
print(json.dumps({'queue_completed':True,'source_head':expected,'results':[{'name':r['name'],'exit_code':r['exit_code'],'summaries':r['nextest_summary_lines']} for r in summaries]}),flush=True)
sys.exit(0 if all(r['exit_code']==0 for r in summaries) else 100)
