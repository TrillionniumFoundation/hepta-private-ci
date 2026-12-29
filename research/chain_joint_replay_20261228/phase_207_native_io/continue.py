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

assert w.is_dir() and not (w/'attempts.jsonl').exists() and not (w/'artifacts').exists()
subprocess.run(['/usr/bin/ionice','-c','3','-p',str(os.getpid())],check=True)
print('priority',os.getpriority(os.PRIO_PROCESS,0),run('ionice','-p',str(os.getpid())).strip(),os.environ['CARGO_BUILD_JOBS'])
mark('resumed')
identity(candidate)
assert run('rustc','-V',cwd=s).startswith('rustc 1.95.0 ')
assert run('cargo','-V',cwd=s).startswith('cargo 1.95.0 ')
for path,expected in [('docs/development/specs/pon/CELL_PROVIDER_DISCOVERY_DEV_V1.md','aa06359f95f52b568af7014fdbbcfda2ab273302'),(d+'transport.rs','efeefe78e2630e9130c7fe8cbc0ff62208a2c6e8'),(d+'directory_deadline_tests.rs','d7ea67cae2f5af87e356868eb431b9819e3044f6')]:
 data=(reference/path).read_bytes()
 assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==expected
 actual=subprocess.check_output(['git','hash-object','-w','--stdin'],input=data,cwd=s).decode().strip()
 assert expected==actual
 print('baseline-blob',path,actual,flush=True)
identity(candidate)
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
