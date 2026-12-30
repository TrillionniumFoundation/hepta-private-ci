import difflib,hashlib,json,os,pathlib,shutil,subprocess,sys,time,traceback
ROOT=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust');C=ROOT/'continuation-20261229'
BASE_DIR=C/'rust_macro_stochastic_integration_candidate_v1';BASE_REPO=BASE_DIR/'repo'
SOURCE=C/'progress_tail_cold_table_source_v2';OUT=C/'rust_progress_tail_cold_table_candidate_v2';REPO=OUT/'repo'
PUB=ROOT/'publication-main-20261229-v4';BASE='28cb55193e2fb9373c293635dd464d9910f3790b'
LIB='codex-rs/hepta-bellman-operator/src/lib.rs'
assert not OUT.exists();OUT.mkdir();(OUT/'command_logs').mkdir()
commands=[];receipt={'schema':'hepta.progress-tail-cold-table.prepare-format.v2','all_passed':False,'compile_count':0,'test_count':0,'native_calls':0,'scientific_execution_count':0}
def identity(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
def fid(p):return dict(path=str(p),**identity(p.read_bytes()))
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def js(p,v):put(p,(json.dumps(v,sort_keys=True,indent=2)+'\n').encode())
def run(label,args,cwd=PUB,data=None,timeout=120):
 start=time.monotonic();x=subprocess.run(args,cwd=cwd,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,env={**os.environ,'GIT_TERMINAL_PROMPT':'0','PYTHONDONTWRITEBYTECODE':'1','CARGO_BUILD_JOBS':'3'})
 put(OUT/'command_logs'/(label+'.stdout.log'),x.stdout);put(OUT/'command_logs'/(label+'.stderr.log'),x.stderr)
 commands.append(dict(label=label,argv=args,cwd=str(cwd),exit_code=x.returncode,elapsed_seconds=time.monotonic()-start,stdout=identity(x.stdout),stderr=identity(x.stderr)))
 assert x.returncode==0,(label,x.returncode,x.stderr.decode(errors='replace')[-4000:])
 return x.stdout
wrapper_source=sys.stdin.read()
put(OUT/'SOURCE_PREPARE_WRAPPER.py',wrapper_source.encode())
receipt['wrapper']=fid(OUT/'SOURCE_PREPARE_WRAPPER.py')
try:
 assert shutil.disk_usage(C).free>2*1024**3
 fpath=BASE_DIR/'INTEGRATION_SOURCE_FREEZE_V1.json'
 assert fid(fpath)['sha256']=='85116e5f3354cd80bf8092d27424a1ad3d4e02f46527f6f1ecc0022255fdc0b9'
 base=json.loads(fpath.read_text());assert len(base['files'])==172
 originals={}
 for rel,row in base['files'].items():
  q=BASE_REPO/rel;actual=identity(q.read_bytes());assert actual['bytes']==row['bytes'] and actual['sha256']==row['sha256'],rel
  originals[rel]=actual
 candidate=json.loads((SOURCE/'SOURCE_CANDIDATE_V2.json').read_text())
 assert candidate['schema']=='hepta.progress-tail-cold-table-source-candidate.v2'
 for row in candidate['files']:
  q=SOURCE/row['path'];assert fid(q)['bytes']==row['bytes'] and fid(q)['sha256']==row['sha256'],q
  put(OUT/'original_source_snapshot'/row['path'],q.read_bytes())
 put(OUT/'original_source_snapshot/SOURCE_CANDIDATE_V2.json',(SOURCE/'SOURCE_CANDIDATE_V2.json').read_bytes())
 dep=json.loads((SOURCE/'QUALIFIED_DEPENDENCIES_V1.json').read_text())
 for row in dep['source_artifacts'].values():
  q=pathlib.Path(row['path']);assert fid(q)['bytes']==row['bytes'] and fid(q)['sha256']==row['sha256'],q
 source_before={str(SOURCE/r['path']):fid(SOURCE/r['path']) for r in candidate['files']}
 source_before[str(SOURCE/'SOURCE_CANDIDATE_V2.json')]=fid(SOURCE/'SOURCE_CANDIDATE_V2.json')
 pub_before=dict(head=run('publisher-head-before',['git','rev-parse','HEAD']).decode().strip(),status=run('publisher-status-before',['git','status','--porcelain=v1','-z']).hex())
 assert not bytes.fromhex(pub_before['status'])
 assert run('base-head',['git','rev-parse','HEAD'],BASE_REPO).decode().strip()==BASE
 base_status=run('base-status-before',['git','status','--porcelain=v1','-z'],BASE_REPO)
 run('base-ancestor',['git','merge-base','--is-ancestor',BASE,pub_before['head']])
 run('create-worktree',['git','worktree','add','--detach','--no-checkout',str(REPO),BASE])
 run('read-tree',['git','read-tree','HEAD'],REPO)
 tracked=run('tracked-paths',['git','ls-files','-z'],REPO).split(b'\0')
 ref=run('base-active-index',['git','ls-files','-v','-z'],BASE_REPO).split(b'\0')
 active={v[2:] for v in ref if v and v[:1].upper()!=b'S'}
 keep={q for q in tracked if q and (q in active or q.startswith(b'codex-rs/') or q.startswith(b'scripts/'))}
 skip=[q for q in tracked if q and q not in keep]
 run('skip-unneeded',['git','update-index','--skip-worktree','-z','--stdin'],REPO,b'\0'.join(skip)+b'\0')
 run('materialize-baseline',['git','checkout-index','--all'],REPO,timeout=240)
 for rel,row in originals.items():
  q=REPO/rel;b=(BASE_REPO/rel).read_bytes()
  if q.exists() and identity(q.read_bytes())!=row:
   assert rel==LIB,(rel,'unexpected materialized parent disagreement')
   q.write_bytes(b)
  elif not q.exists():q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
  assert identity(q.read_bytes())==row
 destinations={
 'progress_tail_table_ndu.rs':'codex-rs/hepta-bellman-operator/src/progress_tail_table_ndu.rs',
 'progress_tail_table_numeric.rs':'codex-rs/hepta-bellman-operator/src/progress_tail_table_numeric.rs',
 'progress_tail_table_ndu_probe.rs':'codex-rs/hepta-bellman-operator/examples/progress_tail_table_ndu_probe.rs'}
 pinned={'progress_tail_table_ndu.rs':'6cdfd8ca92127436100bef1e8219a4afaea68638f71d4b5b2b5e801d7a5f5eb9','progress_tail_table_numeric.rs':'7bb8f124e16bbeac29d165d0a1eb69d52325787fb5886f1e31fc7d93b9121497','progress_tail_table_ndu_probe.rs':'7880a5bbb06cf8a5bd5602a8ac84073abcc4f60c7c2520737f73499c3ae1316b'}
 for name,rel in destinations.items():
  b=(SOURCE/name).read_bytes();assert identity(b)['sha256']==pinned[name];put(REPO/rel,b)
 base_lib=(BASE_REPO/LIB).read_bytes();assert identity(base_lib)['sha256']=='fcebf7fce08fb101a4065c0a3418d56d60723224f5f27c6ea71b75434e118758'
 new=base_lib.decode();assert new.count('mod progress_tail_ndu;\n')==1 and 'mod progress_tail_table_ndu;' not in new
 new=new.replace('mod progress_tail_ndu;\n','mod progress_tail_ndu;\nmod progress_tail_table_ndu;\n',1)
 anchor='pub use progress_tail_ndu::solve_progress_tail_ndu_tsv_controlled_v1;\n'
 assert new.count(anchor)==1
 exports=['ProgressTailTableErrorV1','ProgressTailTablePlanV1','ProgressTailTableStatsV1','solve_progress_tail_table_ndu_tsv_controlled_v1']
 new=new.replace(anchor,anchor+''.join('pub use progress_tail_table_ndu::'+name+';\n' for name in exports),1)
 (REPO/LIB).write_text(new);put(OUT/'before_integration_lib.rs',base_lib)
 put(OUT/'INTEGRATION.diff',''.join(difflib.unified_diff(base_lib.decode().splitlines(True),new.splitlines(True),fromfile='qualified/lib.rs',tofile='integrated/lib.rs')).encode())
 formatted_paths=[LIB,*destinations.values()]
 preformat={rel:(REPO/rel).read_bytes() for rel in formatted_paths}
 for rel,b in preformat.items():put(OUT/'preformat_source'/rel,b)
 rust_before={q.relative_to(REPO).as_posix():identity(q.read_bytes()) for q in REPO.rglob('*.rs') if q.is_file()}
 run('just-fmt',['/home/qian-qi/.cargo/bin/just','fmt'],REPO/'codex-rs',timeout=240)
 rust_after={q.relative_to(REPO).as_posix():identity(q.read_bytes()) for q in REPO.rglob('*.rs') if q.is_file()}
 assert rust_before.keys()==rust_after.keys()
 changed=[rel for rel in rust_before if rust_before[rel]!=rust_after[rel]]
 assert set(changed)<=set(formatted_paths),changed
 diffs=''.join(''.join(difflib.unified_diff(preformat[rel].decode().splitlines(True),(REPO/rel).read_text().splitlines(True),fromfile='before-format/'+rel,tofile='after-format/'+rel)) for rel in formatted_paths)
 put(OUT/'FORMAT.diff',diffs.encode())
 for rel,row in originals.items():
  assert identity((BASE_REPO/rel).read_bytes())==row,('original mutated',rel)
  if rel!=LIB:assert identity((REPO/rel).read_bytes())==row,('inherited changed',rel)
 for q,row in source_before.items():assert fid(pathlib.Path(q))==row
 for line in base_lib.decode().splitlines():
  if 'progress_tail_ndu' in line or 'stochastic_finite_ndu' in line:assert line in (REPO/LIB).read_text()
 pub_after=dict(head=run('publisher-head-after',['git','rev-parse','HEAD']).decode().strip(),status=run('publisher-status-after',['git','status','--porcelain=v1','-z']).hex())
 assert pub_before==pub_after
 assert run('base-status-after',['git','status','--porcelain=v1','-z'],BASE_REPO)==base_status
 stage={rel:identity((REPO/rel).read_bytes()) for rel in formatted_paths}
 all_files={**originals,**stage}
 assert len(all_files)==175
 freeze=dict(schema='hepta.progress-tail-cold-table.integration-freeze.v2',repository=str(REPO),base_commit=BASE,source_parent=fid(fpath),preparation_wrapper=fid(OUT/'SOURCE_PREPARE_WRAPPER.py'),candidate=fid(SOURCE/'SOURCE_CANDIDATE_V2.json'),original_candidate_snapshot=str(OUT/'original_source_snapshot'),files=all_files,stage_files=stage,inherited_count=171,inherited_sources_unchanged=True,source_input_identities=source_before,integration_diff=fid(OUT/'INTEGRATION.diff'),format_diff=fid(OUT/'FORMAT.diff'),scope='Only three reviewed Rust files and five lib declaration lines integrated and formatted. New tests, codec and scientific protocol pending; no scientific or build gate is approved by this freeze.',tests_pending=True,compile_count=0,test_count=0,native_calls=0,scientific_execution_count=0,future_independent_target_required=True)
 fp=OUT/'INTEGRATION_SOURCE_FREEZE_V2.json';js(fp,freeze)
 receipt.update(all_passed=True,repository=str(REPO),base_commit=BASE,publication_head=pub_before['head'],source_freeze=fid(fp),source_count=len(all_files),stage=stage,formatter_changed_paths=changed,rust_files_hashed=len(rust_before),all_original_inputs_unchanged=True,publisher_head_status_unchanged=True,base_worktree_unchanged=True,integration_diff=fid(OUT/'INTEGRATION.diff'),format_diff=fid(OUT/'FORMAT.diff'))
except BaseException as e:
 receipt.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc())
 raise
finally:
 receipt['commands']=commands
 js(OUT/'PREPARE_FORMAT_RECEIPT.json',receipt)
 if receipt['all_passed']:print(json.dumps({k:v for k,v in receipt.items() if k!='commands'}|{'receipt':fid(OUT/'PREPARE_FORMAT_RECEIPT.json')},sort_keys=True))
