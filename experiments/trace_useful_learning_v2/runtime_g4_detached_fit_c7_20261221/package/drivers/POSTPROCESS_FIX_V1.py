import os,pathlib,json,hashlib,subprocess,time,resource,sys,shutil
root=pathlib.Path('/private/tmp/hepta-g4-detached-fit-d01ae8c518bc-v1')
src=root/'source';out=root/'postprocess-v1'
if out.exists():raise RuntimeError('create-only postprocess directory exists')
out.mkdir()
def sha(b):return hashlib.sha256(b).hexdigest()
def write_json(name,obj): (out/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
manifest_bytes=(root/'candidate-v1/FULL_SOURCE_MANIFEST.json').read_bytes()
if sha(manifest_bytes)!='19a3948b94b6d226ae0342f8414e2624b374e8a0e58282a0a2c7d5eb5e9bb861':raise RuntimeError('candidate manifest changed')
manifest=json.loads(manifest_bytes);candidate='78df3b5822e940f13915b94207893fc962990307'
def content(e):
 p=src/e['path'];return os.fsencode(os.readlink(p)) if e['mode']=='120000' else p.read_bytes()
def changes():
 return [e for e in manifest['files'] if len(content(e))!=e['bytes'] or sha(content(e))!=e['sha256']]
if changes():raise RuntimeError('source differs from tested candidate')
gate=json.loads((root/'gate-attempt1/RESULT.json').read_bytes())
if gate['exit_code']!=0 or gate['source_changes'] or not gate['functional_pass']:raise RuntimeError('complete gate not qualified')
if not (root/'target-c7c-rust196-main').is_dir():raise RuntimeError('tested target unavailable; do not reconstruct')
markers=[str(p) for base in [root,src] for p in base.glob('GENERATED*')]
if markers:raise RuntimeError('new retirement/resource marker: '+repr(markers))
env=dict(os.environ);env.update(json.loads((root/'gate-attempt1/START.json').read_bytes())['env_overrides'])
base='f7162525989ee215fa4ba4c62c38a6691bef83f8'
def git(args):return subprocess.check_output(['git']+args,cwd=src,env=env)
if git(['rev-parse',base+'^{tree}']).decode().strip()!='185e8a7bfa6df822e00f41c2338d381555f12823':raise RuntimeError('format base changed')
paths=git(['diff','--name-only',base,'--']).decode().splitlines()
for path in paths:
 p=src/path
 if p.is_file():
  q=out/'before-fix'/path;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
(out/'TESTED_FULL_SOURCE_MANIFEST.json').write_bytes(manifest_bytes)
write_json('BEFORE_FIX.json',{'tree':candidate,'codex_tree':'5e9c14e4d69af3fada3145310e8d8f8656501aec','format_base_commit':base,'format_base_tree':'185e8a7bfa6df822e00f41c2338d381555f12823','planned_format_paths':paths,'scope':'C7B and C7.3, plus already-formatted C7.2; local identity only'})
command=['/usr/bin/nice','-n','19','/opt/homebrew/bin/just','fix','-p','codex-hepta-agentd','--locked','--offline']
start={'schema':'hepta.c7c.fix-start.v1','command':command,'cwd':str(src/'codex-rs'),'env_overrides':json.loads((root/'gate-attempt1/START.json').read_bytes())['env_overrides'],'markers':markers,'start_unix_ns':time.time_ns(),'disk_free_bytes':shutil.disk_usage(root).free}
write_json('FIX_START.json',start);print(json.dumps(start),flush=True)
t=time.monotonic();usage0=resource.getrusage(resource.RUSAGE_CHILDREN)
with (out/'fix.log').open('xb') as log:
 p=subprocess.Popen(command,cwd=src/'codex-rs',env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 while True:
  b=p.stdout.read(4096)
  if not b:break
  log.write(b);log.flush();sys.stdout.buffer.write(b);sys.stdout.buffer.flush()
 rc=p.wait();log.flush();os.fsync(log.fileno())
usage1=resource.getrusage(resource.RUSAGE_CHILDREN);delta=changes()
records=[]
for e in delta:
 path=e['path'];before=subprocess.check_output(['git','cat-file','blob',e['blob']],cwd=src,env=env);after=content(e)
 for folder,data in [('fix-before',before),('fix-after',after)]:
  q=out/folder/path;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data)
 records.append({'path':path,'before_sha256':sha(before),'after_sha256':sha(after),'before_bytes':len(before),'after_bytes':len(after),'in_planned_scope':path in paths})
patch=git(['diff','--binary',candidate,'--']);(out/'fix.patch').write_bytes(patch)
result={'schema':'hepta.c7c.fix-result.v1','exit_code':rc,'wall_seconds':time.monotonic()-t,'child_user_cpu_seconds':usage1.ru_utime-usage0.ru_utime,'child_system_cpu_seconds':usage1.ru_stime-usage0.ru_stime,'changes':records,'patch_sha256':sha(patch),'patch_bytes':len(patch),'log_sha256':sha((out/'fix.log').read_bytes()),'log_bytes':(out/'fix.log').stat().st_size,'end_unix_ns':time.time_ns(),'functional_tests_rerun':False}
write_json('FIX_RESULT.json',result);print(json.dumps(result),flush=True);sys.exit(rc)
