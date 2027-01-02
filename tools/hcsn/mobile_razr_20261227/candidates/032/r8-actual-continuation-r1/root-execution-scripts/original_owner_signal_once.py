import os,sys,hashlib,subprocess
from pathlib import Path
R=Path('/home/qq/hepta-razr-d1b5e200-r8-calculator032-management-r1/operator-r1')
assert os.geteuid()==1000 and Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='3109d6b9-26d5-41de-bdd4-cc4d33db41b0'
for n,s,h in [('calculator032_emergency_candidate.py',53615,'3639cf0b7b8cb0d32ba213f7b32d80a29540aa1813e78f4a2c2d7c6d80090e14'),('effective_destroy_gate032.py',5359,'4aefae824da4aa354b389153a921c0e0c94add88b6cd9918a3f96d9a8fab9f39')]:
 p=R/n;assert p.resolve()==p and not p.is_symlink();b=p.read_bytes();assert len(b)==s and hashlib.sha256(b).hexdigest()==h
env={k:v for k,v in os.environ.items()if k not in('PYTHONPATH','LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH')}
r=subprocess.run([sys.executable,'-I','-B',str(R/'calculator032_emergency_candidate.py'),'signal-original-once'],cwd=R,env=env,capture_output=True,timeout=210)
sys.stdout.buffer.write(r.stdout);sys.stderr.buffer.write(r.stderr);sys.exit(r.returncode)
