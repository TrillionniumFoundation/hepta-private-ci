import os,sys,json,pathlib,subprocess,time,fcntl,hashlib,resource,stat,shutil
root=pathlib.Path('/home/qian-qi/hepta-cell-activation-dcd208d0bfcd')
stage=root/'staging_v3'; source=root/'source'; out=root/'attempt_03'
out.mkdir()
receipt={'source_baseline_commit':'9c0dd24a40723fb1b4529530eb35d4c2bf11928f','status':'starting','purpose':'pin OOD threshold, expose Q24 alias, and integrate actual SourceSet numerical retention','started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
def save(): (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
 b=os.readlink(p).encode() if p.is_symlink() else p.read_bytes()
 return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
start=time.monotonic(); save()
try:
 prior=json.loads((root/'attempt_02/receipt.json').read_text())
 for path,expected in prior['test_source_sha256'].items():
  if sha(source/path)!=expected: raise RuntimeError('prior qualified source changed: '+path)
 expected={"calibrated_cell_activation.rs":"67176bde97138632306e02e6cc9834210cbc0790086420989719e73ae0e83ba0","calibrated_cell_activation_tests.rs":"5fbdf04e3a086ed2ea31666ec53f81dc0f08d5151c7b9a556a7d5d8970833437","calibrated_cell_activation_learning_tests.rs":"e1336502192594b4123947d50f1de55db44849110301b30bca3c913ae0f40a81"}
 for name,digest in expected.items():
  if sha(stage/name)!=digest: raise RuntimeError('staged patch changed: '+name)
 cache=pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1')
 lock=cache.parent/'runner.lock'; fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW); meta=os.fstat(fd)
 if (meta.st_dev,meta.st_ino)!=(2050,55876396) or not stat.S_ISREG(meta.st_mode): raise RuntimeError('original lock changed')
 try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError: raise RuntimeError('blocked: original runner lock is busy; no source mutation')
 for name in expected:
  shutil.copyfile(stage/name,source/'codex-rs/hepta-agentd/src'/name)
 env=os.environ.copy()
 env.update({'PATH':'/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:'+env['PATH'],'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_TARGET_DIR':str(cache),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_DEV_DEBUG':'0','RUSTFLAGS':'','CARGO_ENCODED_RUSTFLAGS':''})
 receipt['lock_identity']=[meta.st_dev,meta.st_ino]; receipt['rustc']=subprocess.check_output(['rustc','--version'],env=env,text=True).strip()
 receipt['staged_sha256']=expected
 commands=[['just','fix','--locked','--offline','-p','codex-hepta-agentd'],['just','fmt'],['just','test','--locked','--offline','-p','codex-hepta-agentd','--lib','-E','test(calibrated_cell_)','--test-threads','2','--retries','0']]
 receipt['commands']=commands; receipt['steps']=[]; save()
 allowed={'codex-rs/hepta-agentd/src/lib.rs'}|{'codex-rs/hepta-agentd/src/'+name for name in expected}
 manifest=json.loads((root/'attempt_02/SOURCE_PROJECTION.json').read_text())
 for index,command in enumerate(commands):
  if index==2:
   changed=[r['path'] for r in manifest['entries'] if blob(source/r['path'])!=r['git_blob_sha1']]
   receipt['changes_after_fix_and_format']=changed
   if set(changed)-allowed: raise RuntimeError('fix/format changed unrelated baseline source')
   before={p:sha(source/p) for p in sorted(allowed)}
   receipt['test_source_sha256']=before; save()
  t=time.monotonic(); r0=resource.getrusage(resource.RUSAGE_CHILDREN)
  with (out/f'step{index}.stdout.log').open('wb') as stdout,(out/f'step{index}.stderr.log').open('wb') as stderr:
   result=subprocess.run(command,cwd=source/'codex-rs',env=env,stdout=stdout,stderr=stderr,check=False)
  r1=resource.getrusage(resource.RUSAGE_CHILDREN)
  receipt['steps'].append({'command':command,'exit_code':result.returncode,'wall_seconds':time.monotonic()-t,'user_seconds':r1.ru_utime-r0.ru_utime,'system_seconds':r1.ru_stime-r0.ru_stime})
  save()
  if result.returncode: raise RuntimeError('command failed: '+str(index))
 receipt['test_source_unchanged']=before=={p:sha(source/p) for p in sorted(allowed)}
 if not receipt['test_source_unchanged']: raise RuntimeError('test source changed')
 unexpected=[r['path'] for r in manifest['entries'] if r['path'] not in allowed and blob(source/r['path'])!=r['git_blob_sha1']]
 receipt['unexpected_baseline_changes_after_tests']=unexpected
 if unexpected: raise RuntimeError('baseline changed during tests')
 receipt['status']='complete'; receipt['exit_code']=0
except Exception as error:
 receipt['status']='blocked' if str(error).startswith('blocked:') else 'failed'
 receipt['error']=str(error);receipt['exit_code']=1
finally:
 receipt['outer_wall_seconds']=time.monotonic()-start
 receipt['logs']={p.name:{'bytes':p.stat().st_size,'sha256':sha(p)} for p in out.glob('*.log')}
 save()
 print(json.dumps(receipt),flush=True)
sys.exit(receipt['exit_code'])
