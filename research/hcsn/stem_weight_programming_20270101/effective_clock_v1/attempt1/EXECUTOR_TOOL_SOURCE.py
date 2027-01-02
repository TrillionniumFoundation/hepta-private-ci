import base64,datetime,hashlib,io,json,os,pathlib,subprocess,sys,tarfile,time
root=pathlib.Path('/tmp/rsi_effective_clock_26aed_v1')
expected=json.loads("{\"PROTOCOL.json\":\"d150906453a99201aa8ccdaed1871d188d9709cce8a38221212630599cec2b35\",\"THEORY_ZH.md\":\"40195d95bfc108b09b24b54fa2e09576ec7c1cf15799a227a2e9241c688e29d3\",\"qualify.py\":\"614b9342ab1ca8d295fda9bf2b651f7559091efba22a38e7845e2a81a833e369\",\"SOURCE_LOCK.json\":\"22494522887442abf19218bd00a4b26ed4943ee1d23163645071a9a7d95279cf\"}")
assert not (root/'attempt1').exists()
for name,sha in expected.items():
 assert hashlib.sha256((root/'controls'/name).read_bytes()).hexdigest()==sha,name
command=[sys.executable,'-B',str(root/'controls/qualify.py'),'--source-root',str(root/'source_snapshot'),'--out',str(root/'attempt1')]
env=os.environ.copy()
env.update(PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
start=datetime.datetime.now(datetime.timezone.utc).isoformat()
started=time.time_ns()
(root/'COMMAND.json').write_text(json.dumps({'argv':command,'cwd':str(root),'frozen_commit':'e419e09531cce2d705d3f4b2e0954aa10a66a834','environment':{k:env[k] for k in ['PYTHONDONTWRITEBYTECODE','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS']},'started_utc':start},indent=2)+'\n')
with (root/'stdout.txt').open('xb') as out,(root/'stderr.txt').open('xb') as err:
 result=subprocess.run(command,cwd=root,env=env,stdout=out,stderr=err,check=False)
execution={'started_utc':start,'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'exit_code':result.returncode,'elapsed_ns':time.time_ns()-started,'attempt':1}
(root/'EXECUTION.json').write_text(json.dumps(execution,indent=2)+'\n')
paths=sorted(p for p in root.rglob('*') if p.is_file())
inventory=[]
for p in paths:
 raw=p.read_bytes()
 inventory.append({'path':p.relative_to(root).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()})
(root/'ARTIFACTS.json').write_text(json.dumps(inventory,indent=2)+'\n')
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w:xz') as archive:
 for p in sorted(p for p in root.rglob('*') if p.is_file()):
  archive.add(p,arcname=p.relative_to(root).as_posix(),recursive=False)
raw=stream.getvalue()
path=pathlib.Path('/tmp/rsi_effective_clock_attempt1_26aed.tar.xz')
path.write_bytes(raw)
payload={'execution':execution,'result':json.loads((root/'attempt1/RESULT.json').read_text()) if (root/'attempt1/RESULT.json').exists() else None,'members':len(inventory)+1,'archive':{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()},'archive_base64':base64.b64encode(raw).decode(),'inventory':inventory,'stdout':(root/'stdout.txt').read_text(),'stderr':(root/'stderr.txt').read_text()}
print(json.dumps(payload,ensure_ascii=False))
