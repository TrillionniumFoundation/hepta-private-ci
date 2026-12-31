import difflib,hashlib,json,os,pathlib,re,shutil,subprocess,sys,time,traceback
ROOT=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust');C=ROOT/'continuation-20261229'
BASE_DIR=C/'rust_progress_tail_cold_table_candidate_v2';BASE_REPO=BASE_DIR/'repo'
Q=C/'progress_tail_cold_table_qualification_source_v1';REV=C/'progress_tail_cold_table_tests_revision_v3'
OUT=C/'rust_progress_tail_cold_table_candidate_v3';REPO=OUT/'repo';PUB=ROOT/'publication-main-20261229-v4'
BASE='28cb55193e2fb9373c293635dd464d9910f3790b'
LIB='codex-rs/hepta-bellman-operator/src/lib.rs'
CORE='codex-rs/hepta-bellman-operator/src/progress_tail_table_ndu.rs'
TEST='codex-rs/hepta-bellman-operator/src/progress_tail_table_tests.rs'
assert not OUT.exists();OUT.mkdir();(OUT/'command_logs').mkdir()
commands=[];receipt={'schema':'hepta.progress-tail-cold-table.prepare-format.v3','all_passed':False,'compile_count':0,'test_count':0,'native_calls':0,'scientific_execution_count':0}
def identity(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
def fid(p):return dict(path=str(p),**identity(p.read_bytes()))
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def js(p,v):put(p,(json.dumps(v,sort_keys=True,indent=2)+'\n').encode())
def run(label,args,cwd=PUB,data=None,timeout=120):
 begin=time.monotonic()
 x=subprocess.run(args,cwd=cwd,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,env={**os.environ,'GIT_TERMINAL_PROMPT':'0','PYTHONDONTWRITEBYTECODE':'1','CARGO_BUILD_JOBS':'3'})
 put(OUT/'command_logs'/(label+'.stdout.log'),x.stdout);put(OUT/'command_logs'/(label+'.stderr.log'),x.stderr)
 commands.append(dict(label=label,argv=args,cwd=str(cwd),exit_code=x.returncode,elapsed_seconds=time.monotonic()-begin,stdout=identity(x.stdout),stderr=identity(x.stderr)))
 assert x.returncode==0,(label,x.returncode,x.stderr.decode(errors='replace')[-4000:])
 return x.stdout
wrapper_source=sys.stdin.read();put(OUT/'SOURCE_PREPARE_WRAPPER.py',wrapper_source.encode());receipt['wrapper']=fid(OUT/'SOURCE_PREPARE_WRAPPER.py')
try:
 assert shutil.disk_usage(C).free>2*1024**3
 parent_path=BASE_DIR/'INTEGRATION_SOURCE_FREEZE_V2.json'
 assert fid(parent_path)['sha256']=='5ac4defd79f607cac477c41e1faa831b03d99d382975299552eb67ec71d49ec5'
 parent=json.loads(parent_path.read_bytes());assert len(parent['files'])==175
 originals={}
 for rel,row in parent['files'].items():
  actual=identity((BASE_REPO/rel).read_bytes());assert actual['bytes']==row['bytes'] and actual['sha256']==row['sha256'],rel
  originals[rel]=actual
 qpath=Q/'SOURCE_FREEZE_V1.json'
 assert fid(qpath)['sha256']=='68503a4a01260bb5572fada3478d0fbe29b7b391bbc1e1dcf6a2f711f8891486'
 qual=json.loads(qpath.read_bytes());assert len(qual['files'])==26
 qrows={}
 for row in qual['files']:
  name=row['path'];assert pathlib.PurePosixPath(name).name==name
  b=(Q/name).read_bytes();a=identity(b);assert a['bytes']==row['bytes'] and a['sha256']==row['sha256'],name
  qrows[name]=a;put(OUT/'qualification_source'/name,b)
 for name in ['SOURCE_FREEZE_V1.json','QUALIFICATION_CANDIDATE_V1.json','SOURCE_LOCATIONS_V1.json']:
  b=(Q/name).read_bytes();qrows[name]=identity(b);put(OUT/'qualification_source'/name,b)
 assert len(qrows)==29
 revpath=REV/'SOURCE_REVISION_V3.json'
 assert fid(revpath)['sha256']=='05cf40d62ce0c65c700e94b703aacac4022ad51e0f1d4bb605dc949471369dab'
 revision=json.loads(revpath.read_bytes());assert revision['replacement_calls']==21 and revision['test_count']==6
 revrows={}
 for row in revision['files']:
  rel=row['path'];b=(REV/rel).read_bytes();a=identity(b)
  assert a['bytes']==row['bytes'] and a['sha256']==row['sha256'],rel
  revrows[rel]=a;put(OUT/'test_revision'/rel,b)
 put(OUT/'test_revision/SOURCE_REVISION_V3.json',revpath.read_bytes());revrows['SOURCE_REVISION_V3.json']=identity(revpath.read_bytes())
 original=(Q/'progress_tail_table_tests.rs').read_bytes();test=(REV/'progress_tail_table_tests.rs').read_bytes()
 assert identity(original)['sha256']=='4b5c5c7e864fde1629e788152484f32946ff4920ee562f2a7457b46e165118dc'
 assert identity(test)['sha256']=='8eb79420117cbe58916128d0a337bde450cd5ff235bd850a69635d6965fa8aad'
 assert original==(REV/'source_history/progress_tail_table_tests.rs').read_bytes()
 assert original.count(b'#[test]')==test.count(b'#[test]')==6
 assert not re.search(rb'\.(?:unwrap|unwrap_err|expect|expect_err)\s*\(',test) and b'#[allow' not in test
 assertion_lines=lambda b:[line.strip() for line in b.splitlines() if line.lstrip().startswith((b'assert!',b'assert_eq!',b'assert_ne!'))]
 assert assertion_lines(original)==assertion_lines(test)
 nums=lambda b:re.findall(rb'(?<![A-Za-z_])\d+(?:\.\d+)?(?:[eE][+-]?\d+)?',b)
 assert nums(original)==nums(test)
 cargo_text=(BASE_REPO/'codex-rs/Cargo.toml').read_text()
 assert 'unwrap_used = "deny"' in cargo_text and 'expect_used = "deny"' in cargo_text
 pub_before=dict(head=run('publisher-head-before',['git','rev-parse','HEAD']).decode().strip(),status=run('publisher-status-before',['git','status','--porcelain=v1','-z']).hex())
 assert not bytes.fromhex(pub_before['status'])
 assert run('base-head',['git','rev-parse','HEAD'],BASE_REPO).decode().strip()==BASE
 base_status=run('base-status-before',['git','status','--porcelain=v1','-z'],BASE_REPO)
 run('base-ancestor',['git','merge-base','--is-ancestor',BASE,pub_before['head']])
 run('create-worktree',['git','worktree','add','--detach','--no-checkout',str(REPO),BASE])
 run('read-tree',['git','read-tree','HEAD'],REPO)
 tracked=run('tracked-paths',['git','ls-files','-z'],REPO).split(b'\0')
 active={v[2:] for v in run('base-active-index',['git','ls-files','-v','-z'],BASE_REPO).split(b'\0') if v and v[:1].upper()!=b'S'}
 keep={v for v in tracked if v and (v in active or v.startswith(b'codex-rs/') or v.startswith(b'scripts/'))}
 skip=[v for v in tracked if v and v not in keep]
 run('skip-unneeded',['git','update-index','--skip-worktree','-z','--stdin'],REPO,b'\0'.join(skip)+b'\0')
 run('materialize-baseline',['git','checkout-index','--all'],REPO,timeout=240)
 for rel,row in originals.items():
  target=REPO/rel;b=(BASE_REPO/rel).read_bytes()
  if target.exists() and identity(target.read_bytes())!=row:
   assert rel==LIB,(rel,'unexpected baseline mismatch');target.write_bytes(b)
  elif not target.exists():target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
  assert identity(target.read_bytes())==row
 assert not (REPO/TEST).exists();put(REPO/TEST,test)
 core_before=(REPO/CORE).read_bytes();assert b'mod tests;' not in core_before
 core_after=core_before.rstrip()+b'\n\n#[cfg(test)]\n#[path = "progress_tail_table_tests.rs"]\nmod tests;\n'
 (REPO/CORE).write_bytes(core_after)
 put(OUT/'INTEGRATION.diff',''.join(difflib.unified_diff(core_before.decode().splitlines(True),core_after.decode().splitlines(True),fromfile='qualified-v2/'+CORE,tofile='integrated-v3/'+CORE)).encode())
 preformat={rel:(REPO/rel).read_bytes() for rel in (CORE,TEST)}
 for rel,b in preformat.items():put(OUT/'preformat_source'/rel,b)
 rust_before={p.relative_to(REPO).as_posix():identity(p.read_bytes()) for p in REPO.rglob('*.rs') if p.is_file()}
 run('just-fmt',['/home/qian-qi/.cargo/bin/just','fmt'],REPO/'codex-rs',timeout=240)
 rust_after={p.relative_to(REPO).as_posix():identity(p.read_bytes()) for p in REPO.rglob('*.rs') if p.is_file()}
 assert rust_before.keys()==rust_after.keys()
 changed=[rel for rel in rust_before if rust_before[rel]!=rust_after[rel]]
 assert set(changed)<=set(preformat),changed
 diff=''.join(''.join(difflib.unified_diff(preformat[rel].decode().splitlines(True),(REPO/rel).read_text().splitlines(True),fromfile='before-format/'+rel,tofile='after-format/'+rel)) for rel in preformat)
 put(OUT/'FORMAT.diff',diff.encode())
 for rel,row in originals.items():
  assert identity((BASE_REPO/rel).read_bytes())==row,('parent changed',rel)
  if rel!=CORE:assert identity((REPO/rel).read_bytes())==row,('inherited changed',rel)
 for name,row in qrows.items():
  assert identity((Q/name).read_bytes())==row and identity((OUT/'qualification_source'/name).read_bytes())==row,name
 for rel,row in revrows.items():
  assert identity((REV/rel).read_bytes())==row and identity((OUT/'test_revision'/rel).read_bytes())==row,rel
 assert run('base-status-after',['git','status','--porcelain=v1','-z'],BASE_REPO)==base_status
 pub_after=dict(head=run('publisher-head-after',['git','rev-parse','HEAD']).decode().strip(),status=run('publisher-status-after',['git','status','--porcelain=v1','-z']).hex())
 assert pub_after==pub_before
 files={**originals,CORE:identity((REPO/CORE).read_bytes()),TEST:identity((REPO/TEST).read_bytes())}
 assert len(files)==176
 external={str(OUT/'qualification_source'/n):row for n,row in qrows.items()}
 external.update({str(OUT/'test_revision'/n):row for n,row in revrows.items()})
 all_inputs=[dict(scope='repository',relative_path=rel,path=str(REPO/rel),**row) for rel,row in files.items()]+[dict(scope='frozen-qualification-and-revision',path=path,**row) for path,row in external.items()]
 assert len(all_inputs)==210
 freeze=dict(schema='hepta.progress-tail-cold-table.integration-freeze.v3',repository=str(REPO),base_commit=BASE,parent_freeze=fid(parent_path),files=files,repository_file_count=len(files),external_files=external,all_inputs=all_inputs,total_input_count=len(all_inputs),qualification_source_directory=str(OUT/'qualification_source'),qualification_source_freeze=fid(OUT/'qualification_source/SOURCE_FREEZE_V1.json'),qualification_entry=str(OUT/'qualification_source/qualify_cold.py'),qualification_source_is_unchanged_unformatted_snapshot=True,test_revision=fid(OUT/'test_revision/SOURCE_REVISION_V3.json'),original_test=fid(OUT/'test_revision/source_history/progress_tail_table_tests.rs'),revised_test_before_format=fid(OUT/'test_revision/progress_tail_table_tests.rs'),stage_files={rel:files[rel] for rel in [CORE,TEST,LIB]},inherited_count=174,inherited_sources_unchanged=True,integration_diff=fid(OUT/'INTEGRATION.diff'),format_diff=fid(OUT/'FORMAT.diff'),preparation_wrapper=fid(OUT/'SOURCE_PREPARE_WRAPPER.py'),assertions_and_numeric_tokens_unchanged=True,expected_new_tests=6,expected_combined_tests=123,compile_count=0,test_count=0,native_calls=0,scientific_execution_count=0,scope='Only frozen qualification copied outside the formatter tree and six lint-compliant tests integrated; first Cargo and scientific gates remain unexecuted and require final approval.',future_independent_target_required=True)
 fp=OUT/'INTEGRATION_SOURCE_FREEZE_V3.json';js(fp,freeze)
 receipt.update(all_passed=True,source_freeze=fid(fp),repository=str(REPO),repository_file_count=len(files),external_file_count=len(external),total_input_count=len(all_inputs),stage=freeze['stage_files'],qualification_source_freeze=freeze['qualification_source_freeze'],test_revision=freeze['test_revision'],rust_files_hashed=len(rust_before),formatter_changed_paths=changed,all_original_inputs_unchanged=True,parent_worktree_unchanged=True,publisher_head_status_unchanged=True,publication_head=pub_before['head'],integration_diff=fid(OUT/'INTEGRATION.diff'),format_diff=fid(OUT/'FORMAT.diff'))
except BaseException as e:
 receipt.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc())
 raise
finally:
 receipt['commands']=commands;js(OUT/'PREPARE_FORMAT_RECEIPT.json',receipt)
 if receipt['all_passed']:print(json.dumps({k:v for k,v in receipt.items() if k!='commands'}|{'receipt':fid(OUT/'PREPARE_FORMAT_RECEIPT.json')},sort_keys=True))
