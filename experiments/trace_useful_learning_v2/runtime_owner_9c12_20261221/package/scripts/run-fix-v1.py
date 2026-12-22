import os,pathlib,hashlib,json,subprocess,resource,time,sys,difflib
R=pathlib.Path('/private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc');S=R/'source';O=R/'fix-v1';O.mkdir()
M=R/'gate-source-attempt3/FULL_SOURCE_MANIFEST.json';m=json.loads(M.read_bytes())
result=json.loads((R/'gate-attempt3/RESULT.json').read_bytes());assert result['exit_code']==0 and not result['source_mismatches']
def data(p):return os.readlink(p).encode() if p.is_symlink() else p.read_bytes()
assert all(hashlib.sha256(data(S/v['path'])).hexdigest()==v['sha256'] for v in m['files'])
e=dict(os.environ,PATH='/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin',RUSTUP_TOOLCHAIN='1.96.0',CARGO_BUILD_JOBS='2',CARGO_TARGET_DIR=str(R/'target-9c-rust196-main'),CARGO_NET_OFFLINE='true',TMPDIR=str(R/'tmp-9c-main'),TMP=str(R/'tmp-9c-main'),TEMP=str(R/'tmp-9c-main'))
cmd=['/opt/homebrew/bin/just','fix','-p','codex-hepta-agentd','--locked','--offline']
start=time.time();before=resource.getrusage(resource.RUSAGE_CHILDREN)
record={'command':cmd,'source_tree':m['tree'],'source_manifest_sha256':hashlib.sha256(M.read_bytes()).hexdigest(),'start_unix':start,'environment':{k:e.get(k) for k in ['PATH','RUSTUP_TOOLCHAIN','CARGO_BUILD_JOBS','CARGO_TARGET_DIR','CARGO_NET_OFFLINE','TMPDIR','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','CARGO_INCREMENTAL']}}
(O/'START.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record),flush=True)
with (O/'fix.log').open('wb') as f:
 rc=subprocess.run(cmd,cwd=S/'codex-rs',env=e,stdout=f,stderr=subprocess.STDOUT).returncode
after=resource.getrusage(resource.RUSAGE_CHILDREN);changed=[];patch=[]
for v in m['files']:
 p=S/v['path'];buf=data(p);sha=hashlib.sha256(buf).hexdigest()
 if sha!=v['sha256']:
  old=subprocess.check_output(['/usr/bin/git','show',m['tree']+':'+v['path']],cwd=S)
  assert hashlib.sha256(old).hexdigest()==v['sha256']
  for side,b in [('before',old),('after',buf)]:
   q=O/side/v['path'];q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
  patch.extend(difflib.unified_diff(old.decode().splitlines(True),buf.decode().splitlines(True),fromfile='a/'+v['path'],tofile='b/'+v['path']))
  changed.append({'path':v['path'],'before_sha256':v['sha256'],'after_sha256':sha})
raw=''.join(patch).encode();(O/'clippy-generated.patch').write_bytes(raw)
log=(O/'fix.log').read_bytes()
record.update(exit_code=rc,wall_seconds=time.time()-start,child_user_cpu_seconds=after.ru_utime-before.ru_utime,child_system_cpu_seconds=after.ru_stime-before.ru_stime,child_maxrss_bytes_darwin=after.ru_maxrss,changed=changed,patch_sha256=hashlib.sha256(raw).hexdigest(),log_sha256=hashlib.sha256(log).hexdigest(),log_bytes=len(log))
(O/'RESULT.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record),flush=True);print(log[-12000:].decode(errors='replace'),flush=True);sys.exit(rc)
