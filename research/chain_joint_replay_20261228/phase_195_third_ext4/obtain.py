"""Read the one public Git object into an isolated dev workspace. No saved user configuration."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import time

base=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'
w=base/'step191a-journal'
s=w/'first'
url='https://github.com/TrillionniumFoundation/Trillionnium-Chain.git'
ref='feature/chain-cell-transition-evidence-20261227-ce49'
expected='db73cd192f57f1ed6e9f98d14e9fa1b15deb5087'
parent='bfe65a15dbffd956c818c689b3d6ba99cdd0276f'
lock='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
os.nice(10)
os.umask(0o077)
assert shutil.disk_usage(base).free>16*1024**3
w.mkdir(mode=0o700)
home=w/'git-local'
home.mkdir(mode=0o700)
tmp=w/'tmp'
tmp.mkdir(mode=0o700)
s.mkdir(mode=0o700)
env=dict(PATH='/usr/bin:/bin',HOME=str(home),TMPDIR=str(tmp),LANG='C',LC_ALL='C',GIT_CONFIG_NOSYSTEM='1',
         GIT_CONFIG_GLOBAL='/dev/null',GIT_TERMINAL_PROMPT='0',GIT_ASKPASS='/bin/false',GIT_ALLOW_PROTOCOL='https')
def git(*args,timeout=750):
    c=subprocess.run(['git','-c','credential.helper=','-c','credential.interactive=false','-c','http.version=HTTP/1.1',
                      '-c','core.hooksPath=/dev/null',*args],cwd=s,env=env,capture_output=True,timeout=timeout)
    print('step',args[0],c.returncode,len(c.stdout),time.strftime('%FT%TZ',time.gmtime()),flush=True)
    if c.returncode:
        print(c.stderr.decode(errors='replace')[-700:],flush=True)
        raise RuntimeError(args[0])
    return c.stdout.decode().strip()
fs=subprocess.check_output(['findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(tmp)],env=env,text=True).strip()
dev=tmp.stat().st_dev
assert fs==f'ext4 {os.major(dev)}:{os.minor(dev)}'
print('storage',fs,shutil.disk_usage(w).free,flush=True)
git('init','--quiet','-b',ref)
git('remote','add','origin',url)
git('config','remote.origin.promisor','true')
git('config','remote.origin.partialclonefilter','blob:none')
git('fetch','--no-tags','--no-recurse-submodules','--filter=blob:none','--depth=1','origin',expected)
assert git('rev-parse','FETCH_HEAD')==expected
assert git('rev-parse',expected+'^{tree}')==parent
print('parent',expected,parent,flush=True)
git('sparse-checkout','set','--no-cone','/*','!/evidence/')
git('checkout','-q','-B',ref,expected,timeout=1200)
env.update(GIT_ALLOW_PROTOCOL='file',GIT_NO_LAZY_FETCH='1')
assert git('rev-parse','HEAD')==expected
assert git('write-tree','--missing-ok')==parent
assert hashlib.sha256((s/'trillionnium/Cargo.lock').read_bytes()).hexdigest()==lock
assert not (s/'evidence').exists()
n=git('ls-files','-s','-z').split('\0')[:-1]
assert len(n)==41916 and sum(l.split('\t',1)[1].startswith('evidence/')for l in n)==36222
assert not git('status','--porcelain')
print('checked',expected,parent,lock,len(n),'sparse',flush=True)
