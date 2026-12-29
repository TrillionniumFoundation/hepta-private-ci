"""Strict offline #202 candidate and separately instrumented test-only supplement on ROG."""
from pathlib import Path
import json,sys,os,time,shutil,hashlib,subprocess,base64,zlib,tomllib

home=Path.home()
r=home/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'r4'
reference=r/'step181-journal'/'first'
cached=r/'step120-capacity'/'cargo'/'registry'
w=r/'step207-observation'
tmp=w/'tmp'
s=w/'first'
os.umask(0o077)
os.nice(18)
sha=lambda data:hashlib.sha256(data).hexdigest()
zip64=lambda data:base64.b64encode(zlib.compress(data,9)).decode()
tools=home/'.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin'
os.environ.clear()
os.environ.update(HOME=str(home),PATH=str(tools)+':'+str(home/'.cargo/bin')+':/usr/local/bin:/usr/bin:/bin',
 LANG='C.UTF-8',LC_ALL='C.UTF-8',PYTHONDONTWRITEBYTECODE='1',RUSTUP_OFFLINE='1',CARGO_HOME=str(w/'cargo'),
 RUSTUP_TOOLCHAIN=tools.parent.name,GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0',
 CARGO_TARGET_DIR=str(w/'artifacts'),CARGO_NET_OFFLINE='true',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file',
 GIT_OPTIONAL_LOCKS='0',CARGO_TERM_COLOR='never',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',
 CARGO_PROFILE_TEST_DEBUG='0',CARGO_BUILD_JOBS='1',TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp))
volume='91427ea679a02be7fe276eccbc51d59662cdbaa15f7cae252b96b9dafdacbefe'
initial_index='b33249d5493de9869ed2e126ce8515ebcba3026198a02382f524cb13f67b10c1'
old='1ce7a71f52cb8c0de194a5fa8e92a5875d2df254'
base='bfe65a15dbffd956c818c689b3d6ba99cdd0276f'
candidate='b83ec8ca57a014eaebce216e3daa77e5127c1b09'
extra='ffe95bf4e508198cd291f5899e2253c095aed3b2'
d='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
lock='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
roster_202='389d013247e381726a9491bbb35ea7b4edb36fac5166867a6d4c69645527f85d'
roster_more='149cfcf7a723475f7d42233c8dde0b29265964333856ba4bf3465a801ad0d17c'
reserve=43*1024**3
minimum=shutil.disk_usage(r).free
def space(slack=1):
 global minimum
 free=shutil.disk_usage(r).free
 minimum=min(minimum,free)
 if free<reserve+slack*1024**3:
  raise RuntimeError(('disk reserve',free,minimum))
 return free
def run(*args,cwd=r,timeout=200):
 space()
 z=subprocess.run(args,capture_output=True,cwd=cwd,timeout=timeout)
 if z.returncode:
  print('failure',z.returncode,z.stderr.decode(errors='replace')[-500:],flush=True)
  raise RuntimeError(args[:2])
 return z.stdout.decode()
