import pathlib,subprocess,os,json,hashlib,tarfile,time
root=pathlib.Path('/home/qq/hepta-q32-profile-consumer-3aaa-20261226');archive=root/'BUILD_INPUTS_V1.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='4ddd086f1040abe73f12074b9f7533a8490216c09127c34be15780f43d2f6baf'
with tarfile.open(archive) as t:
 for m in t.getmembers():
  p=pathlib.Path(m.name);assert m.isfile() and not p.is_absolute() and '..' not in p.parts
 t.extractall(root,filter='data')
for name in ('target','tmp'):(root/name).mkdir(mode=0o700)
env={**os.environ,'RUSTUP_TOOLCHAIN':'1.96.0','RUSTUP_AUTO_INSTALL':'0','CARGO_BUILD_JOBS':'1','CARGO_TARGET_DIR':str(root/'target'),'TMPDIR':str(root/'tmp'),'PATH':'/home/qq/.cargo/bin:'+os.environ['PATH'],'CARGO_NET_OFFLINE':'true'}
commands=[('prepare',['python3','-B',str(root/'package/prepare_runner.py'),'--repo',str(root/'repo'),'--destination',str(root/'workspace')],root,90),('format',['/home/qq/hepta-head-bank-3aaa-20261226/bin/just','fmt'],root/'workspace',40),('rust-version',['rustc','--version','--verbose'],root/'workspace',15),('build',['cargo','build','--locked','--offline','--release','-p','hepta-generator-v3-reference'],root/'workspace',180)]
receipt={'status':'running','commands':[]}
for stage,cmd,cwd,limit in commands:
 receipt['pending']={'stage':stage,'argv':cmd};(root/'RUST_BUILD.json').write_text(json.dumps(receipt,indent=2)+'\n');start=time.monotonic()
 p=subprocess.run(cmd,cwd=cwd,env=env,capture_output=True,text=True,timeout=limit)
 row={'stage':stage,'argv':cmd,'exit_code':p.returncode,'wall_seconds':time.monotonic()-start,'stdout':p.stdout,'stderr':p.stderr};receipt['commands'].append(row);receipt['pending']=None;(root/'RUST_BUILD.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(row),flush=True)
 if p.returncode:raise SystemExit(p.returncode)
manifest=json.loads((root/'workspace/SOURCE_MANIFEST.json').read_text());assert manifest['repository_revision']=='fb4f2d505a8c58edb96bdec8c684ca86bce675c2'
for f in manifest['source_files']:assert hashlib.sha256((root/'workspace'/f['workspace_path']).read_bytes()).hexdigest()==f['sha256']
exe=root/'target/release/hepta-generator-v3-reference';receipt.update(status='built',executable=str(exe),executable_sha256=hashlib.sha256(exe.read_bytes()).hexdigest(),source_manifest_sha256=hashlib.sha256((root/'workspace/SOURCE_MANIFEST.json').read_bytes()).hexdigest(),production_files_verified=len(manifest['source_files']))
(root/'RUST_BUILD.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps({k:v for k,v in receipt.items() if k!='commands'}))
