from pathlib import Path
import hashlib,os,stat,sys
p=Path('/home/qq/hepta-razr-d1b5e200-controller032-cleanup-d67-r1/source-r3/cleanup_control032.py')
a=p.lstat();data=p.read_bytes();z=p.lstat()
assert p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1
assert all(getattr(a,k)==getattr(z,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
assert len(data)==25935 and hashlib.sha256(data).hexdigest()=='7de4d583bd94d2bd70aa466d2eee1998e0e0eb32aa1992713ca4780f75f7d211'
sys.dont_write_bytecode=True
sys.argv=[str(p),'create-cleanup-ui-once']
exec(compile(data,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
