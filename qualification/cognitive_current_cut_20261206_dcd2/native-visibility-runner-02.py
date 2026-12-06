import fcntl,hashlib,json,os,pathlib,re,resource,stat,subprocess,sys,time,traceback
root=pathlib.Path('/home/qian-qi/hepta-memory-current-cut-dcd208d0bfcd');source=root/'source';out=root/'native-visibility-02';out.mkdir()
prior=json.loads((root/'finalization-01/receipt.json').read_text());expected=prior['final_source']
cache=pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1');lock=cache.parent/'runner.lock'
command=['just','test','--locked','--offline','-p','codex-hepta-agentd','--lib','-E','test(current_cut_registry_scope_and_private_production_token_are_not_descriptive_metadata)','--test-threads','1','--retries','0']
env=os.environ.copy();env.update({'PATH':'/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:'+env['PATH'],'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_TARGET_DIR':str(cache),'CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_DEV_DEBUG':'0','RUSTFLAGS':'','CARGO_ENCODED_RUSTFLAGS':''})
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def changed():
 data=subprocess.check_output(['git','diff','--name-only','-z'],cwd=source)+subprocess.check_output(['git','ls-files','--others','--exclude-standard','-z'],cwd=source)
 return sorted({x.decode() for x in data.split(b'\0') if x})
def save(name,value):
 with (out/name).open('w') as f:json.dump(value,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
receipt={'schema':'hepta.current-cut-final-visibility-qualification.v1','previous_runtime_tests':'native-attempt-01: 8/8 passed before visibility-only restriction','change':'pub fn production_authority -> pub(super) fn production_authority; runtime bodies identical','command':command,'source':str(source),'expected_source':expected,'no_repeat_fix':True,'declared_tests':1,'lock':str(lock)}
fd=None;code=1;t=time.monotonic();r0=resource.getrusage(resource.RUSAGE_CHILDREN)
try:
 fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW);m=os.fstat(fd)
 assert stat.S_ISREG(m.st_mode) and (m.st_dev,m.st_ino)==(2050,55876396)
 fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 receipt['lock_identity']=[m.st_dev,m.st_ino];receipt['rustc']=subprocess.check_output(['rustc','--version'],env=env,text=True).strip()
 assert changed()==sorted(expected),changed()
 assert all(sha(source/p)==v['sha256'] for p,v in expected.items())
 receipt['started_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime());save('started.json',receipt)
 with (out/'stdout.log').open('wb') as stdout,(out/'stderr.log').open('wb') as stderr:
  result=subprocess.run(command,cwd=source/'codex-rs',env=env,stdout=stdout,stderr=stderr,check=False)
  stdout.flush();os.fsync(stdout.fileno());stderr.flush();os.fsync(stderr.fileno())
 receipt['child_exit']=result.returncode
 assert result.returncode==0
 log=(out/'stderr.log').read_text()
 assert re.search(r'\b1 tests? run:\s+1 passed\b',log), 'expected one actually executed passing test'
 assert 'current_cut_registry_scope_and_private_production_token_are_not_descriptive_metadata' in log
 assert changed()==sorted(expected),changed()
 assert all(sha(source/p)==v['sha256'] for p,v in expected.items())
 receipt['complete']=True;receipt['tests_passed']=1;code=0
except BaseException as error:
 receipt['error']=str(error);receipt['traceback']=traceback.format_exc();print(receipt['traceback'],file=sys.stderr,flush=True)
finally:
 r1=resource.getrusage(resource.RUSAGE_CHILDREN)
 receipt.update({'exit_code':code,'wall_seconds':time.monotonic()-t,'child_user_seconds':r1.ru_utime-r0.ru_utime,'child_system_seconds':r1.ru_stime-r0.ru_stime,'final_changed_paths':changed(),'source_after':{p:sha(source/p) for p in expected},'logs':{name:{'bytes':(out/name).stat().st_size,'sha256':sha(out/name)} for name in ['stdout.log','stderr.log'] if (out/name).exists()}})
 save('receipt.json',receipt);print(json.dumps(receipt),flush=True)
 if fd is not None:os.close(fd)
sys.exit(code)
