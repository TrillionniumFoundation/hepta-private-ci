from pathlib import Path
import hashlib,json,os,sys
ROOT=Path('/home/alex/work/wsp-r22-msp-bw01-core-ef7f2d66edc9-v1/evaluation')
body=sys.stdin.buffer.read()
if hashlib.sha256(body).hexdigest()!='4b3131d1311ad88d29d52762d3effa1cbaeee5aec2287186258895ad6472919b':raise RuntimeError('payload identity')
files=json.loads(body)['files']
lock_bytes=files['SOURCE_LOCK.json'].encode()
if hashlib.sha256(lock_bytes).hexdigest()!='88c38b4ca8fcd43e1f9c088338c99e6726c7e878a66678734173a38434b927b3':raise RuntimeError('lock identity')
lock=json.loads(lock_bytes)
if set(files)!=set(lock['files'])|{'SOURCE_LOCK.json'}:raise RuntimeError('file set')
for name,meta in lock['files'].items():
 p=Path(name);b=files[name].encode()
 if p.is_absolute() or '..' in p.parts or len(b)!=meta['bytes'] or hashlib.sha256(b).hexdigest()!=meta['sha256']:raise RuntimeError('payload file '+name)
ROOT.mkdir(mode=0o700)
for name,value in files.items():
 with (ROOT/name).open('xb') as f:f.write(value.encode());f.flush();os.fsync(f.fileno())
 (ROOT/name).chmod(0o444)
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({'status':'SOURCE_PREPARED_NO_MODEL_EXECUTION','root':str(ROOT),'files':len(files),'lock_sha256':hashlib.sha256(lock_bytes).hexdigest(),'payload_sha256':hashlib.sha256(body).hexdigest()},sort_keys=True),flush=True)
