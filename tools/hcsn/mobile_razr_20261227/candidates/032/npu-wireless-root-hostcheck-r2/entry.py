import os,stat,hashlib,runpy,sys
from pathlib import Path
p=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/instrumentation-owner-operator032-wireless-r1/operator_entry.py')
a=p.lstat();raw=p.read_bytes();b=p.lstat()
assert p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1
assert all(getattr(a,k)==getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
assert len(raw)==2618 and hashlib.sha256(raw).hexdigest()=='0ba03060a50ba12d46e1d6e9fa6e90ee830d575d6ac7942ef566b0a0645a85c9'
sys.dont_write_bytecode=True
sys.argv=[str(p),'--manifest-sha256','2e2fd041820b41348fc80802d707eb8217d548b8782552338a50e2f3b16fa7e5','install','--','--input','/home/qq/hepta-razr-d1b5e200-npu-groups-r1/OWNER-OPERATOR032-WIRELESS.INSTALL.private.json','--input-sha256','efa75bbfe95bf5c9c2a8ae2c6f82587a69151f3fa869c6eeb2e60942dfd16f87','--name','test-v3-install032-root-host-check-r2','--check-host']
exec(compile(raw,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
