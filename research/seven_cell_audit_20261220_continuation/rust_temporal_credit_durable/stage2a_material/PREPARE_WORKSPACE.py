import pathlib,json,hashlib,shutil,sys,subprocess,os,tomllib
source=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-data')
root=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-temporal')
data=json.loads(sys.stdin.read());root.mkdir(exist_ok=False)
for name in ['hepta-types','hepta-infer-core','hepta-neuron','hepta-learning-artifacts','candidate','admission']:
 shutil.copytree(source/name,root/name,ignore=shutil.ignore_patterns('target','__pycache__'))
for name in ['Cargo.toml','Cargo.lock']:shutil.copyfile(source/name,root/name)
assert (root/'candidate/credit_update.rs').read_text()==data['old_credit']
assert (root/'candidate/lib.rs').read_text()==data['old_lib']
assert data['new_credit'].split('impl CellUpdatePortV1')[1]==data['old_credit'].split('impl CellUpdatePortV1')[1]
(root/'A2_PARENT_SOURCES.json').write_text(json.dumps({'credit_update.rs':data['old_credit'],'lib.rs':data['old_lib']},indent=2)+'\n')
(root/'candidate/credit_update.rs').write_text(data['new_credit']);(root/'candidate/lib.rs').write_text(data['new_lib'])
t=root/'temporal';t.mkdir()
for name,content in data['files'].items():(t/name).write_text(content)
workspace=(root/'Cargo.toml').read_text();assert '"admission"]' in workspace
(root/'Cargo.toml').write_text(workspace.replace('"admission"]','"admission", "temporal"]'))
(root/'justfile').write_text(data['just'])
(root/'PREPARE_INPUTS.json').write_text(json.dumps(data,indent=2)+'\n')
old_lock=(root/'Cargo.lock').read_bytes();(root/'BEFORE_Cargo.lock').write_bytes(old_lock)
env=os.environ.copy();env['PATH']='/home/qian-qi/.cargo/bin:'+env.get('PATH','')
run=subprocess.run(['/home/qian-qi/.cargo/bin/just','prepare'],cwd=root,env=env,capture_output=True)
(root/'PREPARE_STDOUT.txt').write_bytes(run.stdout);(root/'PREPARE_STDERR.txt').write_bytes(run.stderr)
assert run.returncode==0,run.stderr.decode()
def external(raw):return sorted((p['name'],p['version'],p.get('source'),p.get('checksum')) for p in tomllib.loads(raw.decode())['package'] if p.get('source'))
assert external(old_lock)==external((root/'Cargo.lock').read_bytes()),'external lock versions changed'
files={}
for directory in ['hepta-types','hepta-infer-core','hepta-neuron','hepta-learning-artifacts','candidate','admission','temporal']:
 for path in sorted((root/directory).rglob('*')):
  if path.is_file():
   raw=path.read_bytes();files[path.relative_to(root).as_posix()]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
for name in ['Cargo.toml','Cargo.lock','justfile']:
 raw=(root/name).read_bytes();files[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
manifest={'schema':'hepta.a4b.temporal-material.sources.v1','contract_commit':'0a2dfd1d422bca5501b059b6b3680118d16cd133','base_stage1_tree':'d2de5ff242a04f8461f3bb3e581ac6797d90f493','product_parent':'2a361f8fb985e2243dab2fb352cadf44e91debff','files':files,'a2_propose_byte_equal':True,'external_lock_versions_unchanged':True}
(root/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'root':str(root),'files':len(files),'manifest_sha256':hashlib.sha256((root/'SOURCE_MANIFEST.json').read_bytes()).hexdigest(),'external_lock_versions_unchanged':True}))
