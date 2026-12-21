import pathlib,json,hashlib,shutil,sys
source=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-completion-v2')
root=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-durable')
data=json.loads(sys.stdin.read());parent=json.loads((source/'delivery_stage2b_completion/PROVENANCE.json').read_text())
pins=json.loads((source/'SOURCE_MANIFEST.json').read_text())['files']
for p in parent['code_elements']:pins['temporal/'+p['path']]=p
for name,pin in pins.items():assert hashlib.sha256((source/name).read_bytes()).hexdigest()==pin['sha256'],name
root.mkdir(exist_ok=False)
for name in pins:
 path=root/name;path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source/name,path)
(root/'PARENT_SOURCES.json').write_text(json.dumps({p.name:p.read_text() for p in sorted((source/'temporal').iterdir()) if p.is_file()},indent=2)+'\n')
for name,content in data['files'].items():(root/'temporal'/name).write_text(content)
(root/'PREPARE_INPUTS.json').write_text(json.dumps(data,indent=2)+'\n')
files={}
for directory in ['hepta-types','hepta-infer-core','hepta-neuron','hepta-learning-artifacts','candidate','admission','temporal']:
 for path in sorted((root/directory).rglob('*')):
  if path.is_file():
   raw=path.read_bytes();files[path.relative_to(root).as_posix()]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
for name in ['Cargo.toml','Cargo.lock','justfile']:
 raw=(root/name).read_bytes();files[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
manifest={'schema':'hepta.a4b.durable.sources.v1','contract_commit':'0a2dfd1d422bca5501b059b6b3680118d16cd133','parent_commit':'946da28489353c42f9a648b421bcff27042aa51d','parent_temporal_tree':'969fdc90ae471bc683dc6da51662e40b03c24e30','files':files}
(root/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'root':str(root),'files':len(files),'manifest_sha256':hashlib.sha256((root/'SOURCE_MANIFEST.json').read_bytes()).hexdigest()}))
