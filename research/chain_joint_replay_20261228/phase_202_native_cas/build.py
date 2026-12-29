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
 assert present in (5694,5695) and missing==36222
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
args=['--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability']
test=['cargo','test',*args,'--test','route_hot']
parent='afbc1f953d34cbc86cfe687f254ce94db068b111'
sel='cell::version_retention::tests::shard_plan::capacity::retained_shard_plan_initial_128_profile_accepts_complete_65_and_128_chunk_catalogs'
lib=['cargo','test',*args,'--lib']
def compile_case(label,tree):
 lock()
 assert identity()==tree
 execute('staged-'+label,['bash','scripts/project-preflight.sh','--staged'])
 execute('build-'+label,lib+['--no-run'])
 [p]=[f for f in (w/'artifacts/debug/deps').glob('trnm_data_availability-*')if not f.suffix and f.is_file() and os.access(f,os.X_OK)]
 case=w/('case-'+label);case.mkdir(mode=0o700)
 path=case/p.name
 with p.open('rb')as inf,path.open('xb')as out:shutil.copyfileobj(inf,out)
 path.chmod(0o700)
 roster=run(str(path),'--list','--format','terse',cwd=s)
 assert roster.splitlines().count(sel+': test')==1
 assert len(roster.splitlines())==1003
 print('ready',label,path.name,pin(path.read_bytes()),pin(roster.encode()),len(roster.splitlines()),flush=True)
 assert identity()==tree
 return path
def original(label,path,case=sel):
 before=pin(path.read_bytes())
 cmd=[str(path),case,'--exact','--nocapture','--test-threads=1']+(['--ignored']if case.endswith('consumer_process_restart')else [])
 output=w/(label+'.log')
 assert placement()==storage
 start=time.monotonic_ns()
 with output.open('xb')as f:v=subprocess.run(cmd,cwd=t.parent,stdout=f,stderr=subprocess.STDOUT,timeout=560)
 raw=output.read_bytes();rc=v.returncode
 record=dict(label=label,binary=path.name,sha256=before,argv=cmd[1:],file=output.name,bytes=len(raw),output_sha256=pin(raw),rc=rc,elapsed_ns=time.monotonic_ns()-start)
 with (w/'attempts.jsonl').open('a')as fd:fd.write(json.dumps(record)+'\n')
 print('run',label,rc,pin(raw),raw.decode(errors='replace')[-200:],time.strftime('%FT%TZ',time.gmtime()),flush=True)
 assert pin(path.read_bytes())==before and rc in (0,101)
 assert ('test result: ok. 1 passed;' in raw.decode())==(rc==0)
 return rc


import base64,zlib
patch=zlib.decompress(base64.b64decode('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'))
d='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
files=[d+n for n in ['directory.rs','transport.rs','directory/client_read_tests.rs']]
doc='docs/development/specs/pon/CELL_PROVIDER_DISCOVERY_DEV_V1.md'
assert pin((s/doc).read_bytes())=='ab3b480e5ac767a7ecf0202504b5bbac5d51004fcb50e997f66362ccce365c33'
assert git('status','--porcelain')==''
subprocess.run(['git','apply','--whitespace=error','-'],input=patch,cwd=s,check=True)
execute(label+'-rustfmt',['rustfmt','--edition','2021','--config','skip_children=true',*files])
git('add','-f','--',*files,doc)
tree=identity()
assert set(git('diff','--cached','--name-only').splitlines())==set(files+[doc])
print('candidate',tree,flush=True)
print('diff',git('diff','--cached','--stat'),flush=True)
patch=run('git','diff','--cached','--full-index',cwd=s).encode()
print('PATCH_SHA256',pin(patch),flush=True)
print('PATCH_Z',base64.b64encode(zlib.compress(patch,9)).decode(),flush=True)
execute(label+'-format',['cargo','fmt','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability','--','--check'])
x=compile_case(label,tree)
roster=run(str(x),'--list','--format','terse',cwd=s).splitlines()
pfx='cell::discovery::'
target=pfx+'directory::'
names=sorted(y.removesuffix(': test')for y in roster if y.startswith(target))
names.extend([pfx+'tests::'+v for v in ['discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets','provider_identity_survives_budget_refusal_and_consumer_process_restart','first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts']])
print('selected',len(names),names,flush=True)
assert len(names)==14 and all(roster.count(n+': test')==1 for n in names)
codes=[original('client-test-'+str(i),x,n) for i,n in enumerate(names)]
print('codes',codes,flush=True)
execute(label+'-lint',['cargo','clippy',*args,'--lib','--tests','--','-D','warnings'])
assert identity()==tree
lock()
assert placement()==storage
print('terminal',max(codes),tree,flush=True)
