from pathlib import Path
import json,os,subprocess,hashlib,time,resource,shutil
root=Path('/tmp/pft_ed55cd_agentd_full_v1')
repo=root/'checkout'
target=root/'target'
ops=json.loads((root/'BUILD_OPERATIONS.json').read_text())
assert ops[-1]['label']=='13_build_agentd' and ops[-1]['exit_code']==101
assert 'Disk quota exceeded' in (root/'13_build_agentd.stderr').read_text()
assert target.resolve()==root/'target' and not target.is_symlink()
count=0;size=0
for p in target.rglob('*'):
 if p.is_file():count+=1;size+=p.stat().st_size
before=shutil.disk_usage(root).free
shutil.rmtree(target)
cleanup={'schema':'pft.agentd.own-target-cleanup.v1','removed_root':str(target),'files':count,'logical_bytes':size,'filesystem_free_before':before,'filesystem_free_after':shutil.disk_usage(root).free,'original_build_terminal_exit':101,'source_and_logs_preserved':True,'quota_configuration_changed':False,'other_session_directories_touched':False}
(root/'TARGET_CLEANUP.json').write_text(json.dumps(cleanup,indent=2)+'\n')
print(json.dumps(cleanup),flush=True)
env=os.environ.copy();env.update(RUSTUP_TOOLCHAIN='1.96.0',CARGO_TARGET_DIR=str(root/'target_check'),CARGO_BUILD_JOBS='2',CARGO_INCREMENTAL='0',GIT_TERMINAL_PROMPT='0');env['PATH']='/home/qian-qi/.cargo/bin:'+env.get('PATH','')
assert subprocess.run(['git','status','--porcelain'],cwd=repo,env=env,capture_output=True,text=True,check=True).stdout.strip()==''
freeze=root/'ACTUAL_BUILD_SOURCE_FREEZE.json'
source_id=hashlib.sha256(freeze.read_bytes()).hexdigest()
command=['/home/qian-qi/.cargo/bin/cargo','check','--offline','--locked','--profile','dev-small','-p','codex-hepta-agentd','--lib','--bins']
started=time.monotonic();ru0=resource.getrusage(resource.RUSAGE_CHILDREN)
with (root/'14_check_agentd.stdout').open('wb') as out,(root/'14_check_agentd.stderr').open('wb') as err:
 try:
  p=subprocess.run(command,cwd=repo/'codex-rs',env=env,stdout=out,stderr=err,timeout=1000);code=p.returncode;timeout=False
 except subprocess.TimeoutExpired:code=None;timeout=True
ru1=resource.getrusage(resource.RUSAGE_CHILDREN)
def ident(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
receipt={'schema':'pft.agentd.full-crate-check.v1','command':command,'exit_code':code,'timed_out':timeout,'wall_seconds':time.monotonic()-started,'children_cpu_seconds_delta':ru1.ru_utime+ru1.ru_stime-ru0.ru_utime-ru0.ru_stime,'maximum_child_rss_kib_to_date':ru1.ru_maxrss,'source_freeze_sha256':source_id,'source_commit':'a088b487b014aac584cd6ba4098d994bde79ddb3','environment':{k:env[k] for k in ['RUSTUP_TOOLCHAIN','CARGO_TARGET_DIR','CARGO_BUILD_JOBS','CARGO_INCREMENTAL']},'stdout':ident(root/'14_check_agentd.stdout'),'stderr':ident(root/'14_check_agentd.stderr'),'linking_completed':False,'tests_run':False,'production_started':False}
(root/'FULL_CRATE_CHECK.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt),flush=True)
print((root/'14_check_agentd.stderr').read_text()[-6000:],flush=True)
raise SystemExit(0 if code==0 else 1)
