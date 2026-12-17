from pathlib import Path
import hashlib,json,os,sys
ROOT=Path('/home/alex/work/wsp-r22-msp-bw01-core-ef7f2d66edc9-v1/generation')
body=sys.stdin.buffer.read()
if hashlib.sha256(body).hexdigest()!='86f019e3a8cfe9882b9f80b075e60aeff90ce9971f553f895e09c31949878d15':raise RuntimeError('payload identity')
files=json.loads(body)['files']
lock_bytes=files['SOURCE_LOCK.json'].encode()
if hashlib.sha256(lock_bytes).hexdigest()!='b5c5df4cbd9c3769d2875509fa1d0729f761b3c5eb401c3949398276cd5daed7':raise RuntimeError('lock identity')
lock=json.loads(lock_bytes)
if set(files)!=set(lock['files'])|{'SOURCE_LOCK.json'}:raise RuntimeError('file set')
for name,meta in lock['files'].items():
 p=Path(name);b=files[name].encode()
 if p.is_absolute() or '..' in p.parts or len(b)!=meta['bytes'] or hashlib.sha256(b).hexdigest()!=meta['sha256']:raise RuntimeError('payload file '+name)
ROOT.mkdir(mode=0o700)
(ROOT/'vendor').mkdir(mode=0o700)
for name,value in files.items():
 with (ROOT/name).open('xb') as f:f.write(value.encode());f.flush();os.fsync(f.fileno())
 (ROOT/name).chmod(0o444)
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({'status':'SOURCE_PREPARED_NO_MODEL_EXECUTION','root':str(ROOT),'files':len(files),'lock_sha256':hashlib.sha256(lock_bytes).hexdigest(),'payload_sha256':hashlib.sha256(body).hexdigest()},sort_keys=True),flush=True)
