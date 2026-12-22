import os,pathlib,json,hashlib,subprocess,time,sys,shutil
root=pathlib.Path('/private/tmp/hepta-g4-detached-fit-d01ae8c518bc-v1');src=root/'source';out=root/'postprocess-v1'
def sha(b):return hashlib.sha256(b).hexdigest()
def write(name,obj):
 with (out/name).open('x') as f:f.write(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
fix=json.loads((out/'FIX_RESULT.json').read_bytes())
if fix['exit_code']!=0:raise RuntimeError('fix did not pass')
if any(not x['in_planned_scope'] for x in fix['changes']) and not (out/'RESTORED_UNRELATED_FIX.json').exists():raise RuntimeError('unreviewed unrelated fix')
if (out/'FORMAT_START.json').exists():raise RuntimeError('create-only format event already exists')
env=dict(os.environ);env.update(json.loads((root/'gate-attempt1/START.json').read_bytes())['env_overrides'])
base='f7162525989ee215fa4ba4c62c38a6691bef83f8'
manifest=json.loads((root/'candidate-v1/FULL_SOURCE_MANIFEST.json').read_bytes())
def git(args):return subprocess.check_output(['git']+args,cwd=src,env=env)
if git(['rev-parse',base+'^{tree}']).decode().strip()!='185e8a7bfa6df822e00f41c2338d381555f12823':raise RuntimeError('local format base changed')
paths=git(['diff','--name-only',base,'--']).decode().splitlines()
before={}
for e in manifest['files']:
 p=src/e['path'];b=os.fsencode(os.readlink(p)) if e['mode']=='120000' else p.read_bytes();before[e['path']]={'bytes':len(b),'sha256':sha(b)}
for path in paths:
 p=src/path
 if p.is_file():
  q=out/'before-format'/path;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
command=['/usr/bin/nice','-n','19','/opt/homebrew/bin/just','fmt','--base',base]
start={'schema':'hepta.c7c.format-start.v1','command':command,'cwd':str(src/'codex-rs'),'format_base_local_commit':base,'format_base_tree':'185e8a7bfa6df822e00f41c2338d381555f12823','paths':paths,'env_overrides':json.loads((root/'gate-attempt1/START.json').read_bytes())['env_overrides'],'start_unix_ns':time.time_ns(),'git_status_before':git(['status','--porcelain=v1']).decode()}
write('FORMAT_START.json',start);print(json.dumps(start),flush=True);t=time.monotonic()
with (out/'format.log').open('xb') as log:
 p=subprocess.Popen(command,cwd=src/'codex-rs',env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 while True:
  b=p.stdout.read(4096)
  if not b:break
  log.write(b);log.flush();sys.stdout.buffer.write(b);sys.stdout.buffer.flush()
 rc=p.wait();log.flush();os.fsync(log.fileno())
records=[];chunks=[]
import difflib
for e in manifest['files']:
 path=e['path'];p=src/path;b=os.fsencode(os.readlink(p)) if e['mode']=='120000' else p.read_bytes()
 if sha(b)==before[path]['sha256'] and len(b)==before[path]['bytes']:continue
 if path not in paths:raise RuntimeError('formatter touched unexpected path: '+path)
 q=out/'after-format'/path;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
 old=(out/'before-format'/path).read_bytes()
 chunks.extend(difflib.unified_diff(old.decode().splitlines(True),b.decode().splitlines(True),fromfile='a/'+path,tofile='b/'+path))
 records.append({'path':path,'before_sha256':sha(old),'after_sha256':sha(b),'before_bytes':len(old),'after_bytes':len(b)})
patch=''.join(chunks).encode();(out/'format.patch').write_bytes(patch)
result={'schema':'hepta.c7c.format-result.v1','exit_code':rc,'wall_seconds':time.monotonic()-t,'changes':records,'patch_sha256':sha(patch),'patch_bytes':len(patch),'log_sha256':sha((out/'format.log').read_bytes()),'log_bytes':(out/'format.log').stat().st_size,'end_unix_ns':time.time_ns(),'functional_tests_rerun':False}
write('FORMAT_RESULT.json',result);print(json.dumps(result),flush=True);sys.exit(rc)
