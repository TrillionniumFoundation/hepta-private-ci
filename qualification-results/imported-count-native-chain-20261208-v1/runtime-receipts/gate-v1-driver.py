from pathlib import Path
import hashlib,json,tarfile,subprocess,os,time,sys
root=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust')
out=Path('/home/qian-qi/hepta-cell-closure-ca1a-imported-count-native-chain-gate-20261208-v1')
out.mkdir(mode=0o700)
prior=Path('/home/qian-qi/hepta-cell-closure-ca1a-imported-count-worker-population-gate-20261208-v5')
assert json.loads((prior/'RESULT.json').read_text())['result']=='PASS'
assert json.loads((prior/'FIX.json').read_text())['returncode']==0 and json.loads((prior/'FMT.json').read_text())['returncode']==0
previous=json.loads((prior/'SOURCE-AFTER-FMT.json').read_text())
assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==s for n,s in previous.items())
package=Path('/home/qian-qi/.local/state/hepta-cell-research/imported-count-native-chain-pretest-ca1a-20261208-v1.tar.gz')
assert hashlib.sha256(package.read_bytes()).hexdigest()=='b903d98528ba4ed12a86be8b63649fdf27ef86846cd53e1b672d69352ded1e44'
with tarfile.open(package,'r:gz') as archive:
 manifest=json.load(archive.extractfile('SOURCE-MANIFEST.json'))
 assert len(archive.getmembers())==len(manifest['files'])+1
 data={n:archive.extractfile(n).read() for n in manifest['files']}
for n,pins in manifest['files'].items():
 path=root/n
 assert (not path.exists()) if pins['pre'] is None else hashlib.sha256(path.read_bytes()).hexdigest()==pins['pre']
 assert len(data[n])==pins['size'] and hashlib.sha256(data[n]).hexdigest()==pins['post']
for n,pins in manifest['files'].items():
 path=root/n
 with path.open('xb' if pins['pre'] is None else 'wb') as f:
  f.write(data[n]);f.flush();os.fsync(f.fileno())
 path=out/'as-tested'/n;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data[n])
(out/'SYNC-MANIFEST.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
def snapshot():
 result={}
 for crate in sorted((root/'codex-rs').glob('hepta-*')):
  if not crate.is_dir():continue
  for path in sorted(crate.rglob('*')):
   if path.is_file() and not path.is_symlink() and not any(x in ('target','__pycache__','.git') for x in path.parts):
    result[path.relative_to(root).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
 for n in ['justfile','scripts/run-nextest.py','scripts/format.py','scripts/just-shell.py','codex-rs/Cargo.toml','codex-rs/Cargo.lock','codex-rs/.config/nextest.toml','codex-rs/rust-toolchain.toml']:
  result[n]=hashlib.sha256((root/n).read_bytes()).hexdigest()
 return result
before=snapshot();(out/'SOURCE-BEFORE.json').write_text(json.dumps(before,sort_keys=True,indent=2)+'\n')
env=os.environ.copy()
env.update(PATH='/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',CARGO_BUILD_JOBS='2',CARGO_NET_OFFLINE='true',HEPTA_EVENT_DEV_ORIGINALS='/home/qian-qi/hepta-cell-closure-ca1a-event-memory-originals-20261208-v1/event-memory-dev-v1/execution-v1',HEPTA_COUNT_CHILD_IDENTITY='/home/qian-qi/hepta-cell-closure-ca1a-event-memory-source-20261208-v1/runtime-qualification/IDENTITY.json',HEPTA_EVENT_MEMORY_SOURCE_CONFIG='/home/qian-qi/hepta-cell-closure-ca1a-event-memory-source-20261208-v1/runtime-qualification/CONFIG.json',HEPTA_IMPORTED_COUNT_UPDATE_REALM=str(out/'actual-count-chain'))
base=['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-agentd','--retries','0']
commands=[base,base+['--run-ignored','only','--success-output','immediate','-E','test(cognitive_current_cut_host::imported_observation::tests::count_update::actual_count_update_publishes_cold_restores_and_refuses_live_revocation)']]
records=[]
for i,argv in enumerate(commands):
 began=time.perf_counter_ns()
 with (out/f'TEST-{i}.stdout').open('xb') as stdout,(out/f'TEST-{i}.stderr').open('xb') as stderr:
  run=subprocess.run(argv,cwd=root/'codex-rs',env=env,stdout=stdout,stderr=stderr)
 record={'argv':argv,'returncode':run.returncode,'wall_ns':time.perf_counter_ns()-began}
 records.append(record);(out/f'TEST-{i}.json').write_text(json.dumps(record,sort_keys=True)+'\n');print(json.dumps(record),flush=True)
 if run.returncode:break
after=snapshot();(out/'SOURCE-AFTER.json').write_text(json.dumps(after,sort_keys=True,indent=2)+'\n')
result={'schema':'hepta.imported-count-native-chain-gate.v1','commands':records,'source_files':len(before),'source_unchanged':before==after,'new_scientific_independent_cases':0,'whole_package_model_forwards':None,'whole_package_program_executions':None,'whole_package_training':None,'result':'PASS' if len(records)==2 and all(r['returncode']==0 for r in records) and before==after else 'FAILED'}
(out/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result),flush=True)
sys.exit(0 if result['result']=='PASS' else 1)

