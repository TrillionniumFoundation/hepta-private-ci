from pathlib import Path
import subprocess,os,hashlib,shutil
p=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'step202-client'/'tmp'
v=os.statvfs(p)
dev=p.stat().st_dev
key=hashlib.sha256(('TRNM B06 local volume v1 '+str(v.f_fsid)).encode()).hexdigest()
print('previous-202',subprocess.check_output(['findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(p)]).decode().strip(),os.major(dev),os.minor(dev),key)
