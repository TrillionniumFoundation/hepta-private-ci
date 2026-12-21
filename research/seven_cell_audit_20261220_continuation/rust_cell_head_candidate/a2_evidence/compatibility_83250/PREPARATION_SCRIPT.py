import hashlib,json,pathlib,shutil,subprocess
repo=pathlib.Path('/home/agent/hepta-audit-4f93/hepta-seven-cells')
here=repo/'research/seven_cell_audit_20261220_continuation/rust_cell_head_candidate'
output=pathlib.Path('/home/agent/hepta-audit-4f93/a2-harness-83250')
ref='83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a'
roots=['codex-rs/hepta-types','codex-rs/hepta-infer-core','codex-rs/hepta-neuron']
baseline=json.loads((here/'product_sources.json').read_text())
old={p['path']:p for p in baseline['files']}
output.mkdir(exist_ok=False)
copied=[]
for line in subprocess.check_output(['git','-C',str(repo),'ls-tree','-r',ref,*roots],text=True).splitlines():
 header,name=line.split('\t',1)
 if not (name.endswith('.rs') or name.endswith('/Cargo.toml')): continue
 mode,kind,blob=header.split()
 assert kind=='blob' and mode=='100644',name
 raw=subprocess.check_output(['git','-C',str(repo),'cat-file','blob',blob])
 assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==blob
 relative=pathlib.PurePosixPath(name)
 target=output/pathlib.Path(*relative.parts[1:])
 target.parent.mkdir(parents=True,exist_ok=True)
 target.write_bytes(raw)
 copied.append({'path':name,'workspace_path':target.relative_to(output).as_posix(),'git_blob':blob,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)})
(output/'candidate').mkdir()
for path in sorted(here.glob('*.rs'))+[here/'Cargo.toml']:
 shutil.copyfile(path,output/'candidate'/path.name)
for source,target in [('Workspace.toml','Cargo.toml'),('Cargo.lock','Cargo.lock'),('justfile','justfile')]: shutil.copyfile(here/source,output/target)
files={p.relative_to(output).as_posix():{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(output.rglob('*')) if p.is_file()}
record={'schema':'hepta.rust-head-harness-source.v1','product_head':ref,'product_files':copied,'files':files,'rust_executed':False}
(output/'SOURCE_MANIFEST.json').write_text(json.dumps(record,indent=2)+'\n')
compatibility={}
for r in ['dd25ea192c1be82044066706d38d894f74865ee6',ref]:
 current={}
 for line in subprocess.check_output(['git','-C',str(repo),'ls-tree','-r',r,*roots],text=True).splitlines():
  header,name=line.split('\t',1)
  if name.endswith('.rs') or name.endswith('/Cargo.toml'): current[name]=header.split()[2]
 compatibility[r]={'files':len(current),'identical_to_a1':[n for n,b in current.items() if n in old and old[n]['git_blob']==b],'changed_from_a1':[n for n,b in current.items() if n in old and old[n]['git_blob']!=b],'added_from_a1':[n for n in current if n not in old],'absent_from_a1':[n for n in old if n not in current]}
(output/'COMPATIBILITY.json').write_text(json.dumps({'baseline_head':baseline['head'],'refs':compatibility},indent=2)+'\n')
print(json.dumps({'product_files':len(copied),'harness_files':len(files),'bytes':sum(e['bytes'] for e in files.values()),'manifest_sha256':hashlib.sha256((output/'SOURCE_MANIFEST.json').read_bytes()).hexdigest(),'delta_counts':{r:{k:len(v) if isinstance(v,list) else v for k,v in d.items()} for r,d in compatibility.items()}}))
