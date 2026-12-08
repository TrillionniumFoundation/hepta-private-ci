from pathlib import Path
import hashlib,json,tarfile,subprocess,os,time,sys
root=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust')
out=Path('/home/qian-qi/hepta-cell-closure-ca1a-imported-count-worker-population-gate-20261208-v1')
out.mkdir(mode=0o700)
package=Path('/home/qian-qi/.local/state/hepta-cell-research/imported-count-worker-population-pretest-ca1a-20261208-v1.tar.gz')
assert hashlib.sha256(package.read_bytes()).hexdigest()=='e4f408bede021e74fe3a364c62f06a1417f2b777b2e66033356b76fdd8c5d809'
with tarfile.open(package) as archive:
 manifest=json.load(archive.extractfile('MANIFEST.json'))
 data={}
 for name,pins in manifest['files'].items():
  path=root/name
  assert (not path.exists()) if pins['pre'] is None else hashlib.sha256(path.read_bytes()).hexdigest()==pins['pre'],name
  value=archive.extractfile('source/'+name).read()
  assert len(value)==pins['size'] and hashlib.sha256(value).hexdigest()==pins['post'],name
  data[name]=value
 for name,value in data.items(): (root/name).write_bytes(value)
(out/'SYNC-MANIFEST.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
def snapshot():
 result={}
 for crate in sorted((root/'codex-rs').glob('hepta-*')):
  if not crate.is_dir():continue
  for path in sorted(crate.rglob('*')):
   if path.is_file() and not path.is_symlink() and not any(x in ('target','__pycache__','.git') for x in path.parts):
    result[path.relative_to(root).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
 for name in ['justfile','scripts/run-nextest.py','scripts/format.py','scripts/just-shell.py','codex-rs/Cargo.toml','codex-rs/Cargo.lock','codex-rs/.config/nextest.toml','codex-rs/rust-toolchain.toml']:
  result[name]=hashlib.sha256((root/name).read_bytes()).hexdigest()
 return result
before=snapshot();(out/'SOURCE-BEFORE.json').write_text(json.dumps(before,sort_keys=True,indent=2)+'\n')
for name,value in data.items():
 path=out/'as-tested'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(value)
env=os.environ.copy()
env.update(PATH='/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',CARGO_BUILD_JOBS='2',CARGO_NET_OFFLINE='true',HEPTA_EVENT_DEV_ORIGINALS='/home/qian-qi/hepta-cell-closure-ca1a-event-memory-originals-20261208-v1/event-memory-dev-v1/execution-v1',HEPTA_COUNT_CHILD_IDENTITY='/home/qian-qi/hepta-cell-closure-ca1a-event-memory-source-20261208-v1/runtime-qualification/IDENTITY.json',HEPTA_IMPORTED_COUNT_REALM=str(out/'actual-imported-count-realm'),HEPTA_EVENT_MEMORY_SOURCE_CONFIG='/home/qian-qi/hepta-cell-closure-ca1a-event-memory-source-20261208-v1/runtime-qualification/CONFIG.json',HEPTA_EVENT_MEMORY_PROCESS_TEST_ROOT=str(out/'actual-worker-failures'))
base=['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-agentd','--retries','0']
commands=[base,base+['--run-ignored','only','--success-output','immediate','-E','test(cognitive_current_cut_host::imported_observation::tests::actual_six_sources_enter_native_memory_and_independent_imported_dataset)'],base+['--run-ignored','only','--success-output','immediate','-E','test(event_memory_process::tests::original_child_failures_preserve_exact_input_and_synchronous_exit)']]
records=[]
for i,argv in enumerate(commands):
 started=time.perf_counter_ns()
 with (out/f'TEST-{i}.stdout').open('xb') as stdout,(out/f'TEST-{i}.stderr').open('xb') as stderr:
  process=subprocess.run(argv,cwd=root/'codex-rs',env=env,stdout=stdout,stderr=stderr)
 record={'argv':argv,'returncode':process.returncode,'wall_ns':time.perf_counter_ns()-started}
 records.append(record);(out/f'TEST-{i}.json').write_text(json.dumps(record,sort_keys=True)+'\n');print(json.dumps(record,sort_keys=True),flush=True)
 if process.returncode: break
after=snapshot();(out/'SOURCE-AFTER.json').write_text(json.dumps(after,sort_keys=True,indent=2)+'\n')
result={'schema':'hepta.imported-count-worker-population-joint-gate.v1','commands':records,'source_files':len(before),'source_unchanged':before==after,'new_scientific_independent_cases':0,'whole_package_model_forwards':None,'whole_package_program_executions':None,'whole_package_training':None,'result':'PASS' if len(records)==3 and all(x['returncode']==0 for x in records) and before==after else 'FAILED'}
(out/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True),flush=True)
sys.exit(0 if result['result']=='PASS' else 1)
