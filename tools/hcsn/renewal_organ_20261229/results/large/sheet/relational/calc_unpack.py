"""Extract verified Debian archives to separate private staging roots, no package installation."""
from local_collect import records
from pathlib import Path
import subprocess,hashlib,os
def unpack(root):
    rec=records()
    for k,v in rec.items():
        files=list((root/k).glob('*.deb'))
        assert len(files)==1
        src=files[0];b=src.read_bytes()
        assert len(b)==v['bytes']and hashlib.sha256(b).hexdigest()==v['sha256']
        folder=root/'expanded'/k
        folder.mkdir(mode=0o700,parents=True)
        subprocess.run(['dpkg-deb','--extract',str(src),str(folder)],check=True,timeout=30)
        print(k,len(list(folder.rglob('*'))))
        for t in folder.rglob('*'):
            key=str(t.relative_to(folder))
            if t.is_dir()or not ('registry' in key or '.so' in t.name or '.rdb' in t.name):continue
            print(key,'link'if t.is_symlink()else t.stat().st_size)
