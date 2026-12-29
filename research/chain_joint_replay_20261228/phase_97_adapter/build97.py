
from pathlib import Path
import hashlib,json,os,sys,stat,subprocess,time,re
base=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'r4'
prev=base/'step83'/'exchange'
runs=prev/'runs'
out=Path(__file__).resolve().parent
if out.parent!=base/'step97': raise ValueError('private sibling required')
chain=base/'step49'/'chain'/'public85'
src=out/'src878'
commit='878b8f9bbdd03b642ff9745283126232fa83210e'
tree='e8c27b7b1dc739044b3caece4ee346994e826513'
os.umask(0o077)
def ok(x,m):
 if not x: raise ValueError(m)
ok(not out.parent.is_symlink() and not out.is_symlink(),'own path')
out.mkdir(mode=0o700,parents=True,exist_ok=True)
def write(p,b):
 with os.fdopen(os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as f:
  f.write(b)
  f.flush()
  os.fsync(f.fileno())
 ok(p.read_bytes()==b and stat.S_IMODE(p.stat().st_mode)==0o600,'save')
 print(p.name,len(b),hashlib.sha256(b).hexdigest(),flush=True)
os.environ.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0',GIT_ALLOW_PROTOCOL='file',GIT_NO_REPLACE_OBJECTS='1',CARGO_NET_OFFLINE='true',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',CARGO_PROFILE_TEST_DEBUG='0',CARGO_BUILD_JOBS='3',CARGO_TARGET_DIR=str(out/'build'),PYTHONDONTWRITEBYTECODE='1')
os.environ['PATH']=str(Path.home()/'.cargo'/'bin')+':/usr/bin:/bin'
def run(cmd,cwd=src,t=60):
 x=subprocess.run(cmd,cwd=cwd,capture_output=True,timeout=t)
 if x.returncode:
  print(cmd[0],x.returncode,re.sub(r'/[^ ]*','<path>',x.stderr.decode()[-300:]),flush=True)
  raise ValueError('command')
 return x.stdout
def git(*args,cwd=src):return run(['git',*args],cwd).strip().decode()

callers=base/'step79dispatch'

ok(git('rev-parse','HEAD',cwd=chain)==commit and git('rev-parse',commit+'^{tree}',cwd=chain)==tree,'chain')
origin=git('remote','get-url','origin',cwd=chain)
ok(origin in ('https://github.com/TrillionniumFoundation/Trillionnium-Chain','https://github.com/TrillionniumFoundation/Trillionnium-Chain.git','git@github.com:TrillionniumFoundation/Trillionnium-Chain.git'),'origin')
ok(not any((out/n).exists() for n in ['src878','build','open97','built.json','cargo','compiler-tmp']),'fresh')
ok(hashlib.sha256((out/'open97.rs').read_bytes()).hexdigest()=='27bfdb060dda1cb08fd591d61fabcb4936066e5abf42b17e6c5f7cb1dded6bb8','helper source')
ok((out/'manifest.sha256').read_bytes()==b'5c1cff9c48852a7f42d7e69a7dc7545f3d31579b4486a53d208a7cca184a1308','manifest input')

mirror=chain
ok(git('rev-parse',commit+'^{tree}',cwd=mirror)==tree,'mirror')
git('init','--quiet','--initial-branch','feature/chain-ordinary-locked-exchange-ce49',str(src),cwd=out)
odb=Path(git('rev-parse','--absolute-git-dir',cwd=mirror))/'objects'
ok(odb.is_dir(),'objects')
(src/'.git'/'objects'/'info'/'alternates').write_text(str(odb)+'\n')
(src/'.git'/'shallow').write_text(commit+'\n')
git('remote','add','origin',origin)
git('update-ref','HEAD',commit)
git('read-tree','--reset','-u','HEAD')
ok(git('rev-parse','HEAD')==commit and git('rev-parse','HEAD^{tree}')==tree and not git('status','--porcelain=v1'),'clean tree')
pf0=run(['bash','scripts/project-preflight.sh'])
print('original preflight',json.loads(pf0)['result'],flush=True)
ok(json.loads(pf0)['result']=='PASS','official preflight')
import tomllib,shutil
ch=out/'cargo'
cache=prev/'cargo'/'registry'
name='index.crates.io-1949cf8c6b5b557f'
i=ch/'registry'/'index'/name
d=ch/'registry'/'cache'/name
i.mkdir(mode=0o700,parents=True)
d.mkdir(mode=0o700,parents=True)
lock=tomllib.loads((src/'trillionnium'/'Cargo.lock').read_text())
packages=[p for p in lock['package'] if 'checksum' in p]
ok(len(packages)==162,'inventory')
shutil.copyfile(cache/'index'/name/'config.json',i/'config.json')
for pkg in packages:
 k=pkg['name']
 f=k+'-'+pkg['version']+'.crate'
 b=(cache/'cache'/name/f).read_bytes()
 ok(hashlib.sha256(b).hexdigest()==pkg['checksum'],'crate')
 (d/f).write_bytes(b)
 rel=(str(len(k)) if len(k)<3 else "3/"+k[0] if len(k)==3 else k[:2]+'/'+k[2:4])+'/'+k
 dest=i/'.cache'/rel
 dest.parent.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(cache/'index'/name/'.cache'/rel,dest)
