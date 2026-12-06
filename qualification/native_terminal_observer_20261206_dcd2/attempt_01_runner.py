import datetime,fcntl,hashlib,json,os,pathlib,resource,stat,subprocess,time,traceback
root=pathlib.Path('/home/qian-qi/hepta-observer-server-dcd208d0bfcd');source=root/'source';out=root/'attempt_01';out.mkdir()
cache=pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1');lock=cache.parent/'runner.lock'
env=os.environ.copy();env.update({'PATH':'/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:'+env['PATH'],'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_TARGET_DIR':str(cache),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_DEV_DEBUG':'0','RUSTFLAGS':'','CARGO_ENCODED_RUSTFLAGS':''})
paths=['codex-rs/hepta-infer-worker-host/src/'+name for name in ['native_app_server.rs','native_terminal_observer_server.rs','native_terminal_observer_store.rs','native_terminal_observer_server_tests.rs']]
def hashes():return {path:hashlib.sha256((source/path).read_bytes()).hexdigest() for path in paths}
receipt={'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source':str(source),'original_materialize_job':'1a24b1ceac9-e37d-13c2e','before':hashes(),'status':'started'}
(out/'started.json').write_text(json.dumps(receipt,indent=2)+'\n')
try:
 start=time.monotonic()
 with (out/'fmt.stdout.log').open('wb') as so,(out/'fmt.stderr.log').open('wb') as se:
  fmt=subprocess.run(['just','fmt'],cwd=source/'codex-rs',env=env,stdout=so,stderr=se)
 receipt['fmt']={'exit_code':fmt.returncode,'wall_seconds':time.monotonic()-start,'after':hashes()}
 if fmt.returncode:raise RuntimeError('just fmt failed')
 changed=subprocess.check_output(['git','diff','--name-only'],cwd=source,text=True).splitlines()
 if sorted(changed)!=sorted(paths):raise RuntimeError('unexpected formatted changed paths '+repr(changed))
 receipt['changed_paths']=changed
 fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW);m=os.fstat(fd)
 if (m.st_dev,m.st_ino)!=(2050,55876396) or not stat.S_ISREG(m.st_mode):raise RuntimeError('original shared lock differs')
 try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:
  receipt['status']='blocked_on_original_runner_lock';receipt['test_started']=False
 else:
  command=['just','test','--locked','--offline','-p','codex-hepta-infer-worker-host','--lib','-E','test(native_app_server::observer_server::tests::)','--test-threads','2','--retries','0']
  receipt['test_started']=True;receipt['command']=command;receipt['lock_identity']=[m.st_dev,m.st_ino]
  (out/'test-started.json').write_text(json.dumps(receipt,indent=2)+'\n')
  print(json.dumps({'state':'test_started','command':command,'source_sha256':hashes()}),flush=True)
  start=time.monotonic();cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
  with (out/'test.stdout.log').open('wb') as so,(out/'test.stderr.log').open('wb') as se:
   result=subprocess.run(command,cwd=source/'codex-rs',env=env,stdout=so,stderr=se)
  final=resource.getrusage(resource.RUSAGE_CHILDREN)
  receipt.update({'test_exit_code':result.returncode,'test_wall_seconds':time.monotonic()-start,'child_user_seconds':final.ru_utime-cpu.ru_utime,'child_system_seconds':final.ru_stime-cpu.ru_stime,'source_after_test':hashes(),'status':'passed' if result.returncode==0 else 'failed'})
except Exception as error:
 receipt['status']='failed';receipt['error']=type(error).__name__+': '+str(error);(out/'failure.log').write_text(traceback.format_exc())
finally:
 receipt['ended_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();receipt['logs']={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in out.glob('*.log')}
 (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt),flush=True)
