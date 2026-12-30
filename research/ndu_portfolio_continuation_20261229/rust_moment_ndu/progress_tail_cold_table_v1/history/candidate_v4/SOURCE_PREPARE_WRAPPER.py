import copy,difflib,hashlib,json,os,pathlib,shutil,subprocess,sys,time,traceback
ROOT=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust');C=ROOT/'continuation-20261229'
OLD=C/'rust_progress_tail_cold_table_candidate_v3';NEW=C/'rust_progress_tail_cold_table_candidate_v4';PUB=ROOT/'publication-main-20261229-v4'
REPO=NEW/'repo';PREVIOUS=OLD/'repo';REL='codex-rs/hepta-bellman-operator/src/loaded_tests.rs'
assert not NEW.exists();NEW.mkdir();(NEW/'command_logs').mkdir()
commands=[];receipt=dict(schema='hepta.cold-table.test-output-repair.v4',all_passed=False,scientific_execution_count=0,compile_count=0,test_count=0)
def identity(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
def fid(p):return dict(path=str(p),**identity(p.read_bytes()))
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def js(p,v):put(p,(json.dumps(v,indent=2,sort_keys=True)+'\n').encode())
def run(label,args,cwd=PUB,data=None,timeout=240):
 start=time.monotonic();p=subprocess.run(args,cwd=cwd,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,env={**os.environ,'GIT_TERMINAL_PROMPT':'0','PYTHONDONTWRITEBYTECODE':'1'})
 put(NEW/'command_logs'/(label+'.stdout.log'),p.stdout);put(NEW/'command_logs'/(label+'.stderr.log'),p.stderr)
 commands.append(dict(label=label,argv=args,cwd=str(cwd),exit_code=p.returncode,elapsed_seconds=time.monotonic()-start,stdout=identity(p.stdout),stderr=identity(p.stderr)))
 assert p.returncode==0,(label,p.returncode,p.stderr.decode(errors='replace')[-4000:])
 return p.stdout
payload=sys.stdin.read();put(NEW/'SOURCE_PREPARE_WRAPPER.py',payload.encode())
try:
 fp=OLD/'INTEGRATION_SOURCE_FREEZE_V3.json';assert fid(fp)['sha256']=='d026892e6bc2121d5d48ea2fe39c260411674a7380d1b23cde6fa82f82fac18c'
 prior=json.loads(fp.read_bytes());assert len(prior['all_inputs'])==210
 for row in prior['all_inputs']:
  actual=identity(pathlib.Path(row['path']).read_bytes());assert all(actual[k]==row[k] for k in ('bytes','sha256')),row['path']
 old=(PREVIOUS/REL).read_bytes();assert identity(old)==prior['files'][REL]
 assert len(old)==10248
 marker=b'    println!("tabular-observation:{}:{actual}", std::process::id());'
 assert old.count(marker)==1
 updated=old.replace(marker,b'    // libtest may print the test name without a trailing newline before this record.\n    println!("\\ntabular-observation:{}:{actual}", std::process::id());')
 expect=b'.expect("observed prediction");';assert updated.count(expect)==1
 updated=updated.replace(expect,b'.unwrap_or_else(|| panic!("observed prediction missing from child stdout: {stdout:?}"));')
 assert updated.count(b'.starts_with("tabular-observation:")')==old.count(b'.starts_with("tabular-observation:")')==1
 put(NEW/'source_history/loaded_tests_v3.rs',old)
 put(NEW/'REVISION_V4.patch',''.join(difflib.unified_diff(old.decode().splitlines(True),updated.decode().splitlines(True),fromfile='v3/'+REL,tofile='v4-preformat/'+REL)).encode())
 pub_before=dict(head=run('publisher-head-before',['git','rev-parse','HEAD']).decode().strip(),status=run('publisher-status-before',['git','status','--porcelain=v1','-z']).hex())
 assert not bytes.fromhex(pub_before['status'])
 old_status=run('parent-status-before',['git','status','--porcelain=v1','-z'],PREVIOUS)
 base=run('parent-head',['git','rev-parse','HEAD'],PREVIOUS).decode().strip();assert base==prior['base_commit']
 run('create-worktree',['git','worktree','add','--detach','--no-checkout',str(REPO),base])
 run('read-tree',['git','read-tree','HEAD'],REPO)
 tracked=run('tracked-paths',['git','ls-files','-z'],REPO).split(b'\0')
 active={x[2:] for x in run('parent-active-index',['git','ls-files','-v','-z'],PREVIOUS).split(b'\0') if x and x[:1].upper()!=b'S'}
 keep={x for x in tracked if x and (x in active or x.startswith(b'codex-rs/') or x.startswith(b'scripts/'))}
 skip=[x for x in tracked if x and x not in keep]
 run('skip-unneeded',['git','update-index','--skip-worktree','-z','--stdin'],REPO,b'\0'.join(skip)+b'\0')
 run('materialize',['git','checkout-index','--all'],REPO)
 for rel,row in prior['files'].items():
  data=(PREVIOUS/rel).read_bytes();target=REPO/rel
  if target.exists():target.write_bytes(data)
  else:put(target,data)
  assert identity(target.read_bytes())==row
 for path,row in prior['external_files'].items():
  original=pathlib.Path(path);relative=original.relative_to(OLD);put(NEW/relative,original.read_bytes())
 (REPO/REL).write_bytes(updated);put(NEW/'preformat_source'/REL,updated)
 rust_before={p.relative_to(REPO).as_posix():identity(p.read_bytes()) for p in REPO.rglob('*.rs') if p.is_file()}
 run('just-fmt',['/home/qian-qi/.cargo/bin/just','fmt'],REPO/'codex-rs')
 rust_after={p.relative_to(REPO).as_posix():identity(p.read_bytes()) for p in REPO.rglob('*.rs') if p.is_file()}
 assert rust_before.keys()==rust_after.keys()
 changed=[rel for rel in rust_before if rust_before[rel]!=rust_after[rel]];assert set(changed)<={REL},changed
 final=(REPO/REL).read_bytes()
 put(NEW/'FORMAT.diff',''.join(difflib.unified_diff(updated.decode().splitlines(True),final.decode().splitlines(True),fromfile='preformat/'+REL,tofile='formatted/'+REL)).encode())
 put(NEW/'FINAL_REVISION_V4.patch',''.join(difflib.unified_diff(old.decode().splitlines(True),final.decode().splitlines(True),fromfile='v3/'+REL,tofile='v4/'+REL)).encode())
 for rel,row in prior['files'].items():
  assert identity((PREVIOUS/rel).read_bytes())==row
  if rel!=REL:assert identity((REPO/rel).read_bytes())==row,rel
 for path,row in prior['external_files'].items():
  p=pathlib.Path(path);assert identity(p.read_bytes())==row;assert identity((NEW/p.relative_to(OLD)).read_bytes())==row
 assert run('parent-status-after',['git','status','--porcelain=v1','-z'],PREVIOUS)==old_status
 pub_after=dict(head=run('publisher-head-after',['git','rev-parse','HEAD']).decode().strip(),status=run('publisher-status-after',['git','status','--porcelain=v1','-z']).hex());assert pub_after==pub_before
 freeze=copy.deepcopy(prior);freeze['schema']='hepta.progress-tail-cold-table.integration-freeze.v4';freeze['repository']=str(REPO);freeze['parent_freeze']=fid(fp)
 freeze['files'][REL]=identity(final)
 freeze['external_files']={str(NEW/pathlib.Path(p).relative_to(OLD)):r for p,r in prior['external_files'].items()}
 freeze['all_inputs']=[dict(scope='repository',relative_path=rel,path=str(REPO/rel),**row) for rel,row in freeze['files'].items()]+[dict(scope='frozen-qualification-and-revision',path=p,**row) for p,row in freeze['external_files'].items()]
 assert len(freeze['all_inputs'])==210
 for key in ('qualification_source_directory','qualification_entry'):
  freeze[key]=str(NEW/pathlib.Path(prior[key]).relative_to(OLD))
 for key in ('qualification_source_freeze','test_revision','original_test','revised_test_before_format'):
  freeze[key]=fid(NEW/pathlib.Path(prior[key]['path']).relative_to(OLD))
 freeze.update(integration_diff=fid(NEW/'FINAL_REVISION_V4.patch'),format_diff=fid(NEW/'FORMAT.diff'),preparation_wrapper=fid(NEW/'SOURCE_PREPARE_WRAPPER.py'),expected_combined_tests=123,compile_count=0,test_count=0,native_calls=0,scientific_execution_count=0,scope='V4 only isolates the existing loaded-test observation record on a new line and reports complete captured stdout on a missing record. Production and cold scientific algorithms are unchanged. Prior stdout-prefix attribution remains an inference because the V3 failing test did not preserve child stdout.',prior_build_failure=dict(directory=str(OLD/'build_gates_v1'),final_gate=fid(OLD/'build_gates_v1/FINAL_GATE_RECEIPT.json'),test_receipt=fid(OLD/'build_gates_v1/just-test.receipt.json'),automatic_attempts=2,manual_retry_count=0),legacy_test_revision=dict(path=REL,before=identity(old),after=identity(final),original=fid(NEW/'source_history/loaded_tests_v3.rs'),exact_diff=fid(NEW/'FINAL_REVISION_V4.patch'),required_affinity_count=1))
 newfp=NEW/'INTEGRATION_SOURCE_FREEZE_V4.json';js(newfp,freeze)
 receipt.update(all_passed=True,source_freeze=fid(newfp),repository=str(REPO),total_input_count=210,original_test=identity(old),updated_test=identity(final),source_delta_paths=[REL],formatter_changed_paths=changed,exact_diff=fid(NEW/'FINAL_REVISION_V4.patch'),format_diff=fid(NEW/'FORMAT.diff'),parent_unchanged=True,publisher_unchanged=True,publisher_head=pub_before['head'],required_build_affinity_count=1)
except BaseException as e:
 receipt.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc());raise
finally:
 receipt['commands']=commands;js(NEW/'PREPARE_FORMAT_RECEIPT.json',receipt)
 if receipt['all_passed']:print(json.dumps({k:v for k,v in receipt.items() if k!='commands'}|{'receipt':fid(NEW/'PREPARE_FORMAT_RECEIPT.json')},sort_keys=True))
