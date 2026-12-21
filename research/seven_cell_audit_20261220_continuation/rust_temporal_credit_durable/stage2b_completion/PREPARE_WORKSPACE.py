import pathlib,json,hashlib,shutil,sys,gzip
source=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-completion')
root=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-completion-v2')
data=json.loads(sys.stdin.read());parent=json.loads((source/'delivery_stage2b_completion/PROVENANCE.json').read_text())
pins=json.loads((source/'SOURCE_MANIFEST.json').read_text())['files']
for p in parent['code_elements']:pins['temporal/'+p['path']]=p
for name,pin in pins.items():assert hashlib.sha256((source/name).read_bytes()).hexdigest()==pin['sha256'],name
root.mkdir(exist_ok=False)
for name in pins:
 path=root/name;path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source/name,path)
shutil.copyfile(source/'PARENT_SOURCES.json',root/'PARENT_SOURCES.json')
shutil.copytree(source/'delivery_stage2b_completion',root/'review_baseline')
(root/'review_baseline/FINAL_SOURCES.json.gz').write_bytes(gzip.compress((json.dumps({p['path']:(source/'temporal'/p['path']).read_text() for p in parent['code_elements']},indent=2)+'\n').encode(),mtime=0))
for name,content in data['files'].items():(root/'temporal'/name).write_text(content)
(root/'PREPARE_INPUTS.json').write_text(json.dumps(data,indent=2)+'\n')
files={}
for name in pins:
 raw=(root/name).read_bytes();files[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
manifest={'schema':'hepta.a4b.completion.sources.v2','contract_commit':'0a2dfd1d422bca5501b059b6b3680118d16cd133','review_baseline_provenance_sha256':hashlib.sha256((source/'delivery_stage2b_completion/PROVENANCE.json').read_bytes()).hexdigest(),'files':files}
(root/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'root':str(root),'files':len(files),'manifest_sha256':hashlib.sha256((root/'SOURCE_MANIFEST.json').read_bytes()).hexdigest()}))
