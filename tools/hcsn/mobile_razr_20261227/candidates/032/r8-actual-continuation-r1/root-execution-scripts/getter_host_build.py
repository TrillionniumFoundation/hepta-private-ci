import json,sys,os,hashlib,subprocess,stat
from pathlib import Path
v=json.load(sys.stdin);r=Path('/home/qq/hepta-razr-d1b5e200-r8-vd1059-getter-r1')
assert os.geteuid()==1000 and Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='3109d6b9-26d5-41de-bdd4-cc4d33db41b0'
for t in v['tools']:
 p=Path(t['path']);s=p.lstat();b=p.read_bytes();assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and len(b)==t['size'] and hashlib.sha256(b).hexdigest()==t['sha256']
assert {x['path'] for x in v['files']}=={'build_getter.py','source/Vd1059Contract.java','source/Vd1059RemoveModeRead.java','tests/Vd1059ContractTest.java'} and len(v['files'])==4
r.mkdir(mode=0o700,exist_ok=False)
for d in ['source','tests']:(r/d).mkdir(mode=0o700)
for x in v['files']:
 b=x['text'].encode();assert len(b)==x['bytes'] and hashlib.sha256(b).hexdigest()==x['sha256']
 with (r/x['path']).open('xb') as f:f.write(b)
with (r/'SOURCE-INPUTS.json').open('x') as f:json.dump(v,f,sort_keys=True,indent=2)
env=dict(os.environ)
for k in ['JAVA_TOOL_OPTIONS','JDK_JAVA_OPTIONS','_JAVA_OPTIONS','CLASSPATH']:env.pop(k,None)
x=subprocess.run(v['argv'],cwd=r,env=env,timeout=240)
sys.exit(x.returncode)