def git(*args):return run('git',*args,cwd=s).strip()
def mark(tag):
 assert sha((reference/'.git/index').read_bytes())==initial_index
 v=os.statvfs(tmp)
 dev=tmp.stat().st_dev
 assert sha(('TRNM B06 local volume v1 '+str(v.f_fsid)).encode())==volume
 fs=run('findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(tmp)).strip()
 assert fs==f'ext4 {os.major(dev)}:{os.minor(dev)}'=='ext4 259:2'
 assert dev==r.stat().st_dev==w.stat().st_dev
 print('placement',tag,volume,fs,space(),minimum,flush=True)
def identity(want):
 tree=git('write-tree','--missing-ok')
 assert tree==want,(tree,want)
 missing=present=0
 for line in run('git','ls-files','-s','-z',cwd=s).split('\0')[:-1]:
  idx,name=line.split('\t',1)
  mode,h,slot=idx.split()
  p=s/name
  assert slot=='0'
  if not p.exists()and not p.is_symlink():
   assert name.startswith('evidence/')
   missing+=1
   continue
  b=os.fsencode(os.readlink(p))if p.is_symlink()else p.read_bytes()
  assert ('120000' if p.is_symlink()else '100755' if p.stat().st_mode&0o111 else '100644')==mode,name
  assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==h,name
  present+=1
 assert missing==36222 and present==(5694 if tree in (old,base)else 5695)
 assert sha((s/'trillionnium/Cargo.lock').read_bytes())==lock
 print('tree',tree,present,missing,flush=True)
def supervised(argv,cwd,fd,timeout):
 space()
 started=time.monotonic()
 process=subprocess.Popen(argv,cwd=cwd,stdout=fd,stderr=subprocess.STDOUT)
 try:
  while True:
   space()
   if time.monotonic()-started>timeout:raise TimeoutError(argv[0])
   try:return process.wait(timeout=1)
   except subprocess.TimeoutExpired:pass
 finally:
  if process.poll()is None:
   process.terminate()
   process.wait(timeout=20)
def execute(label,argv):
 out=w/(label+'.log')
 print('begin',label,time.strftime('%FT%TZ',time.gmtime()),flush=True)
 with out.open('xb')as fd:rc=supervised(argv,s,fd,3200)
 b=out.read_bytes()
 print('command',label,rc,len(b),sha(b),json.dumps(argv),flush=True)
 if rc:print('details',b.decode(errors='replace')[-1400:],flush=True)
 assert rc==0
def apply(name,data,want,files,reverse=False):
 raw=zlib.decompress(base64.b64decode(data))
 assert sha(raw)==want
 subprocess.run(['git','apply','--whitespace=error']+(['-R']if reverse else [])+['-'],cwd=s,input=raw,check=True)
 git('add','-f','--',*files)
 print('applied',name,want,flush=True)
args=['--locked','--offline','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability']
def build(label,tree,roster):
 identity(tree)
 mark(label+'-compile')
 execute(label+'-fmt',['cargo','fmt','--manifest-path','trillionnium/Cargo.toml','-p','trnm-data-availability','--','--check'])
 execute(label+'-staged',['bash','scripts/project-preflight.sh','--staged'])
 execute(label+'-build',['cargo','test',*args,'--lib','--no-run'])
 [exe]=[f for f in (w/'artifacts/debug/deps').glob('trnm_data_availability-*')if not f.suffix and f.is_file() and os.access(f,os.X_OK)]
 case=w/('case-'+label);case.mkdir(mode=0o700)
 path=case/exe.name
 with exe.open('rb')as inf,path.open('xb')as out:shutil.copyfileobj(inf,out)
 path.chmod(0o700)
 listed=run(str(path),'--list','--format','terse',cwd=s)
 assert sha(listed.encode())==roster and len(listed.splitlines())==(1003 if tree==candidate else 1004)
 digest=sha(path.read_bytes())
 print('image',label,digest,roster,len(listed.splitlines()),flush=True)
 identity(tree)
 return path,digest,listed
def lint(label,tree):
 execute(label+'-lint',['cargo','clippy',*args,'--lib','--tests','--','-D','warnings'])
 identity(tree)
 mark(label+'-lint-end')
def case(label,program,name,trace=False):
 path,digest,roster=program
 assert roster.splitlines().count(name+': test')==1
 assert sha(path.read_bytes())==digest
 mark(label+'-before')
 args=[name,'--exact','--nocapture','--test-threads=1']+(['--ignored']if name.endswith('consumer_process_restart')else [])
 if trace:os.environ['RUST_BACKTRACE']='1'
 else:os.environ.pop('RUST_BACKTRACE',None)
 file=w/(label+'.log')
 start=time.monotonic_ns()
 with file.open('xb')as fd:rc=supervised([str(path),*args],s/'trillionnium/crates/trnm-data-availability',fd,560)
 elapsed=time.monotonic_ns()-start
 os.environ.pop('RUST_BACKTRACE',None)
 mark(label+'-after')
 assert sha(path.read_bytes())==digest
 raw=file.read_bytes()
 assert rc in (0,101) and (b'test result: ok. 1 passed;'in raw)==(rc==0)
 masked=raw.replace((str(home)+'/').encode(),b'<HOME>/')
 row=dict(label=label,binary=digest,argv=args,backtrace=trace,rc=rc,elapsed_ns=elapsed,raw_sha256=sha(raw),log_sha256=sha(masked),log=masked.decode())
 archived=json.dumps(row,sort_keys=True).encode()
 assert b'/home/'not in archived and b'/Users/'not in archived
 print('native',label,rc,elapsed,sha(archived),zip64(archived),flush=True)
 with (w/'attempts.jsonl').open('ab')as f:f.write(archived+b'\n')
 return rc
assert space(8)>reserve
w.mkdir(mode=0o700)
tmp.mkdir(mode=0o700)
subprocess.run(['/usr/bin/ionice','-c','3','-p',str(os.getpid())],check=True)
print('priority',os.getpriority(os.PRIO_PROCESS,0),run('ionice','-p',str(os.getpid())).strip(),os.environ['CARGO_BUILD_JOBS'])
mark('start')
assert not (reference/'.git/objects/info/alternates').exists()
run('cp','-a','--reflink=auto',str(reference),str(s),timeout=520)
assert not (s/'.git/index').samefile(reference/'.git/index')
identity(old)
for tool in ('rustc','cargo','rustfmt','cargo-clippy'):
 print('tool',tool,run(tool,'-V',cwd=s).strip(),flush=True)
assert run('rustc','-V',cwd=s).startswith('rustc 1.95.0 ')
assert run('cargo','-V',cwd=s).startswith('cargo 1.95.0 ')
registry=w/'cargo'/'registry'
registry.mkdir(parents=True)
for part in ('index','cache'):
 assert (cached/part).is_dir()and not(cached/part).is_symlink()
 run('cp','-a','--reflink=auto',str(cached/part),str(registry/part),timeout=360)
assert not any(p.is_symlink()for p in registry.rglob('*'))
archive_dir=registry/'cache'/'index.crates.io-1949cf8c6b5b557f'
checked=0
for entry in tomllib.loads((s/'trillionnium/Cargo.lock').read_text())['package']:
 if entry.get('source','').startswith('registry+'):
  p=archive_dir/(entry['name']+'-'+entry['version']+'.crate')
  assert sha(p.read_bytes())==entry['checksum']
  checked+=1
assert checked==162
print('cache',checked,lock,flush=True)
execute('restore-dev',['bash','scripts/project-preflight.sh','--dev'])
apply('181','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','d0b5b855fa4e1b4150801241479d4a694e38cc9095003c16120f6baf66a7fa0f',[d+'directory.rs',d+'tests.rs'],True)
identity(base)
execute('first-dev',['bash','scripts/project-preflight.sh','--dev'])
apply('202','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','7055ae6dd5b8c38aa946deb6d6a20aeb1ab0febd8604008233dc492c77be8de5',[d+'directory.rs',d+'directory/client_read_tests.rs',d+'transport.rs','docs/development/specs/pon/CELL_PROVIDER_DISCOVERY_DEV_V1.md'])
assert sha(run('git','diff','--cached','--full-index',base,'--','trillionnium','docs',cwd=s).encode())=='7055ae6dd5b8c38aa946deb6d6a20aeb1ab0febd8604008233dc492c77be8de5'
one=build('first',candidate,roster_202)
cases=['cell::discovery::directory::client_read_tests::same_request_reads_respect_readers_and_the_original_absolute_deadline', 'cell::discovery::directory::client_read_tests::same_request_reads_reuse_only_the_confirmed_second_and_revision', 'cell::discovery::directory::deadline_tests::lookup_commit_contention_keeps_original_deadline', 'cell::discovery::directory::deadline_tests::lookup_owner_contention_keeps_original_deadline', 'cell::discovery::directory::deadline_tests::lookup_writer_contention_keeps_original_deadline', 'cell::discovery::directory::deadline_tests::publish_commit_contention_keeps_original_deadline', 'cell::discovery::directory::deadline_tests::publish_owner_contention_keeps_original_deadline', 'cell::discovery::directory::deadline_tests::publish_writer_contention_keeps_original_deadline', 'cell::discovery::directory::first_publication_rebinds_reads_and_reopens_without_metadata_writes', 'cell::discovery::directory::same_clock_tests::server_lookup_reuses_only_a_confirmed_clock_and_rechecks_after_reopen', 'cell::discovery::directory::same_clock_tests::server_lookup_still_waits_for_commit_and_preserves_the_original_deadline', 'cell::discovery::tests::discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets', 'cell::discovery::tests::provider_identity_survives_budget_refusal_and_consumer_process_restart', 'cell::discovery::tests::first_manifest_read_preserves_cold_warm_status_and_exact_rejection_counts']
results={}
for i,name in enumerate(cases):results['first-'+str(i)]=case('first-'+str(i),one,name)
lint('first',candidate)
for i in [5,8,10]:results['review-'+str(i)]=case('review-'+str(i),one,cases[i],True)
results['sequence']=case('sequence',one,'cell::discovery::sequence_tests::tcp_two_bootstraps_newer_owner_sequence_never_dials_superseded_endpoint')
identity(candidate)
s=w/'second'
run('cp','-a','--reflink=auto',str(w/'first'),str(s),timeout=540)
identity(candidate)
execute('second-dev',['bash','scripts/project-preflight.sh','--dev'])
apply('supplement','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','f6622e2ec839b444a0ef37e20f7533f2e76922ea80ed8d842fe3af3ca8556bb5',[d+'tests.rs',d+'directory_deadline_tests.rs'])
assert sha(run('git','diff','--cached','--full-index',candidate,'--','trillionnium',cwd=s).encode())=='f6622e2ec839b444a0ef37e20f7533f2e76922ea80ed8d842fe3af3ca8556bb5'
two=build('second',extra,roster_more)
pair=['cell::discovery::tests::reopened_rendezvous_serves_a_durable_record_to_a_fresh_tcp_client',cases[5]]
for i in (0,1):results['second-'+str(i)]=case('second-'+str(i),two,pair[i])
lint('second',extra)
for i in (1,0):results['reverse-'+str(i)]=case('reverse-'+str(i),two,pair[i])
identity(extra)
s=w/'first'
identity(candidate)
for image in (one,two):
 assert sha(image[0].read_bytes())==image[1] and run(str(image[0]),'--list','--format','terse',cwd=s)==image[2]
mark('finish')
print('terminal',max(results.values()),minimum,sha((w/'attempts.jsonl').read_bytes()),json.dumps(results),flush=True)
