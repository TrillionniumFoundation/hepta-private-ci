"""Resolve packages without a system install. Use an independent empty private directory."""
import subprocess,hashlib,os
from pathlib import Path
from local_collect import records
def download(base):
    rec=records()
    for key,meta in rec.items():
        version='4:26.2.6.3-0ubuntu0.26.04.2'if key.startswith('libreoffice')else '0.4.14-2build2'
        files=base/key
        if files.exists():
            assert len(list(files.iterdir()))<=1
        else:
            files.mkdir(mode=0o700)
            q=subprocess.run(['apt-get','-o','Acquire::Retries=0','-o','Acquire::http::Timeout=12',
                'download',key+'='+version],cwd=files,text=True,capture_output=True,timeout=60)
            print(key,q.returncode,[e for e in ['404','403','unreachable','Permission denied','timed out','Unable','not found']if e.casefold()in (q.stdout+q.stderr).casefold()])
        paths=list(files.glob('*.deb'))
        if len(paths)!=1:continue
        b=paths[0].read_bytes()
        assert len(b)==meta['bytes']and hashlib.sha256(b).hexdigest()==meta['sha256']
        print(key,'authenticated',len(b),flush=True)
