import pathlib,hashlib,json,base64,subprocess,os,time,datetime,zipfile,sys
root=pathlib.Path('/var/tmp/hepta-rsi-1596-recovery/no-candidate-22e2')
input_path=pathlib.Path('/var/tmp/hepta-rsi-1596-recovery/no-candidate-22e2-source-install.json')
raw=input_path.read_bytes()
if hashlib.sha256(raw).hexdigest()!='889e24354c09be07017517c3496a795d391fc726e8a67347cc0e7e7da1640282': raise RuntimeError('input identity')
payload=json.loads(raw)
if subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()!=payload['base_commit']: raise RuntimeError('base commit')
if subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True): raise RuntimeError('worktree is not pristine')
decoded=[]
for item in payload['files']:
 path=root/item['path'];data=base64.b64decode(item['content_base64'],validate=True)
 if len(data)!=item['bytes'] or hashlib.sha256(data).hexdigest()!=item['sha256']: raise RuntimeError('new source identity')
 if item['base_sha256'] is None:
  if path.exists(): raise RuntimeError('new source already exists')
 elif not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=item['base_sha256']: raise RuntimeError('base source identity')
 decoded.append((path,data))
for path,data in decoded: path.write_bytes(data)
evidence=pathlib.Path('/var/tmp/hepta-rsi-1596-recovery/no-candidate-22e2-evidence/full_tests_v1')
evidence.mkdir(parents=True,exist_ok=False)
env=os.environ.copy();env.update({'PATH':'/home/qian-qi/.cargo/bin:'+env.get('PATH',''),'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_BUILD_JOBS':'2','CARGO_PROFILE_DEV_DEBUG':'0','CARGO_PROFILE_TEST_DEBUG':'0','CARGO_TARGET_DIR':'/var/tmp/hepta-rsi-1596-recovery/production-handoff-4cafa-validation/target'})
command=['just','test','-p','codex-hepta-learning-artifacts','--success-output','immediate']
record={'schema':'hepta.learning-retained.actual-test.v1','base_commit':payload['base_commit'],'host':'rog','cwd':str(root/'codex-rs'),'command':command,'settings':{k:env[k] for k in ['RUSTUP_TOOLCHAIN','CARGO_BUILD_JOBS','CARGO_PROFILE_DEV_DEBUG','CARGO_PROFILE_TEST_DEBUG','CARGO_TARGET_DIR']},'started_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_records':[]}
paths=[i['path'] for i in payload['files']]+['codex-rs/hepta-learning-artifacts/src/learning_iteration_test_support.rs','codex-rs/hepta-learning-artifacts/src/learning_iteration_retained_tests.rs','codex-rs/hepta-learning-artifacts/src/lib.rs']
with zipfile.ZipFile(evidence/'TESTED_SOURCE.zip','w',compression=zipfile.ZIP_DEFLATED) as archive:
 for name in paths:
  data=(root/name).read_bytes();archive.writestr(name,data);record['source_records'].append({'path':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()})
record['rustc']=subprocess.check_output(['rustc','--version'],env=env,text=True).strip();record['just']=subprocess.check_output(['just','--version'],env=env,text=True).strip()
(evidence/'STARTED.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'started':record['started_at_utc'],'source_files':len(paths),'command':command,'evidence':str(evidence)}),flush=True)
start=time.monotonic()
with (evidence/'stdout.txt').open('wb') as stdout,(evidence/'stderr.txt').open('wb') as stderr:
 result=subprocess.run(command,cwd=root/'codex-rs',env=env,stdout=stdout,stderr=stderr)
record.update({'return_code':result.returncode,'elapsed_seconds':time.monotonic()-start,'finished_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
for name in ['stdout.txt','stderr.txt','TESTED_SOURCE.zip']:
 data=(evidence/name).read_bytes();record[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
(evidence/'RESULT.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2),flush=True)
sys.exit(result.returncode)

