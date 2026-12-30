import hashlib,json,os,pathlib,subprocess,sys,time,traceback
ROOT=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust');C=ROOT/'continuation-20261229';PUB=ROOT/'publication-main-20261229-v4'
S=C/'hcsn_run_cpu_failure_evidence_source_v1';PRE=C/'hcsn_run_cpu_failure_publication_preparation_v1';E=C/'execution/hcsn_run_cpu_failure_fixture_v1'
O=C/'hcsn_run_cpu_failure_integration_v1';R=O/'repo';TARGET='tools/hcsn/qualification_20261229/run_cpu.py'
assert not O.exists();O.mkdir();(O/'command_logs').mkdir()
commands=[];receipt=dict(schema='hepta.run-cpu-failure.integration.v1',passed=False,fixture_repeated=False,scientific_entrypoints_executed=0,model_calls=0)
def identity(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
def fid(p):return dict(path=str(p),**identity(p.read_bytes()))
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def js(p,v):put(p,(json.dumps(v,indent=2,sort_keys=True)+'\n').encode())
def run(label,args,cwd=PUB,data=None,timeout=180):
 before=time.monotonic();p=subprocess.run(args,cwd=cwd,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,env={**os.environ,'GIT_TERMINAL_PROMPT':'0','PYTHONDONTWRITEBYTECODE':'1'})
 put(O/'command_logs'/(label+'.stdout.log'),p.stdout);put(O/'command_logs'/(label+'.stderr.log'),p.stderr)
 commands.append(dict(label=label,argv=args,cwd=str(cwd),exit_code=p.returncode,elapsed_seconds=time.monotonic()-before,stdout=identity(p.stdout),stderr=identity(p.stderr)))
 assert p.returncode==0,(label,p.returncode,p.stderr.decode(errors='replace')[-4000:]);return p.stdout
put(O/'INTEGRATION_WRAPPER.py',sys.stdin.read().encode())
try:
 cp=S/'SOURCE_CANDIDATE_V1.json';assert fid(cp)['sha256']=='009e269b418978e58074ffffa2e58075e030db2a31befe6666316de5705ac53b';cand=json.loads(cp.read_bytes())
 for row in cand['files']:
  p=pathlib.Path(row['path']);assert p.is_relative_to(S);a=fid(p);assert all(a[k]==row[k] for k in ('bytes','sha256')),str(p)
 actual=E/'RESULT.json';assert fid(actual)['sha256']=='82da05b5ecb55226377382a9673983251dc3c33f74e6ee9865917e0182323057'
 result=json.loads(actual.read_bytes());assert result['passed'] and result['fixture_count']==17 and result['exit_code']==0 and result['scientific_entrypoints_executed']==0
 assert fid(PRE/'PREFLIGHT.json')['sha256']=='002abf8bcdcddf039ffdee8b3b5bafa8b704dd8e59a4dd4bf632252e5a8151b9'
 pub_before=dict(head=run('publisher-head-before',['git','rev-parse','HEAD']).decode().strip(),status=run('publisher-status-before',['git','status','--porcelain=v1','-z']).hex());assert not bytes.fromhex(pub_before['status'])
 run('fetch-origin-main',['git','fetch','--no-tags','origin','refs/heads/main:refs/remotes/origin/main'])
 base=run('origin-main',['git','rev-parse','origin/main']).decode().strip()
 old=run('target-original',['git','show',base+':'+TARGET]);assert identity(old)['git_blob_sha1']==cand['original_git_blob'];assert old==(S/'original/run_cpu.py').read_bytes()
 for name,sha in [('AGENTS.md','c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480')]:
  b=run('instruction-'+name.replace('/','-'),['git','show',base+':'+name]);assert identity(b)['sha256']==sha;put(O/'instructions'/name,b)
 run('create-worktree',['git','worktree','add','--detach','--no-checkout',str(R),base])
 run('read-tree',['git','read-tree','HEAD'],R)
 paths=[p for p in run('tracked-paths',['git','ls-files','-z'],R).split(b'\0') if p]
 keep=[p for p in paths if b'/' not in p or p.startswith((b'codex-rs/',b'scripts/',b'tools/hcsn/qualification_20261229/'))]
 skip=sorted(set(paths)-set(keep));run('skip-unneeded',['git','update-index','--skip-worktree','-z','--stdin'],R,b'\0'.join(skip)+b'\0')
 run('materialize',['git','checkout-index','--all'],R,timeout=240)
 assert (R/TARGET).read_bytes()==old
 b=(S/'candidate/run_cpu.py').read_bytes();assert identity(b)['sha256']=='0432f6a12e070219bf42f56504ed99c9d5855d3d00b93d0212a259ff3c041dae';(R/TARGET).write_bytes(b)
 before=run('diff-before-format',['git','diff','--binary','--',TARGET],R);put(O/'INTEGRATION.diff',before)
 run('just-fmt',['/home/qian-qi/.cargo/bin/just','fmt'],R/'codex-rs',timeout=240)
 assert (R/TARGET).read_bytes()==b
 changed=run('changed-tracked-files',['git','diff','--name-only','-z'],R).split(b'\0');assert [p.decode() for p in changed if p]==[TARGET]
 after=run('diff-after-format',['git','diff','--binary','--',TARGET],R);assert after==before
 assert run('candidate-untracked',['git','ls-files','--others','--exclude-standard','-z'],R)==b''
 for row in cand['files']:
  a=fid(pathlib.Path(row['path']));assert all(a[k]==row[k] for k in ('bytes','sha256'))
 assert fid(actual)['sha256']=='82da05b5ecb55226377382a9673983251dc3c33f74e6ee9865917e0182323057'
 pub_after=dict(head=run('publisher-head-after',['git','rev-parse','HEAD']).decode().strip(),status=run('publisher-status-after',['git','status','--porcelain=v1','-z']).hex());assert pub_after==pub_before
 receipt.update(passed=True,base_commit=base,repository=str(R),target=TARGET,original_target=identity(old),candidate_target=fid(R/TARGET),candidate_source=fid(S/'candidate/run_cpu.py'),source_candidate=fid(cp),fixture_result=fid(actual),formatter_changed_target=False,integration_diff=fid(O/'INTEGRATION.diff'),changed_tracked_files=[TARGET],original_sources_unchanged=True,publisher_head_status_unchanged=True)
except BaseException as e:
 receipt.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc());raise
finally:
 receipt['commands']=commands;js(O/'INTEGRATION_RECEIPT.json',receipt)
 if receipt['passed']:print(json.dumps({k:v for k,v in receipt.items() if k!='commands'}|{'receipt':fid(O/'INTEGRATION_RECEIPT.json')},sort_keys=True))
