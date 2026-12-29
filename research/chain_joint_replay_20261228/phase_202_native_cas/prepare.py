"""Fixed #202 instance from public #176. No external fetch."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import time

base=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'
origin=base/'step191a-journal'/'first'
w=base/'step202-client'
s=w/'source'
tmp=w/'tmp'
t=s/'trillionnium/crates/trnm-data-availability/tests'
device='ai395'
label='client'
os.nice(10)
os.umask(0o077)
pin=lambda b:hashlib.sha256(b).hexdigest()
def run(*args,cwd=base,timeout=260):
 proc=subprocess.run(args,cwd=cwd,capture_output=True,timeout=timeout)
 if proc.returncode:
  print(proc.stderr.decode(errors='replace')[-500:],flush=True)
  raise RuntimeError(args[:2])
 return proc.stdout.decode()

def placement():
 dev=tmp.stat().st_dev
 fs=run('findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(tmp)).strip()
 assert fs==f'ext4 {os.major(dev)}:{os.minor(dev)}'
 print('tmp-filesystem',fs,shutil.disk_usage(w).free,flush=True)
 return fs
w.mkdir(mode=0o700)
tmp.mkdir(mode=0o700)
storage=placement()
assert shutil.disk_usage(w).free>16*1024**3
assert not (w/'artifacts').exists() and not (w/'attempts.jsonl').exists()
toolset=Path(os.environ.get('RUSTUP_HOME',Path.home()/'.rustup'))/'toolchains'
choices=[p for p in toolset.iterdir()if all((p/'bin'/k).is_file()for k in ['cargo','rustc','rustfmt','cargo-clippy'])
         and run(str(p/'bin'/'rustc'),'-V').startswith('rustc 1.95.0 ')]
assert len(choices)==1
tools=choices[0]
home=Path.home()
os.environ.clear()
os.environ.update(HOME=str(home),PATH=str(tools/'bin')+':'+str(home/'.cargo/bin')+':/usr/local/bin:/usr/bin:/bin',
 LANG='C.UTF-8',LC_ALL='C.UTF-8',PYTHONDONTWRITEBYTECODE='1',RUSTUP_OFFLINE='1',CARGO_HOME=str(home/'.cargo'),
 RUSTUP_TOOLCHAIN=tools.name,GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0',
 CARGO_TARGET_DIR=str(w/'artifacts'),CARGO_NET_OFFLINE='true',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file',
 GIT_OPTIONAL_LOCKS='0',CARGO_TERM_COLOR='never',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',
 CARGO_PROFILE_TEST_DEBUG='0',CARGO_BUILD_JOBS='1',TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp))
assert origin.is_dir() and (origin/'.git').is_dir() and not (origin/'.git/objects/info/alternates').exists()
assert run('git','write-tree','--missing-ok',cwd=origin).strip()=='1ce7a71f52cb8c0de194a5fa8e92a5875d2df254'
run('cp','--reflink=auto','-a',str(origin),str(s))
assert not (origin/'.git/index').samefile(s/'.git/index')
path='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
run('git','restore','--source=HEAD','--staged','--worktree','--',path+'directory.rs',path+'tests.rs',cwd=s)
for k in ['rustc','cargo','rustfmt','cargo-clippy']:
 v=run(k,'-V',cwd=s).strip()
 if k in ('rustc','cargo'):assert v.split()[1]=='1.95.0'
 print('tool',v,flush=True)
def git(*args):return run('git',*args,cwd=s).strip()
def identity():
 tree=git('write-tree','--missing-ok')
 present=missing=0
 for line in run('git','ls-files','-s','-z',cwd=s).split('\0')[:-1]:
  idx,name=line.split('\t',1)
  mode,h,slot=idx.split()
  p=s/name
  assert slot=='0'
  if not p.exists() and not p.is_symlink():
   assert name.startswith('evidence/'),name
   missing+=1;continue
  b=os.fsencode(os.readlink(p))if p.is_symlink()else p.read_bytes()
  assert ('120000' if p.is_symlink() else '100755' if p.stat().st_mode&0o111 else '100644')==mode,name
  assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==h,name
  present+=1
 print('tree',tree,present,missing,flush=True)
 assert present==5694 and missing==36222
 return tree


def lock():assert pin((s/'trillionnium/Cargo.lock').read_bytes())=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
def execute(label,cmd):
 logfile=w/(label+'.log')
 print('begin',label,time.strftime('%FT%TZ',time.gmtime()),flush=True)
 with logfile.open('xb')as fd:v=subprocess.run(cmd,cwd=s,stdout=fd,stderr=subprocess.STDOUT,timeout=4800)
 b=logfile.read_bytes()
 with (w/'calls.jsonl').open('a') as f:f.write(json.dumps(dict(cmd=cmd,log=logfile.name,size=len(b),sha256=pin(b),rc=v.returncode))+'\n')
 print(label,v.returncode,len(b),pin(b),b.decode(errors='replace')[-(900 if v.returncode else 280):],time.strftime('%FT%TZ',time.gmtime()),flush=True)
 assert v.returncode==0
assert git('rev-parse','HEAD')=='db73cd192f57f1ed6e9f98d14e9fa1b15deb5087'
assert git('symbolic-ref','--short','HEAD')=='feature/chain-cell-transition-evidence-20261227-ce49'
lock()
print('lock',pin((s/'trillionnium/Cargo.lock').read_bytes()),flush=True)
assert identity()=='bfe65a15dbffd956c818c689b3d6ba99cdd0276f'
execute(label+'-dev',['bash','scripts/project-preflight.sh','--dev'])
name='trillionnium/crates/trnm-data-availability/src/cell/discovery/directory.rs'
file=s/name
assert not file.is_symlink() and git('hash-object',name)=='f26775106504ce1eab9d8170e2d72f895eac3dd1'

print('relevant',git('grep','-n','-F','.records(','--','trillionnium/crates/trnm-data-availability/src/cell/discovery/'),flush=True)
docs=list(s.rglob('CELL_PROVIDER_DISCOVERY_DEV_V1.md'))
for p in docs:
 print('dev-doc',p.relative_to(s),pin(p.read_bytes()))
for p in [path+'directory.rs',path+'transport.rs',path+'directory_deadline_tests.rs']:
 print(p,pin((s/p).read_bytes()))
print('preserved',run('git','write-tree','--missing-ok',cwd=origin),flush=True)
