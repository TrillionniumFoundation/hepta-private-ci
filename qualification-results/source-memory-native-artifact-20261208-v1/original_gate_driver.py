import pathlib,hashlib,json,subprocess,os,time,sys
root=pathlib.Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust')
out=pathlib.Path('/home/qian-qi/hepta-cell-closure-ca1a-memory-artifact-gate-20261208-v1')
out.mkdir(mode=0o700)
expected={'hepta-agentd/src/lib.rs':'7d8bb3b30fd2ffb7692627f4b1acb2b0040ff9cd0ef2bbd020d6da54fba69093','hepta-agentd/src/observed_goal_error_shadow.rs':'e98eaf4c85d82b22ef63faf29aac9e42352b8582be6cdaca66d4296d8d9ef832','hepta-agentd/src/observed_goal_error_prospective.rs':'abb245ac41efd57d719e5fc781d55680ca03f4b9a9a9745446ac970a5fccbeba','hepta-agentd/src/observed_goal_error_shadow_tests.rs':'9e6b0f3b9dbab6c5a8d59338d2074dc73953dcea4e52d05edfe2e57231d5e466','hepta-neuron/src/lib.rs':'c1753fd30bb7d5e0958b0572dbd466c5d69f8f88c721f0c36b062c60b47234c0','hepta-neuron/src/cell_capsule_artifact.rs':'ea6704c97fb640b63591ecdb1360141e19cd520a1f986f5028f5c4bd6af61582'}
for name,sha in expected.items(): assert hashlib.sha256((root/'codex-rs'/name).read_bytes()).hexdigest()==sha,name
def snapshot():
 result={}
 for crate in sorted((root/'codex-rs').glob('hepta-*')):
  if not crate.is_dir():continue
  for p in sorted(crate.rglob('*')):
   if not p.is_file() or p.is_symlink() or any(v in ('target','__pycache__','.git') for v in p.parts):continue
   result[p.relative_to(root).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
 for name in ['justfile','scripts/run-nextest.py','scripts/format.py','scripts/just-shell.py','codex-rs/Cargo.toml','codex-rs/Cargo.lock','codex-rs/.config/nextest.toml','codex-rs/rust-toolchain.toml']:
  result[name]=hashlib.sha256((root/name).read_bytes()).hexdigest()
 return result
pre=snapshot()
(out/'SOURCE-BEFORE.json').write_text(json.dumps(pre,sort_keys=True,indent=2)+'\n')
env=os.environ.copy();env.update(PATH='/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',CARGO_BUILD_JOBS='2',CARGO_NET_OFFLINE='true',HEPTA_MEMORY_ARTIFACT_ORIGINALS='/home/qian-qi/hepta-cell-closure-ca1a-memory-artifact-originals-20261208-v1')
commands=[['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-agentd','--retries','0'],['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-agentd','--retries','0','--run-ignored','only','-E','test(source_memory_artifact::tests::read_original_cold_artifacts_and_rehashed_mutants)']]
records=[]
for index,argv in enumerate(commands):
 began=time.perf_counter_ns()
 with (out/f'TEST-{index}.stdout').open('wb') as stdout,(out/f'TEST-{index}.stderr').open('wb') as stderr:
  p=subprocess.run(argv,cwd=root/'codex-rs',env=env,stdout=stdout,stderr=stderr)
 record={'argv':argv,'returncode':p.returncode,'wall_ns':time.perf_counter_ns()-began}
 records.append(record);(out/f'TEST-{index}.json').write_text(json.dumps(record,sort_keys=True)+'\n')
 print(json.dumps(record,sort_keys=True),flush=True)
 if p.returncode: break
post=snapshot();(out/'SOURCE-AFTER.json').write_text(json.dumps(post,sort_keys=True,indent=2)+'\n')
result={'schema':'hepta.native-memory-artifact-gate.v1','commands':records,'source_files':len(pre),'source_unchanged':pre==post,'new_model_forwards':0,'new_program_executions':0,'new_training':0,'original_artifact_files':33,'result':'PASS' if len(records)==2 and all(r['returncode']==0 for r in records) and pre==post else 'FAILED'}
(out/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True),flush=True)
sys.exit(0 if result['result']=='PASS' else 1)
