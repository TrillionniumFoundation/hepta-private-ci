from pathlib import Path
import subprocess,hashlib,os,shutil
os.nice(18)
home=Path.home()
base=home/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'r4'
tree=base/'step181-journal'/'first'
cached=base/'step120-capacity'/'cargo'
where=base/'step207-observation'
env={'PATH':'/usr/local/bin:/usr/bin:/bin','HOME':str(home),'LC_ALL':'C.UTF-8','GIT_OPTIONAL_LOCKS':'0','GIT_NO_LAZY_FETCH':'1','GIT_ALLOW_PROTOCOL':'file','GIT_CONFIG_GLOBAL':'/dev/null','GIT_CONFIG_NOSYSTEM':'1','GIT_TERMINAL_PROMPT':'0'}
def run(*args,cwd=base):return subprocess.check_output(args,cwd=cwd,env=env,timeout=160).decode().strip()
def fs(p):
   v=os.statvfs(p)
   dev=p.stat().st_dev
   key=hashlib.sha256(('TRNM B06 local volume v1 '+str(v.f_fsid)).encode()).hexdigest()
   return run('findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(p)),(os.major(dev),os.minor(dev)),key,shutil.disk_usage(p).free
print('disk',fs(base),flush=True)
print('exists',where.exists())
if tree.is_dir():
 print('branch',run('git','symbolic-ref','--short','HEAD',cwd=tree))
 print('index',hashlib.sha256((tree/'.git/index').read_bytes()).hexdigest())
 for f in ['directory.rs','tests.rs','transport.rs']:
  p=tree/'trillionnium/crates/trnm-data-availability/src/cell/discovery'/f
  print('file',f,hashlib.sha256(p.read_bytes()).hexdigest())
 print('lock',hashlib.sha256((tree/'trillionnium/Cargo.lock').read_bytes()).hexdigest())
 print('sparse',not (tree/'.git/objects/info/alternates').exists())
for n in [cached/'config',cached/'config.toml',cached/'git']:
 print('cache-extra',n.name,n.exists())
for p in (home/'.rustup/toolchains').iterdir():
 if (p/'bin/rustc').exists():print('toolchain',p.name,run(str(p/'bin/rustc'),'-V'))

print('cache',[(p.name,len(list(p.glob('*.crate'))))for p in (cached/'registry/cache').iterdir()if p.is_dir()])
print('tools',shutil.which('ionice'),shutil.which('rustup'))
print('cpu',len(os.sched_getaffinity(0)))
