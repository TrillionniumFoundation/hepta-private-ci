import os,pathlib,json,hashlib,subprocess,fcntl,stat,time,resource,datetime,difflib,sys
ROOT=pathlib.Path('/home/qian-qi/hepta-provider-auth-dcd208d0bfcd')
SOURCE=ROOT/'source'
ATTEMPT=ROOT/'test-attempt-04-fix-only'
LOCK=pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/runner.lock')
CACHE='/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1'
os.umask(0o077)
ATTEMPT.mkdir(mode=0o700)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,value):
 p=ATTEMPT/name
 with p.open('w') as f:json.dump(value,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 fd=os.open(ATTEMPT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
def status():return subprocess.check_output(['git','status','--porcelain=v1','-z','--untracked-files=all'],cwd=SOURCE).decode()
def extras(s):return [x[3:] for x in s.split('\0') if x and x[3:] not in EXPECTED]
prior=json.loads((ROOT/'test-attempt-03/receipt.json').read_text())
assert prior['state']=='failed' and prior['exit_code']==1 and prior['stages'][-1]['phase']=='app-server-fix' and prior['stages'][-1]['exit_code']==0
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=SOURCE,text=True).strip()=='89b3b1ce20816c0840cad202e9736e4f165b30eb'
EXPECTED=prior['source_after'].copy()
receipt={'schema':'hepta.borrowed-provider-auth-fix-completion.v1','product_parent_commit':prior['product_parent_commit'],'source_projection_commit':prior['source_projection_commit'],'projection_is_upstream':False,'prior_job':'1a24bb5837d-e37d-13ff3','prior_guard_exit':1,'prior_app_server_fix_exit':0,'tests_run':False,'test_basis':'attempt02 five passed unit groups; attempt03 remaining unit group and two actual native-driver scenarios passed','started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'stages':[]}
env=os.environ.copy()
env.update({'PATH':'/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:'+env.get('PATH',''),'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_TARGET_DIR':CACHE,'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_DEV_DEBUG':'0','RUSTFLAGS':'','CARGO_ENCODED_RUSTFLAGS':'','GIT_OPTIONAL_LOCKS':'0','HEPTA_COGNITIVE_TEST_CODEX_EXE':CACHE+'/debug/codex'})
fd=None;locked=False;code=1
try:
 assert all(sha(SOURCE/p)==h for p,h in EXPECTED.items())
 old='codex-rs/app-server/src/request_processors/thread_processor_tests.rs'
 assert extras(status())==[old]
 fd=os.open(LOCK,os.O_RDONLY|os.O_NOFOLLOW);m=os.fstat(fd)
 assert stat.S_ISREG(m.st_mode) and (m.st_dev,m.st_ino)==(2050,55876396)
 fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);locked=True;receipt['lock_identity']=[m.st_dev,m.st_ino]
 save('started.json',receipt)
 olddiff=subprocess.check_output(['git','diff','--binary','--',old],cwd=SOURCE)
 (ATTEMPT/'app-server-out-of-scope-clippy.diff').write_bytes(olddiff)
 baseline=subprocess.check_output(['git','show','HEAD:'+old],cwd=SOURCE)
 receipt['old_test_restoration']={'path':old,'clippy_sha256':sha(SOURCE/old),'restored_sha256':hashlib.sha256(baseline).hexdigest()}
 (SOURCE/old).write_bytes(baseline)
 tested=json.loads((ROOT/'test-attempt-03/native-driver-tests.tested-source.json').read_text())
 p='codex-rs/app-server/src/lib.rs'
 oldtext=tested[p]['content'];now=(SOURCE/p).read_text()
 assert hashlib.sha256(oldtext.encode()).hexdigest()==tested[p]['sha256']=='01d4509226ec2e7124ffa32725be7b1b7ee18c72b4caa8544877510eadc0d404'
 assert sha(SOURCE/p)=='2ac155d9919ceb06d99af78cb50f93ff4420c3f5214202f14bcf4f7e6dd56fc7'
 assert now==oldtext.replace('    use std::path::Path;\n','    \n',1)
 (ATTEMPT/'lib-preexisting-unused-import.diff').write_text(''.join(difflib.unified_diff(oldtext.splitlines(True),now.splitlines(True),fromfile='tested/'+p,tofile='clippy/'+p)))
 (SOURCE/p).write_text(oldtext);EXPECTED[p]=tested[p]['sha256']
 assert not extras(status()) and all(sha(SOURCE/p)==h for p,h in EXPECTED.items())
 receipt['source_after_restoration']=EXPECTED.copy();save('restoration.json',receipt)
 print(json.dumps({'state':'running','restored_preexisting_clippy_only':True,'tests_repeated':False}),flush=True)
 for phase,command in [('agentd-fix',['just','fix','-p','codex-hepta-agentd','--locked','--offline','--lib','--bin','codex-hepta-agentd','--test','runtime_codex_product_e2e']),('fmt-after',['just','fmt','--base','HEAD'])]:
  before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic()
  with (ATTEMPT/(phase+'.stdout.log')).open('wb') as out,(ATTEMPT/(phase+'.stderr.log')).open('wb') as err:
   child=subprocess.run(command,cwd=SOURCE/'codex-rs',env=env,stdout=out,stderr=err)
  usage=resource.getrusage(resource.RUSAGE_CHILDREN);s=status();restored=[]
  known={'codex-rs/hepta-agentd/src/cell_split_owner_tests.rs','codex-rs/hepta-agentd/src/cognitive_context.rs'}
  if phase=='agentd-fix' and child.returncode==0 and extras(s) and set(extras(s)).issubset(known):
   extra=extras(s);(ATTEMPT/'agentd-out-of-scope-clippy.diff').write_bytes(subprocess.check_output(['git','diff','--binary','--',*extra],cwd=SOURCE))
   for p in extra:
    base=subprocess.check_output(['git','show','HEAD:'+p],cwd=SOURCE);restored.append({'path':p,'clippy_sha256':sha(SOURCE/p),'restored_sha256':hashlib.sha256(base).hexdigest()});(SOURCE/p).write_bytes(base)
   s=status();save('agentd-old-files-restoration.json',restored)
  stage={'phase':phase,'command':command,'exit_code':child.returncode,'wall_seconds':time.monotonic()-start,'child_user_seconds':usage.ru_utime-before.ru_utime,'child_system_seconds':usage.ru_stime-before.ru_stime,'restored_old_files':restored,'source_after':{p:sha(SOURCE/p) for p in EXPECTED},'git_status':s,'unexpected_source_paths':extras(s),'logs':{suffix:{'bytes':(ATTEMPT/(phase+suffix)).stat().st_size,'sha256':sha(ATTEMPT/(phase+suffix))} for suffix in ['.stdout.log','.stderr.log']}}
  receipt['stages'].append(stage);save(phase+'.receipt.json',stage);save('receipt.json',receipt)
  print(json.dumps({'phase':phase,'exit_code':child.returncode,'wall_seconds':stage['wall_seconds'],'unexpected_paths':extras(s)}),flush=True)
  if child.returncode:raise subprocess.CalledProcessError(child.returncode,command)
  if extras(s):raise RuntimeError('unexpected source scope; retain before proceeding')
 receipt['state']='completed';code=0
except BlockingIOError:receipt['state']='blocked';receipt['reason']='original lock busy';code=75
except BaseException as exc:
 receipt['state']='failed';receipt['exception']=type(exc).__name__+': '+str(exc)
 if isinstance(exc,subprocess.CalledProcessError):code=exc.returncode
finally:
 receipt['exit_code']=code;receipt['finished_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();receipt['source_after']={p:sha(SOURCE/p) for p in EXPECTED};receipt['git_status']=status();receipt['tests_not_rerun_after_fix_or_fmt']=True
 before=json.loads((ROOT/'test-attempt-03/native-driver-tests.tested-source.json').read_text())
 post=[]
 for p in EXPECTED:
  now=(SOURCE/p).read_text()
  if hashlib.sha256(now.encode()).hexdigest()!=before[p]['sha256']:
   post.append({'path':p,'before_sha256':before[p]['sha256'],'after_sha256':sha(SOURCE/p),'diff':''.join(difflib.unified_diff(before[p]['content'].splitlines(True),now.splitlines(True),fromfile='tested/'+p,tofile='final/'+p))})
 receipt['post_test_changed_paths']=[x['path'] for x in post];save('post-test-differences.json',post)
 (ATTEMPT/'final-tracked.diff').write_bytes(subprocess.check_output(['git','diff','--binary'],cwd=SOURCE))
 save('receipt.json',receipt)
 if fd is not None:
  if locked:fcntl.flock(fd,fcntl.LOCK_UN)
  os.close(fd)
 print(json.dumps({'state':receipt['state'],'exit_code':code,'lock_released':locked}),flush=True)
sys.exit(code)
