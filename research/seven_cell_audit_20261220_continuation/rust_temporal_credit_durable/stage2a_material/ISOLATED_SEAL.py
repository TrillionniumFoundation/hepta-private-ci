import pathlib,json,hashlib,shutil,sys
src=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-temporal'); dst=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-material-sealed')
assert not dst.exists()
manifest=json.loads((src/'SOURCE_MANIFEST.json').read_text())
for name,pin in manifest['files'].items():
 path=src/name
 assert path.is_file() and not path.is_symlink()
 assert hashlib.sha256(path.read_bytes()).hexdigest()==pin['sha256'],name
dst.mkdir()
for name in manifest['files']:
 out=dst/name;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src/name,out)
for name in ['SOURCE_MANIFEST.json','PREPARE_INPUTS.json','A2_PARENT_SOURCES.json','BEFORE_Cargo.lock','PREPARE_STDOUT.txt','PREPARE_STDERR.txt']:
 if not (dst/name).exists():shutil.copyfile(src/name,dst/name)
shutil.copytree(src/'evidence',dst/'evidence')
import pathlib,json,hashlib,gzip,difflib,subprocess,os,sys,shutil
root=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-material-sealed');data=json.loads(sys.stdin.read())
labels=['material_round1','a2_compat_round1']
for label,count in zip(labels,[3,17]):
 r=json.loads((root/'evidence'/label/'TEST_RESULT.json').read_text());assert r['exit_code']==0 and not r['source_changes']
 assert str(count)+' passed; 0 failed' in (root/'evidence'/label/'TEST_STDOUT.txt').read_text()
changed=['candidate/credit_update.rs','candidate/lib.rs']+[p.relative_to(root).as_posix() for p in sorted((root/'temporal').glob('*.rs'))]
before={n:(root/n).read_text() for n in changed}
env=os.environ.copy();env['PATH']='/home/qian-qi/.cargo/bin:'+env.get('PATH','')
fmt=subprocess.run(['/home/qian-qi/.cargo/bin/just','fmt'],cwd=root,env=env,capture_output=True)
assert fmt.returncode==0,fmt.stderr.decode()
after={n:(root/n).read_text() for n in changed}
old=json.loads((root/'A2_PARENT_SOURCES.json').read_text())
assert after['candidate/credit_update.rs'].split('impl CellUpdatePortV1')[1]==old['credit_update.rs'].split('impl CellUpdatePortV1')[1]
manifest=json.loads((root/'SOURCE_MANIFEST.json').read_text())
drift=[n for n,pin in manifest['files'].items() if n not in changed and hashlib.sha256((root/n).read_bytes()).hexdigest()!=pin['sha256']]
assert not drift,drift
d=root/'delivery_stage2a';d.mkdir(exist_ok=False)
for label in labels:
 out=d/'evidence'/label;out.mkdir(parents=True)
 for name in ['TEST_RESULT.json','TEST_STDOUT.txt','TEST_STDERR.txt']:shutil.copyfile(root/'evidence'/label/name,out/name)
 (out/'SOURCE_MANIFEST.json.gz').write_bytes(gzip.compress((root/'evidence'/label/'SOURCE_MANIFEST.json').read_bytes(),mtime=0))
for name in ['SOURCE_MANIFEST.json','PREPARE_INPUTS.json','A2_PARENT_SOURCES.json']:
 (d/(name+'.gz')).write_bytes(gzip.compress((root/name).read_bytes(),mtime=0))
(d/'PREFORMAT_SOURCES.json.gz').write_bytes(gzip.compress((json.dumps(before,indent=2)+'\n').encode(),mtime=0))
for name in ['Cargo.lock','BEFORE_Cargo.lock','justfile','PREPARE_STDOUT.txt','PREPARE_STDERR.txt']:shutil.copyfile(root/name,d/name)
shutil.copyfile(root/'Cargo.toml',d/'Workspace.toml')
(d/'PREPARE_WORKSPACE.py').write_text(data['prepare']);(d/'RUN_SCOPED.py').write_text(data['runner']);(d/'README_ZH.md').write_text(data['readme'])
hashes=lambda m:{n:hashlib.sha256(v.encode()).hexdigest() for n,v in m.items()}
format_result={'command':['just','fmt'],'exit_code':fmt.returncode,'stdout':fmt.stdout.decode(),'stderr':fmt.stderr.decode(),'before_sha256':hashes(before),'after_sha256':hashes(after),'source_drift_outside_changed_files':drift,'tests_rerun_after_fmt':False,'a2_propose_byte_equal':True}
(d/'FORMAT_RESULT.json').write_text(json.dumps(format_result,indent=2)+'\n')
def blob(raw):return hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest()
elements=[];patch=[]
for name,parent in [('credit_update.rs','6ff250b552fdd3b2db3d9d2a18b097d590bc0f53'),('lib.rs','896c095cbffd71c459887ce2befcbf7841452afe')]:
 raw=(root/'candidate'/name).read_bytes();full='research/seven_cell_audit_20261220_continuation/rust_cell_head_candidate/'+name
 assert blob(old[name].encode())==parent
 diff=list(difflib.unified_diff(old[name].splitlines(True),raw.decode().splitlines(True),fromfile='a/'+full,tofile='b/'+full))
 elements.append({'path':full,'mode':'100644','type':'blob','sha':blob(raw),'old_git_blob':parent,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'lines':len(raw.decode().splitlines()),'added':sum(x.startswith('+') and not x.startswith('+++') for x in diff),'removed':sum(x.startswith('-') and not x.startswith('---') for x in diff)})
 patch.extend(diff)
(d/'A2_CHANGES.patch').write_text(''.join(patch))
code={}
for path in sorted((root/'temporal').iterdir()):
 if path.is_file():
  raw=path.read_bytes();code[path.name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':blob(raw),'lines':len(raw.decode().splitlines())}
(d/'UNCERTAIN_SEAL_RECORD.json').write_text(json.dumps(data['uncertain'],indent=2)+'\n')
(d/'ISOLATED_SEAL.py').write_text(data['seal_program'])
files={}
for path in sorted(d.rglob('*')):
 if path.is_file():
  raw=path.read_bytes();files[path.relative_to(d).as_posix()]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':blob(raw)}
prov={'schema':'hepta.a4b.stage2a.delivery.v1','contract_commit':'0a2dfd1d422bca5501b059b6b3680118d16cd133','stage1_commit':'af7cf38b8856bb5f28ee0daab0b6cc4aa3efe225','a2_elements':elements,'code_files':code,'test_jobs':data['jobs'],'tests_rerun_after_fmt':False,'source_drift':drift,'a2_propose_byte_equal':True,'external_lock_versions_unchanged':True,'files':files}
(d/'PROVENANCE.json').write_text(json.dumps(prov,indent=2)+'\n')
print(json.dumps({'delivery':str(d),'evidence_files':len(files)+1,'a2_elements':elements,'new_code_lines':sum(v['lines'] for v in code.values()),'code_files':code,'provenance_sha256':hashlib.sha256((d/'PROVENANCE.json').read_bytes()).hexdigest()}))
