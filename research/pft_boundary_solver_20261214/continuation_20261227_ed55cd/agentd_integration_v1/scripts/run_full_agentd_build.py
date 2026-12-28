from pathlib import Path
import os,json,hashlib,subprocess,time,resource,shutil
root=Path('/tmp/pft_ed55cd_agentd_full_v1')
repo=root/'checkout'
env=os.environ.copy()
env.update(RUSTUP_TOOLCHAIN='1.96.0',CARGO_TARGET_DIR=str(root/'target'),CARGO_BUILD_JOBS='2',CARGO_INCREMENTAL='0',GIT_TERMINAL_PROMPT='0')
env['PATH']='/home/qian-qi/.cargo/bin:'+env.get('PATH','')
records=[]
def identity(path):
 b=Path(path).read_bytes()
 return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def run(label,command,timeout=240):
 started=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN)
 with (root/(label+'.stdout')).open('wb') as out,(root/(label+'.stderr')).open('wb') as err:
  try:
   p=subprocess.run(command,cwd=repo/'codex-rs',env=env,stdout=out,stderr=err,timeout=timeout)
   code=p.returncode;timed_out=False
  except subprocess.TimeoutExpired:
   code=None;timed_out=True
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 receipt={'label':label,'command':command,'exit_code':code,'timed_out':timed_out,'wall_seconds':time.monotonic()-started,'children_cpu_seconds_delta':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,'maximum_child_rss_kib_to_date':after.ru_maxrss,'stdout':identity(root/(label+'.stdout')),'stderr':identity(root/(label+'.stderr')),'disk_free_bytes_after':shutil.disk_usage(root).free}
 records.append(receipt);(root/'BUILD_OPERATIONS.json').write_text(json.dumps(records,indent=2)+'\n')
 print(json.dumps(receipt),flush=True)
 return code==0
if not run('10_fetch_exact_parent',['git','fetch','--filter=blob:none','--depth=1','origin','35d3c729b985037bdf7ddd71f49537a34dac9758'],180):raise SystemExit(1)
formatted=run('11_just_fmt',['/home/qian-qi/.cargo/bin/just','fmt','--base','35d3c729b985037bdf7ddd71f49537a34dac9758'],120)
patch=subprocess.run(['git','diff','--binary'],cwd=repo,env=env,capture_output=True,check=True).stdout
(root/'FORMAT_DIFF.patch').write_bytes(patch)
names=subprocess.run(['git','diff','--name-only'],cwd=repo,env=env,capture_output=True,text=True,check=True).stdout.splitlines()
allowed={'codex-rs/hepta-neuron/src/lib.rs','codex-rs/hepta-neuron/src/pft_vocabulary_head.rs','codex-rs/hepta-agentd/src/lib.rs','codex-rs/hepta-agentd/src/pft_vocabulary_same_hidden_adapter.rs'}
assert set(names)<=allowed,names
if names:
 snapshot=root/'formatted_source';snapshot.mkdir(exist_ok=False)
 for n in names:
  p=snapshot/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(repo/n,p)
 subprocess.run(['git','restore','--source=HEAD','--worktree','--']+names,cwd=repo,env=env,check=True,capture_output=True)
assert subprocess.run(['git','status','--porcelain'],cwd=repo,env=env,capture_output=True,text=True,check=True).stdout.strip()==''
listing=subprocess.run(['git','ls-files','-s','-z','--','codex-rs','scripts','.cargo','AGENTS.md','justfile'],cwd=repo,env=env,capture_output=True,check=True).stdout
files={};omitted=[]
for item in listing.split(b'\0'):
 if not item:continue
 header,name=item.split(b'\t',1);mode,blob,stage=header.decode().split();name=name.decode();p=repo/name
 if not p.exists() and not p.is_symlink():
  omitted.append(name);continue
 b=os.readlink(p).encode() if mode=='120000' else p.read_bytes()
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==blob,name
 files[name]={'bytes':len(b),'git_blob':blob,'sha256':hashlib.sha256(b).hexdigest(),'mode':mode}
assert omitted==['codex-rs/hepta-bao-adapter/qa/evidence/validation-20260908.json'],omitted
freeze={'schema':'pft.agentd.actual-full-build-source.v1','commit':'a088b487b014aac584cd6ba4098d994bde79ddb3','root_tree':'0eaba3bde183b08935c815f7dbcaea593c88eaea','files':files,'omitted_unread':omitted,'format_command_succeeded':formatted,'format_changed_paths_restored_to_published_bytes':names,'environment':{k:env[k] for k in ['RUSTUP_TOOLCHAIN','CARGO_TARGET_DIR','CARGO_BUILD_JOBS','CARGO_INCREMENTAL']},'build_scope':'default-feature codex-hepta-agentd library and both package binaries, profile dev-small; not whole workspace, no executable launched'}
(root/'ACTUAL_BUILD_SOURCE_FREEZE.json').write_text(json.dumps(freeze,indent=2)+'\n')
assert shutil.disk_usage(root).free>6*1024**3
if not run('12_metadata_offline',['/home/qian-qi/.cargo/bin/cargo','metadata','--offline','--locked','--no-deps','--format-version=1'],120):raise SystemExit(1)
ok=run('13_build_agentd',['/home/qian-qi/.cargo/bin/cargo','build','--offline','--locked','--profile','dev-small','-p','codex-hepta-agentd','--lib','--bins'],1200)
summary={'schema':'pft.agentd.full-build-summary.v1','source_freeze':identity(root/'ACTUAL_BUILD_SOURCE_FREEZE.json'),'build_succeeded':ok,'format_changed_paths':names,'operations':records,'production_started':False,'validation_data_read':False,'numeric_96_repeated':False}
(root/'FULL_BUILD_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps({'summary':summary,'last_stderr_tail':(root/'13_build_agentd.stderr').read_text()[-6000:]}),flush=True)
raise SystemExit(0 if ok else 1)
