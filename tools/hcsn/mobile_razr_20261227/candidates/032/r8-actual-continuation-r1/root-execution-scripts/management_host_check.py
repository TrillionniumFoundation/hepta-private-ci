import sys,os,json,hashlib,subprocess
from pathlib import Path
v=json.load(sys.stdin);P=Path('/home/qq/hepta-razr-d1b5e200-r8-calculator032-management-r1');R=P/'operator-r1'
assert os.geteuid()==1000 and Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='3109d6b9-26d5-41de-bdd4-cc4d33db41b0'
assert not P.exists();P.mkdir(mode=0o700);R.mkdir(mode=0o700)
for x in v:
 b=x['text'].encode();assert len(b)==x['bytes'] and hashlib.sha256(b).hexdigest()==x['sha256']
 assert x['name']in('calculator032_emergency_candidate.py','effective_destroy_gate032.py')
 with (R/x['name']).open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
a=[sys.executable,'-I','-B',str(R/'calculator032_emergency_candidate.py'),'check-evidence']
r=subprocess.run(a,cwd=R,capture_output=True,timeout=100,env={k:x for k,x in os.environ.items()if k not in('PYTHONPATH','LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH')})
for name,b in [('host-check.stdout',r.stdout),('host-check.stderr',r.stderr)]:
 with (P/name).open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
result={'argv':a,'returncode':r.returncode,'stdout':r.stdout.decode(),'stderr':r.stderr.decode(),'phone_calls':0}
with (P/'HOST-CHECK.json').open('x')as f:json.dump(result,f,indent=2);f.flush();os.fsync(f.fileno())
print(json.dumps(result));sys.exit(r.returncode)
