import pathlib,json,hashlib,gzip,difflib,subprocess,os,sys,shutil,tarfile,io,re
root=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-durable');data=json.loads(sys.stdin.read())
labels=['durable_round1','durable_round2','cold_round1']
for label,code in zip(labels,[101,0,0]):
 r=json.loads((root/'evidence'/label/'TEST_RESULT.json').read_text());assert r['exit_code']==code and not r['source_changes']
assert '6 passed; 0 failed' in (root/'evidence/durable_round2/TEST_STDOUT.txt').read_text()
assert '1 passed; 0 failed' in (root/'evidence/cold_round1/TEST_STDOUT.txt').read_text()
cold=json.loads((root/'evidence/cold_round1/TEST_RESULT.json').read_text());assert cold['retained_input_files']==404 and not cold['retained_input_changes']
manifest=json.loads((root/'SOURCE_MANIFEST.json').read_text())
for name,pin in manifest['files'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==pin['sha256'],name
names=list(data['changed']);before={n:(root/'temporal'/n).read_text() for n in names}
env=os.environ.copy();env['PATH']='/home/qian-qi/.cargo/bin:'+env.get('PATH','')
fmt=subprocess.run(['/home/qian-qi/.cargo/bin/just','fmt'],cwd=root,env=env,capture_output=True)
assert fmt.returncode==0,fmt.stderr.decode()
after={n:(root/'temporal'/n).read_text() for n in names}
drift=[n for n,pin in manifest['files'].items() if n not in ['temporal/'+x for x in names] and hashlib.sha256((root/n).read_bytes()).hexdigest()!=pin['sha256']]
assert not drift,drift
d=root/'delivery_stage3';d.mkdir(exist_ok=False)
for label in labels:
 out=d/'evidence'/label;out.mkdir(parents=True)
 for name in ['TEST_RESULT.json','TEST_STDOUT.txt','TEST_STDERR.txt']:shutil.copyfile(root/'evidence'/label/name,out/name)
 for name in ['SOURCE_MANIFEST.json','RETAINED_MANIFEST.json','INPUT_RETAINED_MANIFEST.json']:
  p=root/'evidence'/label/name
  if p.exists():(out/(name+'.gz')).write_bytes(gzip.compress(p.read_bytes(),mtime=0))
for name in ['SOURCE_MANIFEST.json','PARENT_SOURCES.json','PREPARE_INPUTS.json','REVISION2_INPUTS.json','REVISION3_INPUTS.json']:
 (d/(name+'.gz')).write_bytes(gzip.compress((root/name).read_bytes(),mtime=0))
(d/'PREFORMAT_SOURCES.json.gz').write_bytes(gzip.compress((json.dumps(before,indent=2)+'\n').encode(),mtime=0))
shutil.copyfile(root/'REVISION2_DIFF.patch',d/'REVISION2_DIFF.patch')
for name in ['Cargo.lock','justfile']:shutil.copyfile(root/name,d/name)
shutil.copyfile(root/'Cargo.toml',d/'Workspace.toml')
for key,name in [('readme','README_ZH.md'),('prepare','PREPARE_WORKSPACE.py'),('runner','RUN_SCOPED.py'),('cold_runner','RUN_COLD.py'),('checker','VERIFY_RETAINED.py'),('fix','APPLY_BUDGET_FIX.py'),('cold_prepare','ADD_COLD_PROBE.py')]:
 (d/name).write_text(data[key])
(d/'FINALIZE.py').write_text(data['finalizer'])
h=lambda m:{n:hashlib.sha256(v.encode()).hexdigest() for n,v in m.items()}
(d/'FORMAT_RESULT.json').write_text(json.dumps({'command':['just','fmt'],'exit_code':fmt.returncode,'stdout':fmt.stdout.decode(),'stderr':fmt.stderr.decode(),'before_sha256':h(before),'after_sha256':h(after),'source_drift':drift,'tests_rerun_after_fmt':False},indent=2)+'\n')
retained=root/'evidence/durable_round2/retained';retained_bytes=(root/'evidence/durable_round2/RETAINED_MANIFEST.json').read_bytes();retained_manifest=json.loads(retained_bytes)['files']
assert len(retained_manifest)==404
(d/'RETAINED_MANIFEST.json.gz').write_bytes(gzip.compress(retained_bytes,mtime=0))
with (d/'RETAINED_BYTES.tar.gz').open('xb') as raw_archive:
 with gzip.GzipFile(fileobj=raw_archive,mode='wb',mtime=0,filename='') as compressed:
  with tarfile.open(fileobj=compressed,mode='w|') as archive:
   for name,pin in sorted(retained_manifest.items()):
    path=retained/name;assert path.is_file() and not path.is_symlink()
    raw=path.read_bytes();assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
    item=tarfile.TarInfo(name);item.size=len(raw);item.mode=0o644;item.mtime=0;archive.addfile(item,io.BytesIO(raw))
for name,pin in retained_manifest.items():assert hashlib.sha256((retained/name).read_bytes()).hexdigest()==pin['sha256'],name
checked=subprocess.run(['/usr/bin/python3',str(d/'VERIFY_RETAINED.py'),str(d)],capture_output=True)
assert checked.returncode==0,checked.stderr.decode()
(d/'ARCHIVE_CHECK.json').write_text(checked.stdout.decode())
summary={}
for case in sorted(p for p in retained.iterdir() if p.is_dir()):
 summary[case.name]={p.parent.name:json.loads(p.read_text()) for p in sorted(case.glob('*/ARCHIVE.json'))}
(d/'CASE_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
def blob(raw):return hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest()
parent=json.loads((root/'PARENT_SOURCES.json').read_text());elements=[];patch=[]
for name in names:
 old=parent.get(name,'');raw=after[name].encode()
 diff=list(difflib.unified_diff(old.splitlines(True),after[name].splitlines(True),fromfile='a/temporal/'+name,tofile='b/temporal/'+name))
 assert len(after[name].splitlines())<=500,(name,len(after[name].splitlines()))
 elements.append({'path':name,'mode':'100644','type':'blob','sha':blob(raw),'old_git_blob':blob(old.encode()) if name in parent else None,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'lines':len(after[name].splitlines()),'added':sum(x.startswith('+') and not x.startswith('+++') for x in diff),'removed':sum(x.startswith('-') and not x.startswith('---') for x in diff)})
 patch+=diff
(d/'CHANGES.patch').write_text(''.join(patch))
lib=after['lib.rs'];variants={}
for name,remove in [('LIB_CORE_ONLY.rs',['training_authority_fixture','training_fixture','training_tests','training_cold_tests']),('LIB_WITH_FIXTURES.rs',['training_tests','training_cold_tests'])]:
 text=lib
 for module in remove:
  text,n=re.subn(r'#\[cfg\(test\)\]\nmod '+module+r';\n','',text);assert n==1,module
 (d/name).write_text(text)
 variants[name]={'git_blob':blob(text.encode()),'sha256':hashlib.sha256(text.encode()).hexdigest(),'lines':len(text.splitlines())}
final_files={}
for name in manifest['files']:
 raw=(root/name).read_bytes();final_files[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
(d/'FINAL_SOURCE_MANIFEST.json.gz').write_bytes(gzip.compress((json.dumps({'schema':'hepta.a4b.final-formatted-sources.v1','files':final_files,'tested_as_this_whole_snapshot':False},indent=2)+'\n').encode(),mtime=0))
versions={}
for exe,args in [('rustc',['--version','--verbose']),('cargo',['--version']),('just',['--version'])]:
 versions[exe]=subprocess.check_output(['/home/qian-qi/.cargo/bin/'+exe]+args,env=env,text=True)
(d/'TOOLCHAIN.json').write_text(json.dumps(versions,indent=2)+'\n')
files={}
for path in sorted(d.rglob('*')):
 if path.is_file():
  raw=path.read_bytes();files[path.relative_to(d).as_posix()]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':blob(raw)}
prov={'schema':'hepta.a4b.durable.delivery.v1','contract_commit':'0a2dfd1d422bca5501b059b6b3680118d16cd133','parent_commit':'946da28489353c42f9a648b421bcff27042aa51d','parent_temporal_tree':'969fdc90ae471bc683dc6da51662e40b03c24e30','code_elements':elements,'lib_variants':variants,'test_jobs':{'durable_round1':'1a296b1febf-d253-216e','durable_round2':'1a296b44e54-d253-219b','cold_round1':'1a296b8c446-d253-21e4'},'tests_rerun_after_fmt':False,'source_drift':drift,'retained_files':404,'retained_input_changes':[],'files':files}
(d/'PROVENANCE.json').write_text(json.dumps(prov,indent=2)+'\n')
print(json.dumps({'delivery':str(d),'evidence_files':len(files)+1,'elements':elements,'variants':variants,'handwritten_code_diff':sum(x['added']+x['removed'] for x in elements),'provenance_sha256':hashlib.sha256((d/'PROVENANCE.json').read_bytes()).hexdigest(),'retained_archive_bytes':(d/'RETAINED_BYTES.tar.gz').stat().st_size}))
