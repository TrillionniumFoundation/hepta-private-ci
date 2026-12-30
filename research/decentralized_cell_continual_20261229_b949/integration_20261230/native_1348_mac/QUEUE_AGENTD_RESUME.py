from pathlib import Path
import subprocess,os,json,time,sys,datetime,platform,hashlib
root=Path('/Users/qianqi/hepta-continuation-b949-provider-library-20261230');work=root/'codex-rs'
expected='1348b181d54615afa0bd6aba4c30b104e034c953'
tree='2918a3ae6899f6cdb9ba8315b5dfde6b38382c9f'
env=os.environ.copy();env['PATH']='/opt/homebrew/bin:/opt/homebrew/opt/rustup/bin:/Users/qianqi/.cargo/bin:'+env.get('PATH','');env['RUSTUP_TOOLCHAIN']='1.96.0';env['CARGO_TARGET_DIR']='/Users/qianqi/hepta-continuation-b949-cargo-target-20261230';env['CARGO_BUILD_JOBS']='2';env['CARGO_TERM_COLOR']='never';env['GIT_TERMINAL_PROMPT']='0'
def git(*args):return subprocess.check_output(['/usr/bin/git',*args],cwd=root,env=env,text=True).strip()
assert git('rev-parse','HEAD')==expected and git('rev-parse','HEAD^{tree}')==tree
assert not git('status','--porcelain','--untracked-files=no')
validation=root/'research/decentralized_cell_continual_20261229_b949/integration_20261230/native_1348_mac'
commands=[
["01-neuron",["/opt/homebrew/bin/just","test","-p","codex-hepta-neuron"]],
["02-learning-artifacts",["/opt/homebrew/bin/just","test","-p","codex-hepta-learning-artifacts"]],
["03-agentd-canonical",["/opt/homebrew/bin/just","test","-p","codex-hepta-agentd","--lib","-E","test(intelligence_product::) | test(objective_runtime::) | test(prompt_runtime::)"]],
["04-agentd-owner-publication",["/opt/homebrew/bin/just","test","-p","codex-hepta-agentd","--test","cell_head_publication","--test","cell_head_update_publication","--test","cell_head_trajectory_publication","--test","cell_head_campaign_publication","--test","terminal_cell_owner","--test","decision_replay_binding"]]
]
commands=commands[2:]
assert json.loads((validation/'SOURCE.json').read_text())['head']==expected
assert hashlib.sha256((work/'Cargo.lock').read_bytes()).hexdigest()=='7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a'
assert (root/'docs/modules/MODULES.json').is_file()
for name,argv in commands:
 assert git('rev-parse','HEAD')==expected
 start=time.monotonic()
 record={'name':name,'argv':argv,'source_head':expected,'source_tree':tree,'cwd':str(work),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'cargo_target_dir':env['CARGO_TARGET_DIR'],'cargo_build_jobs':2,'rustup_toolchain':'1.96.0','platform':platform.platform()}
 print(json.dumps({'test_start':record}),flush=True)
 with (validation/(name+'.log')).open('x') as log:
  p=subprocess.Popen(argv,cwd=work,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
  for line in p.stdout:
   log.write(line);log.flush();print(line,end='',flush=True)
  status=p.wait()
 log_bytes=(validation/(name+'.log')).read_bytes()
 record['nextest_summary_lines']=[line for line in log_bytes.decode().splitlines() if line.lstrip().startswith(('Starting ','Summary '))]
 record.update({'exit_code':status,'elapsed_seconds':time.monotonic()-start,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'log_bytes':len(log_bytes),'log_sha256':hashlib.sha256(log_bytes).hexdigest(),'tracked_changes_after':git('status','--porcelain','--untracked-files=no')})
 (validation/(name+'.json')).write_text(json.dumps(record,indent=2));print(json.dumps({'test_complete':record}),flush=True)
 if status:raise SystemExit(status)
 assert not record['tracked_changes_after']
print(json.dumps({'native_agentd_resume_completed':True,'source_head':expected,'source_tree':tree}),flush=True)
