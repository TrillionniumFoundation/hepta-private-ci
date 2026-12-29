"""Independent supplemental #202 query-only test. No external fetch."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import time

base=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'
origin=base/'step202-client'/'source'
w=base/'step202-client-query'
s=w/'source'
tmp=w/'tmp'
t=s/'trillionnium/crates/trnm-data-availability/tests'
device='ai395'
label='query'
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
assert run('git','write-tree','--missing-ok',cwd=origin).strip()=='b83ec8ca57a014eaebce216e3daa77e5127c1b09'
run('cp','--reflink=auto','-a',str(origin),str(s))
assert not (origin/'.git/index').samefile(s/'.git/index')
path='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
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
 assert present==5695 and missing==36222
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
assert identity()=='b83ec8ca57a014eaebce216e3daa77e5127c1b09'
execute(label+'-dev',['bash','scripts/project-preflight.sh','--dev'])

args=['--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability']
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
 assert len(roster.splitlines())==1004
 print('ready',label,path.name,pin(path.read_bytes()),pin(roster.encode()),len(roster.splitlines()),flush=True)
 assert identity()==tree
 return path
def original(label,path,case):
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
def encoded(b):return base64.b64encode(zlib.compress(b,9)).decode()
old='b83ec8ca57a014eaebce216e3daa77e5127c1b09'
assert pin(run('git','diff','--cached','--full-index',cwd=s).encode())=='7055ae6dd5b8c38aa946deb6d6a20aeb1ab0febd8604008233dc492c77be8de5'
test=path+'tests.rs'
support=path+'directory_deadline_tests.rs'
assert (s/test).read_bytes()==subprocess.check_output(['git','show','HEAD:'+test],cwd=s)
q=zlib.decompress(base64.b64decode('eNqtV21v2zYQ/p5fwXiAQQGqGifZC9R6Ree6aIcs7pKswxAEBC2dEzYyqZCUHa/Nf99RoiU6dtt1mIMkDHl3vHvuuTtm77tLC8Ze7c0k0aBKkJAzDTKHvxeqMsyAXoBhnOWV5tMC8CxTOmdW4d5Mg7lhNitZVgiQlkbk4x7Bz9On5DxDY0QYkguTqQXoFeHXXEhjCSelhidwL4wV8hoF0KZVehUTqSyRYJdK35KymhYi41YoSZQmM7DZTVJbL8ASq3kGZEhMVYJOUyvmaIqVWk0hTUe8tJXGhYQljZ61SszUTg0b7cSqW5A0SpxTvChoL8OfoHsxOVUSAj0L89Jp4a+ZKNCuW6HbqFvJpeZleEnJ7Y0XTtwahT4oIWmvQ7UXiDfIsc9qZUqaao5eBTpoqMRDiwoXWXmCOGLaEIWpkDntDQ5/TA7wa5Ae9HY5yHPMhhUGctRfm0oKhdEznue7o2qThDojKIp3Wi1EDvrVev/9IE0dfWg/iCgm6L6Fe2TGLqNLLSzor1v8F6akWqKdJSaQ4TIIIeGOxJnZSJGQKKzhrkLq08ujo2fk6PAqEFjwooJaxJGdonwcwBaTwSF+O7ouvVKtkKCAmK0Yt40GHsekXyqk8Yr2LzsDV1sh8CyD0tJ+gwhq1QZjUihVTnl2S6PmtgTuS0SH9pD1BvOOlSGuheRFkCCtlmuy5FqVtLEZRDdVyhosAcfps5aUaYpVoC1T07rmc1rLu4/HfyOCmHz6RD4+xORczYFu1FMU15rBhap0VWx8ol+tG8Kk2X4/8F3DfXxSUpejuN1tPTYpWUC2f9luJI6xYMxVJ+x3AGV3YB+TbV3v8YPPBeoiDnC3T1tQk8rwawhppcFiN8NmiZyVVlgBJiYH0ZaJ7rZvNTYIEPSwOAhfWjUX2R8/HDftrcDOZ5HdyZzfMywRiXc4VDeUTYk7YOp8N+tfqvwa7A4Ta2E2XeFgCKzMK0yk58ZWJuv9ule7qs1hxqvChiWHCEg0rG3tQx3MqKnnIPkZlxmahTytO3CXUmzvoCpkReuqB4T5k07U+YNdICU58LxAUGkUP2aXYQXM0Fp//Xco4bGqT/16gx4eUYyvGSRNWBi0B4P2g4HW99THVSuK6xDLACRaApZ1TLDIhV5FdQNyF7VVX4gFkIvRux1DdT28u0bQ2yDjPm2skueB14lHa5u23pONprUltIYPhwfP6URj98YpnKZnUPB7jCwmn2MnedLSO7C3hiTpJLGZuplog3rYpeBfJdg1Rc6/TQ8Q0/wR7WNydPz9F9U+oHuo1jWmncW/rdA4Gki7vNdCbg52zcJY1Q2HzmAjGeCzOz4vFtzqeb7LyVb46xDW86QlWBBB/RL8v54GgW+13f/QL43ElNwoV6KjFqvGC7YU9obNCn5tHjmkK3NX4KxM0wnKvXYSaXr++8nbizGbvBufsrPxy1dscnry164XCF1ivGgEFsLgZVFK6HvInlc//RwTv3AVvfYswYzoFcNh3Q3a3vn4ZDy6IJuWyOuzyW9dxbtHbo2vYYsBGZ1Nzs/Jr5O3p4HEHOFxh3++GZ+NicGaRAeVHA56XaO7dCNcfyKTW0p1grOAHkQv4mY1iF5EX8pK41/z5gGZqRyTszFvvONDUrkxNdNqzqa+tOj6NLHoKb48VZDYRx2LHibJ8DhydHf5xny16HpJKLHj2ELu40MZqef/D0G+89zxayb0vKZ/ozX8uF49uOb4sPcP7+9TjA=='))
with (s/test).open('ab')as stream:stream.write(q)
v=(s/support).read_text()
assert pin(v.encode())=='3921ab9b8faad5f619543597e5f7e99218c1742bcc66c3314206d617997d5d2d'
start=v.index('        fn assert_retry_preserves_sequence(')
end=v.index('        fn owner_contention(',start)
chunk=v[start:end]
assert chunk.count('.unwrap()')==2
chunk=chunk.replace('.unwrap()', '.expect("released retry publication")',1).replace('.unwrap()', '.expect("released retry lookup")',1)
(s/support).write_text(v[:start]+chunk+v[end:])
execute(label+'-rustfmt',['rustfmt','--edition','2021','--config','skip_children=true',test,support])
git('add','-f','--',test,support)
tree=identity()
assert set(git('diff','--cached',old,'--name-only','--','trillionnium').splitlines())=={test,support}
patch=run('git','diff','--cached','--full-index',old,'--','trillionnium',cwd=s).encode()
print('PATCH',tree,pin(patch),encoded(patch),flush=True)
execute(label+'-format',['cargo','fmt','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability','--','--check'])
x=compile_case(label,tree)
roster=run(str(x),'--list','--format','terse',cwd=s)
names=['cell::discovery::tests::reopened_rendezvous_serves_a_durable_record_to_a_fresh_tcp_client','cell::discovery::directory::deadline_tests::publish_commit_contention_keeps_original_deadline']
assert all(roster.splitlines().count(n+': test')==1 for n in names)
assert pin(roster.replace(names[0]+': test\n','').encode())=='389d013247e381726a9491bbb35ea7b4edb36fac5166867a6d4c69645527f85d'
codes=[]
for i,n in enumerate(names):
 stem='supplement-'+str(i)
 codes.append(original(stem,x,n))
 raw=(w/(stem+'.log')).read_bytes()
 assert b'/home/' not in raw and b'/Users/' not in raw
 print('TRIAL',i,pin(raw),encoded(raw),flush=True)
print('ATTEMPTS',encoded((w/'attempts.jsonl').read_bytes()),flush=True)
execute(label+'-lint',['cargo','clippy',*args,'--lib','--tests','--','-D','warnings'])
assert identity()==tree
lock()
assert placement()==storage
assert run('git','write-tree','--missing-ok',cwd=origin).strip()==old
print('terminal',max(codes),tree,flush=True)
