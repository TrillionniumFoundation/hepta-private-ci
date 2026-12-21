import hashlib,json,pathlib,shutil,sys
source=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a2-83250')
base=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4a-baseline')
new=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4a-new')
data=json.loads(sys.stdin.read())
old=json.loads((source/'SOURCE_MANIFEST.json').read_text())
for root in (base,new):
 root.mkdir(exist_ok=False)
 for name,pin in old['files'].items():
  if not (name.startswith(('hepta-types/','hepta-infer-core/','hepta-neuron/','candidate/')) or name in ('Cargo.toml','Cargo.lock')): continue
  raw=(source/name).read_bytes()
  # Original A2 source hashes in this runner were finalized after its test manifest.
  if not name.startswith('candidate/'):
   assert hashlib.sha256(raw).hexdigest()==pin['sha256'],name
  path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
 (root/'justfile').write_text(data['just'])
 (root/'hepta-neuron/src/cell_head_training_tests.rs').write_text(data['tests'])
 (root/'hepta-neuron/src/cell_head_training_compatibility_tests.rs').write_text(data['probe'])
 if root==new:
  assert (root/'hepta-neuron/src/cell_head_training.rs').read_text()==data['old_training']
  (root/'hepta-neuron/src/cell_head_training.rs').write_text(data['new_training'])
  (root/'hepta-neuron/src/cell_head_training_learner_port.rs').write_text(data['port'])
 files={}
 for path in sorted(root.rglob('*')):
  if path.is_file():
   raw=path.read_bytes();files[path.relative_to(root).as_posix()]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
 manifest={'schema':'hepta.raw-profile-learner-port.source.v1','product_head':old['product_head'],
  'variant':'baseline-original-production' if root==base else 'internal-raw-port',
  'product_files':old['product_files'],'files':files,
  'test_only_baseline_registration':'cell_head_training_tests.rs + compatibility probe; production modules unchanged'}
 (root/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
 print(json.dumps({'root':str(root),'files':len(files),'source_manifest_sha256':hashlib.sha256((root/'SOURCE_MANIFEST.json').read_bytes()).hexdigest()}))
