import hashlib,json,os,pathlib,resource,subprocess,sys,time,traceback,difflib
START=time.monotonic()
P=json.load(sys.stdin)
ROOT=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/moment_history_rust_lint_v2')
REPO=ROOT/'repo'
ORIGINAL=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/moment_history_rust_checkout_prepare_v1/repo')
FORMAT=ROOT.parent/'moment_history_rust_format_v1'
def ident(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(name,value):
 p=ROOT/name
 with p.open('x') as s:json.dump(value,s,sort_keys=True,indent=2,allow_nan=False);s.write('\n')
def exact(p,row):
 if ident(p)!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('IDENTITY:'+str(p))
def cg():
 lines=pathlib.Path('/proc/self/cgroup').read_text().splitlines()
 rel=next((line.split(':',2)[2] for line in lines if line.startswith('0::')),None)
 if rel is None:return {'available':False}
 base=pathlib.Path('/sys/fs/cgroup')/rel.lstrip('/')
 out={'available':True,'own_pid':os.getpid(),'path':str(base)}
 for name in ('memory.max','memory.current','memory.events','cpu.max','cgroup.procs'):
  p=base/name
  try:out[name]=p.read_text().strip()
  except OSError as e:out[name]={'error_type':type(e).__name__}
 out['own_pid_member']=str(os.getpid()) in str(out.get('cgroup.procs','')).splitlines()
 return out
if P['schema']!='hepta.moment-history-lint-inputs.v1':raise ValueError('INPUT_SCHEMA')
if ROOT.exists():raise FileExistsError('fresh lint directory already exists')
ROOT.mkdir()
write('INVOCATION_INPUTS_V1.json',P)
helper=P['helper'];raw=helper['text'].encode()
if len(raw)!=helper['bytes'] or hashlib.sha256(raw).hexdigest()!=helper['sha256'] or helper['sha256']!='acb21fda4d9f7b9c8bc6ab4ef8d1224dc808c6b61f2ebb364002a450e9841048':raise ValueError('SUPERVISOR_PIN')
(ROOT/'completion_supervisor.py').write_bytes(raw)
exact(FORMAT/'FORMATTED_SOURCE_FREEZE_V1.json',P['formatted_freeze'])
freeze=json.loads(P['formatted_freeze']['text'])
for row in freeze['files']:exact(ORIGINAL/row['path'],row)
exact(pathlib.Path(P['cargo_clippy']['path']),P['cargo_clippy'])
original_status=subprocess.check_output(['/usr/bin/git','status','--porcelain','--untracked-files=all'],cwd=ORIGINAL,timeout=20).decode()
copy_started=time.monotonic()
rows=[];total=0
if (ORIGINAL/'.git').is_symlink() or not (ORIGINAL/'.git').is_dir() or (ORIGINAL/'.git/objects/info/alternates').exists():raise ValueError('COPY_GIT_BOUNDARY')
for directory,subdirs,names in os.walk(ORIGINAL,followlinks=False):
 subdirs.sort();names.sort()
 for name in list(subdirs):
  path=pathlib.Path(directory)/name
  if path.is_symlink():raise ValueError('DIRECTORY_SYMLINK')
 for name in names:
  path=pathlib.Path(directory)/name;rel=path.relative_to(ORIGINAL).as_posix()
  if rel.startswith('.git/') and name.endswith('.lock'):raise ValueError('GIT_LOCK_PRESENT')
  if path.is_symlink():
   rows.append({'path':rel,'symlink':os.readlink(path)})
  elif path.is_file():
   row={'path':rel,**ident(path)};total+=row['bytes'];rows.append(row)
  else:raise ValueError('SPECIAL_FILE')
  if len(rows)>12000 or total>256*1024**2 or time.monotonic()-copy_started>45:raise ValueError('COPY_CAP')
REPO.mkdir()
for row in rows:
 src=ORIGINAL/row['path'];dst=REPO/row['path'];dst.parent.mkdir(parents=True,exist_ok=True)
 if 'symlink' in row:
  if os.readlink(src)!=row['symlink']:raise ValueError('SYMLINK_CHANGED')
  dst.symlink_to(row['symlink'])
 else:
  raw=src.read_bytes()
  if {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('COPY_SOURCE_CHANGED')
  with dst.open('xb') as stream:stream.write(raw)
  os.chmod(dst,src.stat().st_mode&0o777)
  exact(dst,row)
 if time.monotonic()-copy_started>45:raise ValueError('COPY_DEADLINE')
for row in rows:
 if 'symlink' in row:
  if os.readlink(ORIGINAL/row['path'])!=row['symlink']:raise ValueError('COPY_SOURCE_SYMLINK_CHANGED')
 else:exact(ORIGINAL/row['path'],row)
write('CHECKOUT_COPY_MANIFEST_V2.json',{'schema':'hepta.moment-history-isolated-copy.v2','source':str(ORIGINAL),'destination':str(REPO),'files':rows,'regular_bytes':total,'source_before_after_exact':True,'copy_seconds':time.monotonic()-copy_started,'no_network':True,'prior_clone_failure_retained':True})
if subprocess.check_output(['/usr/bin/git','rev-parse','--show-toplevel'],cwd=REPO,timeout=20).decode().strip()!=str(REPO):raise ValueError('COPY_TOPLEVEL')
if subprocess.check_output(['/usr/bin/git','rev-parse','--absolute-git-dir'],cwd=REPO,timeout=20).decode().strip()!=str(REPO/'.git'):raise ValueError('COPY_GIT_DIRECTORY')
for row in freeze['files']:exact(REPO/row['path'],row)
for row in P['entry_pins']:exact(pathlib.Path(row['path']),row)
def git(*args):
 return subprocess.check_output(['/usr/bin/git',*args],cwd=REPO,timeout=20)
head=git('rev-parse','HEAD').decode().strip()
if head!=freeze['base_commit']:raise ValueError('CHECKOUT_BASE')
changes=git('diff','--name-only','--no-renames','HEAD','--').decode().splitlines()
if set(changes)!={r['path'] for r in freeze['files']}:raise ValueError('UNEXPECTED_SOURCE_CHANGE')
if git('ls-files','--others','--exclude-standard'):raise ValueError('UNTRACKED_SOURCE')
basis_names=['codex-rs/Cargo.lock','codex-rs/Cargo.toml','codex-rs/hepta-bellman-operator/Cargo.toml','scripts/just-shell.py','AGENTS.md']
basis=[{'path':name,**ident(REPO/name)} for name in basis_names]
before={'source_files':freeze['files'],'entry_pins':P['entry_pins'],'repository_basis':basis,'head':head,'git_status':git('status','--porcelain','--untracked-files=all').decode()}
write('SOURCE_BEFORE_V1.json',before)
available=sorted(os.sched_getaffinity(0))
if not available:raise ValueError('NO_CPU')
os.sched_setaffinity(0,{available[0]})
resource.setrlimit(resource.RLIMIT_AS,(16*1024**3,16*1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024**3,1024**3))
os.environ.update({'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_BUILD_JOBS':'1','NEXTEST_TEST_THREADS':'1','RUST_TEST_THREADS':'1','CARGO_TARGET_DIR':str(ROOT/'target')})
os.chdir(REPO)
run={'schema':'hepta.moment-history-rust-lint-run.v1','argv':['/home/qian-qi/.cargo/bin/just','fix','-p','codex-hepta-bellman-operator','--locked'],'cwd':str(REPO),'base_commit':head,'formatted_source_freeze':{'path':str(FORMAT/'FORMATTED_SOURCE_FREEZE_V1.json'),**ident(FORMAT/'FORMATTED_SOURCE_FREEZE_V1.json')},'supervisor':ident(ROOT/'completion_supervisor.py'),'limits':{'single_affinity':sorted(os.sched_getaffinity(0)),'per_process_as_bytes':16*1024**3,'h_requested_memory_bytes':2*1024**3,'h_cpu_quota_percent':100,'lint_tree_seconds':540,'h_outer_seconds':600,'file_bytes':1024**3},'env_updates':{k:os.environ[k] for k in ('RUSTUP_TOOLCHAIN','CARGO_BUILD_JOBS','NEXTEST_TEST_THREADS','RUST_TEST_THREADS','CARGO_TARGET_DIR')},'lint_invocations':1,'test_invocations':0,'automatic_retries':0,'remote_ref_updates':0}
write('RUN_FREEZE_V1.json',run)
resources={'affinity':sorted(os.sched_getaffinity(0)),'rlimit_as':list(resource.getrlimit(resource.RLIMIT_AS)),'rlimit_fsize':list(resource.getrlimit(resource.RLIMIT_FSIZE)),'cgroup':cg()}
write('RESOURCE_BEFORE_V1.json',resources)
own=resources['cgroup']
if not own.get('own_pid_member') or own.get('memory.max')!=str(2*1024**3) or own.get('cpu.max')!='100000 100000':raise ValueError('OWN_CGROUP_GATE')
sys.path.insert(0,str(ROOT))
from completion_supervisor import supervise,FirstError
failure=FirstError();supervision=None;after=None
try:
 supervision=supervise({'schema':'hepta.completion-supervisor-command.v1','argv':run['argv'],'deadline_seconds':540,'stdout':str(ROOT/'just_fix.stdout.log'),'stderr':str(ROOT/'just_fix.stderr.log')})
except BaseException as e:failure.remember('lint_supervision',e)
try:
 write('SUPERVISION_V1.json',supervision)
 if not supervision or not supervision['complete_tree_quiescent']:raise RuntimeError('TREE_NOT_QUIESCENT')
 after={'source_files':[{'path':r['path'],**ident(REPO/r['path'])} for r in freeze['files']],'entry_pins':[{'path':r['path'],**ident(pathlib.Path(r['path']))} for r in P['entry_pins']],'repository_basis':[{'path':r['path'],**ident(REPO/r['path'])} for r in basis],'head':git('rev-parse','HEAD').decode().strip(),'git_status':git('status','--porcelain','--untracked-files=all').decode()}
 after['source_unchanged']=all({k:r[k] for k in ('path','bytes','sha256')}==a for r,a in zip(freeze['files'],after['source_files']))
 after['basis_unchanged']=after['entry_pins']==P['entry_pins'] and after['repository_basis']==basis and after['head']==head
 changed_set=set(git('diff','--name-only','--no-renames','HEAD','--').decode().splitlines())
 if not changed_set.issubset({r['path'] for r in freeze['files']}) or git('ls-files','--others','--exclude-standard'):raise ValueError('OUT_OF_SCOPE_LINT_CHANGE')
 for row in freeze['files']:exact(ORIGINAL/row['path'],row)
 after['original_checkout_unchanged']=subprocess.check_output(['/usr/bin/git','status','--porcelain','--untracked-files=all'],cwd=ORIGINAL,timeout=20).decode()==original_status
 if not after['original_checkout_unchanged']:raise ValueError('ORIGINAL_CHECKOUT_CHANGED')
 after['changed_source_paths']=[r['path'] for r,a in zip(freeze['files'],after['source_files']) if any(r[k]!=a[k] for k in ('bytes','sha256'))]
 for row in after['source_files']:
  src=REPO/row['path'];dst=ROOT/'linted_source'/row['path'];dst.parent.mkdir(parents=True,exist_ok=True)
  with dst.open('xb') as stream:stream.write(src.read_bytes())
  patch=ROOT/'lint_diffs'/(src.name+'.patch');patch.parent.mkdir(exist_ok=True)
  delta=''.join(difflib.unified_diff((ORIGINAL/row['path']).read_text().splitlines(keepends=True),src.read_text().splitlines(keepends=True),fromfile='tested/'+row['path'],tofile='linted/'+row['path']))
  with patch.open('x') as stream:stream.write(delta)
 write('LINTED_SOURCE_FREEZE_V1.json',{'schema':'hepta.moment-history-linted-source.v1','status':'UNCHANGED_FROM_TESTED_SOURCE' if after['source_unchanged'] else 'LINT_CHANGED_PENDING_SEMANTIC_REVIEW','files':after['source_files'],'new_test_invocations':0,'changed_source_paths':after['changed_source_paths'],'test_coverage_transferred_to_changed_source':False,'prior_formatted_freeze':P['formatted_freeze']['sha256']})
 write('SOURCE_AFTER_V1.json',after)
 if not after['basis_unchanged']:raise ValueError('LINT_BASIS_CHANGED')
except BaseException as e:failure.remember('post_lint_identity',e)
try:write('RESOURCE_AFTER_V1.json',{'affinity':sorted(os.sched_getaffinity(0)),'cgroup':cg(),'rlimit_as':list(resource.getrlimit(resource.RLIMIT_AS))})
except BaseException as e:failure.remember('resource_after',e)
passed=bool(failure.primary is None and supervision and supervision['passed'] and after and after['basis_unchanged'] and after['original_checkout_unchanged'])
try:
 receipt={'schema':'hepta.moment-history-rust-lint-receipt.v1','passed':passed,'lint_invocations':1,'test_invocations':0,'command':run['argv'],'supervision':supervision,'source_unchanged':None if after is None else after['source_unchanged'],'changed_source_paths':None if after is None else after['changed_source_paths'],'basis_unchanged':None if after is None else after['basis_unchanged'],'primary_error':failure.record(),'elapsed_seconds':time.monotonic()-START,'stdout':ident(ROOT/'just_fix.stdout.log') if (ROOT/'just_fix.stdout.log').is_file() else None,'stderr':ident(ROOT/'just_fix.stderr.log') if (ROOT/'just_fix.stderr.log').is_file() else None,'remote_ref_updates':0}
 write('LINT_RECEIPT_V1.json',receipt)
 print(json.dumps({'passed':passed,'lint_exit_code':None if supervision is None else supervision['scientific_exit_code'],'complete_tree_quiescent':None if supervision is None else supervision['complete_tree_quiescent'],'root':str(ROOT),'receipt':ident(ROOT/'LINT_RECEIPT_V1.json'),'stdout':receipt['stdout'],'stderr':receipt['stderr'],'elapsed_seconds':receipt['elapsed_seconds'],'changed_source_paths':receipt['changed_source_paths'],'test_invocations':0}),flush=True)
except BaseException as e:
 failure.remember('final_receipt',e);raise failure.primary.with_traceback(failure.tb)
raise SystemExit(0 if passed else 1)
