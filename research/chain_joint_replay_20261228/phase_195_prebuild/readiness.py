from pathlib import Path
import json,subprocess,os,shutil,collections,hashlib,time
base=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'
repos=["TrillionniumFoundation/Trillionnium-Chain","TrillionniumFoundation/hepta-private-ci"]
tips=['660e56ddb933c9a30740599d86ea932d07dc6f5e','6f9c1d5adba582098378573a56cee66a112c15ec']
pin=lambda b:hashlib.sha256(b).hexdigest()
def run(*args,cwd=base,timeout=260):
 c=subprocess.run(args,cwd=cwd,capture_output=True,env={**os.environ,'GIT_TERMINAL_PROMPT':'0','GH_PROMPT_DISABLED':'1'},timeout=timeout)
 if c.returncode: print(c.returncode,c.stderr.decode()[-300:]);raise RuntimeError(args[:3])
 return c.stdout.decode()
import platform
from itertools import chain
os.nice(14)
lock='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
out={'at':time.strftime('%FT%TZ',time.gmtime()),'arch':platform.machine(),'base':base.is_dir(),
     'cpu':os.cpu_count(),'free':shutil.disk_usage(base).free,
     'storage':run('findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(base)).strip()}
targets=['cargo','rustc','rustfmt','cargo-clippy','git','cc','pkg-config','ld']
out['tools']={t:bool(shutil.which(t))for t in targets}
crates=['rusqlite-0.41.1','libsqlite3-sys-0.39.1','tempfile-3.27.0']
roots=[('user',Path.home()/'.cargo'),('active',Path(os.environ.get('CARGO_HOME',Path.home()/'.cargo'))),
       ('project',base/'step120-capacity/cargo'),('subproject',base/'r4/step120-capacity/cargo')]
results={}
seen=set()
for label,r in roots:
 if r in seen:continue
 seen.add(r)
 store=r/'registry/cache'
 unpacked=r/'registry/src'
 listed={'present':r.is_dir(),'bin':{k:(r/'bin'/k).is_file()for k in targets[:4]},
      'index_count':sum(p.is_dir()for p in (r/'registry/index').glob('*')),
      'cache_count':sum(p.is_file()for p in store.glob('*/*.crate')),
      'source_count':sum(p.is_file()for p in unpacked.glob('*/*/Cargo.toml'))}
 listed['needed']={n:[any(store.glob('*/'+n+'.crate')),any(unpacked.glob('*/'+n+'/Cargo.toml'))]for n in crates}
 results[label]=listed
out['cargo_homes']=results
toolset=Path(os.environ.get('RUSTUP_HOME',Path.home()/'.rustup'))/'toolchains'
out['installed_rust']={k:sum(f.is_file()for f in toolset.glob('*/bin/'+k))for k in targets[:4]}
out['system_registry']={c:bool(list(Path('/usr/share/cargo/registry').glob(c+'/Cargo.toml'))) for c in crates}
trees=[]
packageDirs=0
gitDirs=0
inspected=0
pruned=0
ignored={'.git','node_modules','venv','.venv','__pycache__','target','artifacts','dist','out','blobs','evidence'}
for p,names,files in os.walk(base,topdown=True,followlinks=False):
 inspected+=1
 path=Path(p)
 gitDirs+=int('.git' in names or '.git' in files)
 if 'Cargo.toml' in files and path.name=='trnm-data-availability': packageDirs+=1
 if 'Cargo.toml' in files and path.name=='trillionnium':
  tree=path.parent
  marker=path/'Cargo.lock'
  src=path/'crates/trnm-data-availability/src/cell/discovery'
  trees.append(dict(git=(tree/'.git').exists(),preflight=(tree/'scripts/project-preflight.sh').is_file(),
      lock=marker.is_file() and marker.stat().st_size<1000000 and pin(marker.read_bytes())==lock,
      owner=(src/'directory.rs').is_file(),tests=(src/'tests.rs').is_file()))
 names[:]=[n for n in names if n not in ignored and not (path/n).is_symlink()]
 if len(path.relative_to(base).parts)>=8:
  pruned+=len(names)
  names[:]=[]
out['project']=dict(searched=inspected,pruned_beyond_depth=pruned,git_dirs=gitDirs,crate_dirs=packageDirs,trees=trees)
print(json.dumps(out,sort_keys=True))