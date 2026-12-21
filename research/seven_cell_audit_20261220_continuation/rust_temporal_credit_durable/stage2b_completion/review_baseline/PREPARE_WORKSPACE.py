import pathlib,json,hashlib,shutil,sys
source=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-material-sealed')
root=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-completion')
data=json.loads(sys.stdin.read());parent=json.loads((source/'delivery_stage2a/PROVENANCE.json').read_text())
pins=json.loads((source/'SOURCE_MANIFEST.json').read_text())['files']
for name,p in parent['code_files'].items():pins['temporal/'+name]=p
for p in parent['a2_elements']:pins['candidate/'+p['path'].split('/')[-1]]=p
for name,pin in pins.items():
 assert hashlib.sha256((source/name).read_bytes()).hexdigest()==pin['sha256'],name
root.mkdir(exist_ok=False)
for name in pins:
 path=root/name;path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source/name,path)
(root/'PARENT_SOURCES.json').write_text(json.dumps({n:(source/'temporal'/n).read_text() for n in parent['code_files']},indent=2)+'\n')
for name,content in data['files'].items():(root/'temporal'/name).write_text(content)
(root/'PREPARE_INPUTS.json').write_text(json.dumps(data,indent=2)+'\n')
files={}
for path in sorted(root.rglob('*')):
 if path.is_file() and (path.suffix in ['.rs','.toml'] or path.name in ['Cargo.lock','justfile']):
  raw=path.read_bytes();files[path.relative_to(root).as_posix()]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
manifest={'schema':'hepta.a4b.completion.sources.v1','contract_commit':'0a2dfd1d422bca5501b059b6b3680118d16cd133','stage2a_code_tree':'61699ae2ddee65b0047934dcd9c0a2c739f5af09','stage2a_provenance_sha256':hashlib.sha256((source/'delivery_stage2a/PROVENANCE.json').read_bytes()).hexdigest(),'files':files}
(root/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'root':str(root),'files':len(files),'manifest_sha256':hashlib.sha256((root/'SOURCE_MANIFEST.json').read_bytes()).hexdigest()}))
