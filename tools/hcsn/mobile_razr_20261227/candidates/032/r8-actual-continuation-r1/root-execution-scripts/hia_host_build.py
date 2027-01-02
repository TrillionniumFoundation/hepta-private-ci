import json,sys,os,hashlib,subprocess
from pathlib import Path
v=json.load(sys.stdin);S=Path(v['source']);O=Path(v['output']);J=Path(v['java'])
assert os.geteuid()==1000 and Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='3109d6b9-26d5-41de-bdd4-cc4d33db41b0'
for p,n,h in v['tool_pins']:
 b=Path(p).read_bytes();assert len(b)==n and hashlib.sha256(b).hexdigest()==h
assert not S.exists() and not O.exists()
S.mkdir(mode=0o700)
for e in v['files']:
 p=Path(e['path']);b=e['text'].encode()
 assert not p.is_absolute() and '..'not in p.parts and len(b)==e['size']
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==e['sha']
 q=S/p;q.parent.mkdir(parents=True,exist_ok=True)
 with q.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
assert hashlib.sha256((S/'SOURCE-MANIFEST.json').read_bytes()).hexdigest()==v['manifest']
env=dict(os.environ)
for k in ['JAVA_TOOL_OPTIONS','JDK_JAVA_OPTIONS','_JAVA_OPTIONS','CLASSPATH','PYTHONPATH','LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH']:env.pop(k,None)
env['PYTHONDONTWRITEBYTECODE']='1'
r=subprocess.run(v['argv'],cwd='/home/qq',env=env,capture_output=True,timeout=240)
print(r.stdout.decode());print(r.stderr.decode(),file=sys.stderr);sys.exit(r.returncode)
