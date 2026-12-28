from pathlib import Path
import json,os,subprocess,hashlib,time,resource,shutil
root=Path('/tmp/pft_ed55cd_agentd_full_v1')
repo=root/'checkout'
env=os.environ.copy();env.update(RUSTUP_TOOLCHAIN='1.96.0',CARGO_TARGET_DIR=str(root/'target_check'),CARGO_BUILD_JOBS='2',CARGO_INCREMENTAL='0',GIT_TERMINAL_PROMPT='0');env['PATH']='/home/qian-qi/.cargo/bin:'+env.get('PATH','')
commit='a088b487b014aac584cd6ba4098d994bde79ddb3'
assert subprocess.run(['git','rev-parse','HEAD'],cwd=repo,env=env,capture_output=True,text=True,check=True).stdout.strip()==commit
first=json.loads((root/'FULL_CRATE_CHECK.json').read_text())
assert first['exit_code']==101
assert 'docs/modules/MODULES.json' in (root/'14_check_agentd.stderr').read_text()
rel='docs/modules/MODULES.json'
assert subprocess.run(['git','config','--get','core.sparseCheckoutCone'],cwd=repo,env=env,capture_output=True,text=True,check=True).stdout.strip()=='false'
t0=time.monotonic()
p=subprocess.run(['git','sparse-checkout','add','--stdin'],input=('/'+rel+'\n').encode(),cwd=repo,env=env,capture_output=True,timeout=180)
(root/'17_expand_checkout.stdout').write_bytes(p.stdout);(root/'17_expand_checkout.stderr').write_bytes(p.stderr)
assert p.returncode==0,p.stderr.decode()
b=(repo/rel).read_bytes()
blob=subprocess.run(['git','rev-parse','HEAD:'+rel],cwd=repo,env=env,capture_output=True,text=True,check=True).stdout.strip()
assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==blob
assert subprocess.run(['git','status','--porcelain'],cwd=repo,env=env,capture_output=True,text=True,check=True).stdout.strip()==''
assert not (repo/'codex-rs/hepta-bao-adapter/qa/evidence/validation-20260908.json').exists()
receipt={'schema':'pft.agentd.source-closure-expansion.v1','source_commit':commit,'previous_check_exit':101,'previous_source_freeze_sha256':hashlib.sha256((root/'ACTUAL_BUILD_SOURCE_FREEZE.json').read_bytes()).hexdigest(),'added_path':rel,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':blob,'wall_seconds':time.monotonic()-t0,'source_logic_modified':False,'previous_preparation_attempt':{'command':['git','sparse-checkout','add','--no-cone','/'+rel],'exit_code':129,'stderr_path':'15_expand_checkout.stderr','error':'git sparse-checkout add does not accept --no-cone; inherited existing non-cone configuration for retry'}}
(root/'SOURCE_CLOSURE_EXPANSION.json').write_text(json.dumps(receipt,indent=2)+'\n')
freeze=json.loads((root/'ACTUAL_BUILD_SOURCE_FREEZE.json').read_text())
freeze['schema']='pft.agentd.actual-full-build-source.v2'
freeze['previous_freeze_sha256']=receipt['previous_source_freeze_sha256']
freeze['files'][rel]={'bytes':len(b),'git_blob':blob,'sha256':hashlib.sha256(b).hexdigest(),'mode':'100644'}
freeze['source_closure_expansion']=receipt
freeze['environment']={k:env[k] for k in ['RUSTUP_TOOLCHAIN','CARGO_TARGET_DIR','CARGO_BUILD_JOBS','CARGO_INCREMENTAL']}
freeze_path=root/'ACTUAL_BUILD_SOURCE_FREEZE_V2.json'
freeze_path.write_text(json.dumps(freeze,indent=2)+'\n')
print(json.dumps(receipt),flush=True)
command=['/home/qian-qi/.cargo/bin/cargo','check','--offline','--locked','--profile','dev-small','-p','codex-hepta-agentd','--lib','--bins']
started=time.monotonic();ru0=resource.getrusage(resource.RUSAGE_CHILDREN)
with (root/'18_check_agentd.stdout').open('wb') as out,(root/'18_check_agentd.stderr').open('wb') as err:
 try:
  p=subprocess.run(command,cwd=repo/'codex-rs',env=env,stdout=out,stderr=err,timeout=1000);code=p.returncode;timeout=False
 except subprocess.TimeoutExpired:code=None;timeout=True
ru1=resource.getrusage(resource.RUSAGE_CHILDREN)
def ident(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
receipt2={'schema':'pft.agentd.full-crate-check.v2','command':command,'exit_code':code,'timed_out':timeout,'wall_seconds':time.monotonic()-started,'children_cpu_seconds_delta':ru1.ru_utime+ru1.ru_stime-ru0.ru_utime-ru0.ru_stime,'maximum_child_rss_kib_to_date':ru1.ru_maxrss,'source_freeze_sha256':ident(freeze_path)['sha256'],'source_commit':commit,'environment':freeze['environment'],'stdout':ident(root/'18_check_agentd.stdout'),'stderr':ident(root/'18_check_agentd.stderr'),'linking_completed':False,'tests_run':False,'production_started':False}
(root/'FULL_CRATE_CHECK_V2.json').write_text(json.dumps(receipt2,indent=2)+'\n')
print(json.dumps(receipt2),flush=True)
print((root/'18_check_agentd.stderr').read_text()[-10000:],flush=True)
raise SystemExit(0 if code==0 else 1)