print('copied pinned crates',len(packages),flush=True)

tmp=out/'compiler-tmp'
tmp.mkdir(mode=0o700)
os.environ['TMPDIR']=str(tmp)
os.environ['CARGO_HOME']=str(out/'cargo')
print('clean',commit,tree,flush=True)
ok(hashlib.sha256((src/'trillionnium'/'Cargo.lock').read_bytes()).hexdigest()=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e','Cargo lock')
pf=run(['bash','scripts/project-preflight.sh'])
print('preflight',hashlib.sha256(pf).hexdigest(),flush=True)
tool=run(['cargo','--version']).strip().decode()
print(tool,flush=True)
ok(tool.startswith('cargo 1.95.0 '), 'tool version')
args=['cargo','build','--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-pon-node','--features','pq-native-openssl','--bin','trnm-pon-node','--message-format=json-render-diagnostics']
t0=time.monotonic()
with (out/'build97.jsonl').open('xb') as s,(out/'build97.log').open('xb') as f:
 rc=subprocess.run(args,cwd=src,stdout=s,stderr=f).returncode
print('build',rc,round(time.monotonic()-t0,3),flush=True)
if rc:
 print(re.sub(r'/[^ ]*','<path>',(out/'build97.log').read_text()[-1200:]),flush=True)
 raise ValueError('native build')
exe=out/'build'/'debug'/'trnm-pon-node'
ok(not git('status','--porcelain=v1'),'source unchanged')
print(exe.name,exe.stat().st_size,hashlib.sha256(exe.read_bytes()).hexdigest())

libs={}
msgs=[json.loads(x) for x in (out/'build97.jsonl').read_bytes().splitlines()]
relevant=('trnm_pon_node','hex','sha2','serde_json')
for obj in msgs:
 if obj.get('reason')!='compiler-artifact' or obj['target']['name'] not in relevant:continue
 for name in obj['filenames']:
  if name.endswith('.rlib'):
   print(obj['target']['name'],Path(name).name,obj['features'],obj['package_id'].split('#')[-1][:50])
   if obj['target']['name']=='sha2' and ('0.10.' not in obj['package_id'] or obj['features']!=['default','std']):continue
   ok(obj['target']['name'] not in libs,'multiple libs')
   libs[obj['target']['name']]=Path(name)
ok(set(libs)==set(relevant),'rlib names')
deps=out/'build'/'debug'/'deps'
args=['rustc','--edition=2021','-C','debuginfo=0','-L','dependency='+str(deps)]
for k,f in sorted(libs.items()):
 ok(f.parent==deps and f.is_file(),'dependency')
 args+=['--extern',k+'='+str(f)]
args.extend([str(out/'open97.rs'),'-o',str(out/'open97')])
run(args)
print('helper',hashlib.sha256((out/'open97').read_bytes()).hexdigest())
def pin(p):
 return dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),size=p.stat().st_size)
info=dict(source=commit,tree=tree,cli=pin(exe),fixture_source='660e56ddb933c9a30740599d86ea932d07dc6f5e',helper=pin(out/'open97'),helper_source=pin(out/'open97.rs'),libraries={f.name:pin(f) for f in libs.values()},lock=pin(src/'trillionnium'/'Cargo.lock'),cargo=run(['cargo','--version']).decode().strip(),rustc=run(['rustc','--version']).decode().strip(),features=['default','pq-native-openssl'],manifest=pin(out/'fixture'/'manifest.json'),production=False)
write(out/'built.json',(json.dumps(info,sort_keys=True,indent=2)+'\n').encode())

