import pathlib,shutil,json,hashlib,sys
source=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a3')
a4a=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4a-new')
root=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-data')
data=json.loads(sys.stdin.read())
root.mkdir(exist_ok=False)
for name in ['hepta-types','hepta-infer-core','hepta-neuron','hepta-learning-artifacts','candidate','admission']:
 shutil.copytree(source/name,root/name,ignore=shutil.ignore_patterns('target','__pycache__'))
for name in ['Cargo.toml','Cargo.lock']:
 shutil.copyfile(source/name,root/name)
for name in ['cell_head_training.rs','cell_head_training_tests.rs','cell_head_training_learner_port.rs','cell_head_training_compatibility_tests.rs']:
 shutil.copyfile(a4a/'hepta-neuron/src'/name,root/'hepta-neuron/src'/name)
p=root/'hepta-neuron/src'
assert (p/'cell_head_training.rs').read_text()==data['old_training']
assert (p/'lib.rs').read_text()==data['old_lib']
assert hashlib.sha256((p/'cell_head_training_frame_store.rs').read_bytes()).hexdigest()=='8af6064b7a1278bf66a1a51c76b35b1e8b403e449ecd9e4bc116db33bd51df72'
before={}
for path in sorted(root.rglob('*')):
 if path.is_file():
  raw=path.read_bytes();before[path.relative_to(root).as_posix()]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
(root/'BEFORE_MANIFEST.json').write_text(json.dumps(before,indent=2)+'\n')
for name,key in [('cell_head_training.rs','training'),('lib.rs','lib'),('cell_training_data.rs','facade'),('cell_training_data_tests.rs','tests')]:
 (p/name).write_text(data[key])
(root/'justfile').write_text(data['just'])
(root/'PREPARATION_INPUTS.json').write_text(json.dumps(data,indent=2)+'\n')
(root/'EXECUTION_CONTRACT_ZH.md').write_text(data['contract'])
files={}
for path in sorted(root.rglob('*')):
 if path.is_file() and (path.suffix=='.rs' or path.name in ['Cargo.toml','Cargo.lock','justfile']):
  raw=path.read_bytes();files[path.relative_to(root).as_posix()]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
manifest={'schema':'hepta.a4b.data-facade.sources.v1','contract_commit':'0a2dfd1d422bca5501b059b6b3680118d16cd133','product_parent':'2a361f8fb985e2243dab2fb352cadf44e91debff','files':files,'original_frame_store_sha256':'8af6064b7a1278bf66a1a51c76b35b1e8b403e449ecd9e4bc116db33bd51df72'}
(root/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'root':str(root),'source_files':len(files),'manifest_sha256':hashlib.sha256((root/'SOURCE_MANIFEST.json').read_bytes()).hexdigest()}))
