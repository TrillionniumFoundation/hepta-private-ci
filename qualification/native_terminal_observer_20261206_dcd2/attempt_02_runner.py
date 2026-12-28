import datetime,fcntl,hashlib,json,os,pathlib,resource,stat,subprocess,sys,time,traceback
root=pathlib.Path('/home/qian-qi/hepta-observer-server-dcd208d0bfcd');source=root/'source';out=root/'attempt_02';out.mkdir()
cache=pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1');lock=cache.parent/'runner.lock'
env=os.environ.copy();env.update({'PATH':'/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:'+env['PATH'],'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_TARGET_DIR':str(cache),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_DEV_DEBUG':'0','RUSTFLAGS':'','CARGO_ENCODED_RUSTFLAGS':''})
prefix='codex-rs/hepta-infer-worker-host/src/'
expected={prefix+'native_app_server.rs':'d25f92315448416c6c692963cb0b85163e0a54298e5e2bee9a615ed862662b5f',prefix+'native_terminal_observer_server.rs':'17eaa663f370146a02f01496de48c652e4acde8e0c340787027fb94cea6725ee',prefix+'native_terminal_observer_store.rs':'48f4e4a9652d75d4d04ae38e0866431e40bbf9ae2ec36120ae8662ce6bbf3dcb',prefix+'native_terminal_observer_server_tests.rs':'73d698694c4caa9cd7a56e938d490c7c27831f9a9f145654b3811b94f53725e0'}
def hashes():return {p:hashlib.sha256((source/p).read_bytes()).hexdigest() for p in expected}
def run(name,command):
 start=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN)
 with (out/(name+'.stdout.log')).open('wb') as so,(out/(name+'.stderr.log')).open('wb') as se:
  result=subprocess.run(command,cwd=source/'codex-rs',env=env,stdout=so,stderr=se)
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 return {'command':command,'exit_code':result.returncode,'wall_seconds':time.monotonic()-start,'child_user_seconds':after.ru_utime-before.ru_utime,'child_system_seconds':after.ru_stime-before.ru_stime,'source_after':hashes()}
receipt={'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source':str(source),'baseline_commit':'9c0dd24a40723fb1b4529530eb35d4c2bf11928f','local_projection_commit':'1ad34f3923ac394f355b97ee195c765e2af4700e','original_materialize_job':'1a24b1ceac9-e37d-13c2e','previous_attempt':'attempt_01','before':hashes(),'test_started':False,'status':'started'}
(out/'started.json').write_text(json.dumps(receipt,indent=2)+'\n')
exit_code=1;fd=None
try:
 if receipt['before']!=expected:raise RuntimeError('frozen four-file source differs')
 changed=subprocess.check_output(['git','diff','--name-only'],cwd=source,text=True).splitlines()
 if sorted(changed)!=sorted(expected):raise RuntimeError('unexpected source paths')
 receipt['changed_paths_before']=changed
 receipt['line_counts']={p:len((source/p).read_text().splitlines()) for p in expected}
 (out/'source.before.diff').write_bytes(subprocess.check_output(['git','diff','--no-ext-diff','--binary'],cwd=source))
 fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW);m=os.fstat(fd)
 if (m.st_dev,m.st_ino)!=(2050,55876396) or not stat.S_ISREG(m.st_mode):raise RuntimeError('original shared lock differs')
 try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:
  receipt['status']='blocked_on_original_runner_lock';exit_code=75
 else:
  receipt['lock_identity']=[m.st_dev,m.st_ino];receipt['test_started']=True
  (out/'test-started.json').write_text(json.dumps(receipt,indent=2)+'\n')
  print(json.dumps({'state':'test_started','frozen_source_sha256':hashes()}),flush=True)
  receipt['test']=run('test',['just','test','--locked','--offline','-p','codex-hepta-infer-worker-host','--lib','-E','test(native_app_server::observer_server::tests::)','--test-threads','2','--retries','0'])
  if receipt['test']['exit_code']!=0:
   receipt['status']='test_failed';exit_code=receipt['test']['exit_code']
  else:
   receipt['fix']=run('fix',['just','fix','--locked','--offline','-p','codex-hepta-infer-worker-host','--lib'])
   receipt['fmt']=run('fmt',['just','fmt'])
   receipt['changed_paths_after']=subprocess.check_output(['git','diff','--name-only'],cwd=source,text=True).splitlines()
   (out/'source.after.diff').write_bytes(subprocess.check_output(['git','diff','--no-ext-diff','--binary'],cwd=source))
   receipt['postfix_scope_matches']=sorted(receipt['changed_paths_after'])==sorted(expected)
   receipt['status']='passed' if receipt['fix']['exit_code']==0 and receipt['fmt']['exit_code']==0 and receipt['postfix_scope_matches'] else 'post_test_gate_failed'
   exit_code=0 if receipt['status']=='passed' else 1
except Exception as error:
 receipt['status']='failed';receipt['error']=type(error).__name__+': '+str(error);(out/'failure.log').write_text(traceback.format_exc());exit_code=1
finally:
 if fd is not None:os.close(fd)
 receipt['ended_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
 receipt['logs']={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in out.iterdir() if p.suffix in ('.log','.diff')}
 (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt),flush=True)
sys.exit(exit_code)
