python3 -u - <<'PY'
from pathlib import Path
import hashlib,json,os,shutil,subprocess,tarfile,time
root=Path('/home/qian-qi/hepta-circuit-terminal-integration-17dd-source')
seed=Path('/home/qian-qi/hepta-cell-preflight-17dd-source')
qual=Path('/home/qian-qi/circuit-terminal-integration-17dd-evidence')
archive=Path('/home/qian-qi/circuit-terminal-inputs-17dd.tar.gz')
sha='8cc7683c25055542ffbdde625eea18d3bb8bf45890890daef6639405da077279'
base='976a066054d7ced46319d8a3d60373b250a46859'
assert hashlib.sha256(archive.read_bytes()).hexdigest()==sha
assert not root.exists() and not qual.exists()
assert shutil.disk_usage(seed).free>8*1024**3
qual.mkdir()
env=os.environ.copy()
env.update({'PATH':'/home/qian-qi/.cargo/bin:'+env.get('PATH',''),'CARGO_TARGET_DIR':'/home/qian-qi/hepta-circuit-recovery-17dd-target','CARGO_BUILD_JOBS':'2','CARGO_INCREMENTAL':'0','CARGO_PROFILE_DEV_DEBUG':'0'})
receipt={'base':base,'assembled_source_commit':'84b22af0a8c00ea1e8f85a9c337a02cb07eb3a70','main_replay_source':'5cc8d01c1dd5f5db0b0672222de42b30f725a972','input_archive_sha256':sha,'qualified_scope':'Automation overlay only; no new Agentd qualification','build_jobs':2,'test_threads':2,'results':[],'original_unknown_finish_redispatched':False}
def save():
 (qual/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
def run(name,args,cwd):
 start=time.monotonic_ns();receipt['running']={'name':name,'command':args};save()
 with (qual/(name+'.stdout.log')).open('wb') as out,(qual/(name+'.stderr.log')).open('wb') as err:
  code=subprocess.run(args,cwd=cwd,env=env,stdout=out,stderr=err).returncode
 item={'name':name,'command':args,'exit_code':code,'elapsed_ns':time.monotonic_ns()-start}
 receipt['results'].append(item);receipt.pop('running',None);save();print(json.dumps(item),flush=True)
 return code
for name,args,cwd in [
 ('worktree',['git','worktree','add','--no-checkout','--detach',str(root),base],seed),
 ('sparse',['git','sparse-checkout','set','--cone','codex-rs','scripts','patches','bazel','docs/modules'],root),
 ('checkout',['git','checkout','--detach',base],root)
]:
 code=run(name,args,cwd)
 if code:raise SystemExit(code)
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()==base
with tarfile.open(archive) as source:
 for item in source.getmembers():
  assert item.isfile() and not item.name.startswith('/') and '..' not in Path(item.name).parts
  assert item.name.startswith('codex-rs/hepta-automation/') or item.name=='input-manifest.json'
 source.extractall(root,filter='data')
inputs=json.loads((root/'input-manifest.json').read_text())
for rel,expected in inputs['files'].items():
 raw=(root/rel).read_bytes();assert len(raw)==expected['bytes'] and hashlib.sha256(raw).hexdigest()==expected['sha256'],rel
(qual/'input-manifest.json').write_bytes((root/'input-manifest.json').read_bytes())
def manifest():
 paths=set(subprocess.check_output(['git','ls-files'],cwd=root,text=True).splitlines())|set(inputs['files'])
 result={}
 for rel in sorted(paths):
  path=root/rel
  if path.is_file() and not rel.startswith('qualification/'):
   with path.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
   result[rel]={'bytes':path.stat().st_size,'sha256':digest}
 return result
code=run('pretest-fmt',['just','fmt'],root/'codex-rs')
if code:raise SystemExit(code)
before=manifest()
(qual/'source-manifest.json').write_text(json.dumps(before,sort_keys=True,indent=2)+'\n')
receipt['source_inventory_files']=len(before);receipt['source_inventory_sha256']=hashlib.sha256((qual/'source-manifest.json').read_bytes()).hexdigest()
for rel in inputs['files']:
 dest=qual/'tested-source'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((root/rel).read_bytes())
code=run('automation-package',['just','test','-p','codex-hepta-automation','--offline','--test-threads','2'],root/'codex-rs')
after_test=manifest();receipt['source_unchanged_during_test']=before==after_test;save()
if code==0 and before==after_test:
 code=run('final-fix',['just','fix','-p','codex-hepta-automation','--offline'],root/'codex-rs')
 if code==0:code=run('final-fmt',['just','fmt'],root/'codex-rs')
after=manifest()
receipt['final_source_matches_tested']=before==after
receipt['final_source_delta']=[p for p in before.keys()|after.keys() if before.get(p)!=after.get(p)]
receipt['tests_after_final_fix_or_fmt']=False;receipt['exit_code']=code;save()
(qual/'final-source-manifest.json').write_text(json.dumps(after,sort_keys=True,indent=2)+'\n')
for rel in inputs['files']:
 dest=qual/'final-source'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((root/rel).read_bytes())
output=Path('/home/qian-qi/circuit-terminal-integration-qualified-17dd.tar.gz')
assert not output.exists()
with tarfile.open(output,'w:gz') as target:target.add(qual,arcname='circuit-terminal-integration-17dd')
print(json.dumps({'archive':str(output),'bytes':output.stat().st_size,'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'exit_code':code,'source_unchanged':before==after}),flush=True)
raise SystemExit(code if code else (0 if before==after_test else 1))
PY
