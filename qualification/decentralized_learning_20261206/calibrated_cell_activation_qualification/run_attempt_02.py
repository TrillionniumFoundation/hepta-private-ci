import os,sys,json,pathlib,subprocess,time,fcntl,hashlib,resource,stat,shutil,gzip,base64
root=pathlib.Path('/home/qian-qi/hepta-cell-activation-dcd208d0bfcd')
stage=root/'staging'; source=root/'source'; out=root/'attempt_02'
out.mkdir()
receipt={'source_baseline_commit':'9c0dd24a40723fb1b4529530eb35d4c2bf11928f','status':'starting','started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
def save(): (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
 b=os.readlink(p).encode() if p.is_symlink() else p.read_bytes()
 return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
start=time.monotonic(); save()
try:
 manifest_raw=gzip.decompress(base64.b64decode((stage/'SOURCE_PROJECTION.json.gz.b64').read_bytes()))
 if hashlib.sha256(manifest_raw).hexdigest()!='4c1be9a1aa9965ee9e32406705eeab09bd753aad076440f626b0234b427041f5': raise RuntimeError('source manifest bytes changed')
 manifest=json.loads(manifest_raw); (out/'SOURCE_PROJECTION.json').write_bytes(manifest_raw)
 if (source/'.git').exists(): raise RuntimeError('projection Git baseline already exists')
 shutil.copyfile('/home/qian-qi/hepta-edge-status-dcd208d0bfcd/source/codex-rs/hepta-agentd/src/lib.rs',source/'codex-rs/hepta-agentd/src/lib.rs')
 mismatches=[]
 for row in manifest['entries']:
  p=source/row['path']
  if not p.exists() or blob(p)!=row['git_blob_sha1']: mismatches.append(row['path'])
 receipt['baseline_blob_checks']=len(manifest['entries']); receipt['baseline_mismatches']=mismatches
 save()
 if mismatches: raise RuntimeError('native copy baseline mismatch')
 subprocess.run(['git','init','-q'],cwd=source,check=True)
 subprocess.run(['git','config','core.autocrlf','false'],cwd=source,check=True)
 paths=out/'baseline-paths.bin'; paths.write_bytes(b'\0'.join(r['path'].encode() for r in manifest['entries'])+b'\0')
 subprocess.run(['git','add','-f','--pathspec-from-file='+str(paths),'--pathspec-file-nul'],cwd=source,check=True)
 subprocess.run(['git','-c','user.name=Hepta Qualification','-c','user.email=qualification@localhost','commit','-qm','Verified native source projection of 9c0dd24; qualification files excluded'],cwd=source,check=True)
 tree={}
 for row in subprocess.check_output(['git','ls-tree','-rz','HEAD'],cwd=source).split(b'\0'):
  if row:
   header,name=row.split(b'\t',1); tree[name.decode()]=header.decode().split()[2]
 if tree!={r['path']:r['git_blob_sha1'] for r in manifest['entries']}: raise RuntimeError('projection Git tree does not match source manifest')
 receipt['local_projection_commit']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip()
 receipt['local_projection_is_upstream_commit']=False
 expected={'calibrated_cell_activation.rs':'17324fa441bc14e42692a0da1142464b545d125193b21bec9807c3038a273d0c','calibrated_cell_activation_tests.rs':'7350ace763a39337cd875e7c09c6dd25322edb4b842d4dd8253c199f20c581f1','LIB_EXPORTS.rs.txt':'fe0028d154ec7ffd78cede898f64fec69eb212bc18cb7ad60942c3c9f57a5025'}
 for name,digest in expected.items():
  if sha(stage/name)!=digest: raise RuntimeError('staged source changed: '+name)
 for name in ('calibrated_cell_activation.rs','calibrated_cell_activation_tests.rs'):
  target=source/'codex-rs/hepta-agentd/src'/name
  if target.exists() and sha(target)!=expected[name]: raise RuntimeError('prior owned module changed')
  shutil.copyfile(stage/name,target)
 lib=source/'codex-rs/hepta-agentd/src/lib.rs'; original=lib.read_bytes()
 if b'mod calibrated_cell_activation;' in original: raise RuntimeError('module exists')
 lib.write_bytes(original+b'\n'+(stage/'LIB_EXPORTS.rs.txt').read_bytes())
 cache=pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1')
 lock=cache.parent/'runner.lock'; fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW); meta=os.fstat(fd)
 if (meta.st_dev,meta.st_ino)!=(2050,55876396) or not stat.S_ISREG(meta.st_mode): raise RuntimeError('original lock changed')
 fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 env=os.environ.copy()
 env.update({'PATH':'/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:'+env['PATH'],'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_TARGET_DIR':str(cache),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_DEV_DEBUG':'0','RUSTFLAGS':'','CARGO_ENCODED_RUSTFLAGS':''})
 receipt['lock_identity']=[meta.st_dev,meta.st_ino]; receipt['rustc']=subprocess.check_output(['rustc','--version'],env=env,text=True).strip()
 commands=[['just','fmt'],['just','test','--locked','--offline','-p','codex-hepta-agentd','--lib','-E','test(calibrated_cell_)','--test-threads','2','--retries','0']]
 receipt['commands']=commands; receipt['steps']=[]; save()
 allowed={'codex-rs/hepta-agentd/src/lib.rs','codex-rs/hepta-agentd/src/calibrated_cell_activation.rs','codex-rs/hepta-agentd/src/calibrated_cell_activation_tests.rs'}
 for index,command in enumerate(commands):
  if index==1:
   changed=[r['path'] for r in manifest['entries'] if blob(source/r['path'])!=r['git_blob_sha1']]
   receipt['changes_after_format']=changed
   if set(changed)-allowed: raise RuntimeError('formatter changed unrelated source')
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
 receipt['status']='complete'; receipt['exit_code']=0
except Exception as error:
 receipt['status']='failed';receipt['error']=str(error);receipt['exit_code']=1
finally:
 receipt['outer_wall_seconds']=time.monotonic()-start
 receipt['logs']={p.name:{'bytes':p.stat().st_size,'sha256':sha(p)} for p in out.glob('*.log')}
 save()
 print(json.dumps(receipt),flush=True)
sys.exit(receipt['exit_code'])
