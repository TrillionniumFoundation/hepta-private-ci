import os,pathlib,json,hashlib,subprocess,resource,time,sys
R=pathlib.Path('/private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc');S=R/'source';a=sys.argv[1]
assert a in ['attempt1','attempt2','attempt3','attempt4'];O=R/f'gate-{a}';O.mkdir()
M=R/f'gate-source-{a}'/'FULL_SOURCE_MANIFEST.json';m=json.loads(M.read_bytes())
def verify():
 return [v['path'] for v in m['files'] if hashlib.sha256(os.readlink(S/v['path']).encode() if (S/v['path']).is_symlink() else (S/v['path']).read_bytes()).hexdigest()!=v['sha256']]
assert not verify()
T=R/'target-9c-rust196-main'
if a=='attempt1':assert not T.exists()
assert not (R/'GENERATED_BUILD_OUTPUT_RETIRED_795c.json').exists()
tmp=R/'tmp-9c-main';tmp.mkdir(exist_ok=True,mode=0o700)
e=dict(os.environ,PATH='/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin',RUSTUP_TOOLCHAIN='1.96.0',CARGO_BUILD_JOBS='2',CARGO_TARGET_DIR=str(T),CARGO_NET_OFFLINE='true',TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp))
cmd=['/opt/homebrew/bin/just','test','-p','codex-hepta-agentd','--test','decision_replay_binding','--locked','--offline','--test-threads','2']
start=time.time();c=resource.getrusage(resource.RUSAGE_CHILDREN)
d={'attempt':a,'command':cmd,'manifest_sha256':hashlib.sha256(M.read_bytes()).hexdigest(),'tree':m['tree'],'codex_tree':m['codex_tree'],'source_count':len(m['files']),'start_unix':start,'environment':{k:e.get(k) for k in ['PATH','RUSTUP_TOOLCHAIN','CARGO_BUILD_JOBS','CARGO_TARGET_DIR','CARGO_NET_OFFLINE','TMPDIR','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','CARGO_BUILD_TARGET','CARGO_INCREMENTAL']},'scope':'new main 9C source; no retired Linux gate retry; unchanged normal just/nextest local profile'}
(O/'START.json').write_text(json.dumps(d,indent=2)+'\n');print(json.dumps(d),flush=True)
with (O/'gate.log').open('wb') as f:
 p=subprocess.Popen(cmd,cwd=S/'codex-rs',env=e,stdout=f,stderr=subprocess.STDOUT);(O/'CHILD.json').write_text(json.dumps({'pid':p.pid})+'\n');rc=p.wait()
u=resource.getrusage(resource.RUSAGE_CHILDREN);log=(O/'gate.log').read_bytes()
d.update(exit_code=rc,wall_seconds=time.time()-start,child_user_cpu_seconds=u.ru_utime-c.ru_utime,child_system_cpu_seconds=u.ru_stime-c.ru_stime,child_maxrss_bytes_darwin=u.ru_maxrss,source_mismatches=verify(),log_bytes=len(log),log_sha256=hashlib.sha256(log).hexdigest())
j=S/'codex-rs/target/nextest/local/junit.xml'
if j.is_file():
 b=j.read_bytes();(O/'junit.xml').write_bytes(b);d['junit_sha256']=hashlib.sha256(b).hexdigest()
(O/'RESULT.json').write_text(json.dumps(d,indent=2)+'\n');print(json.dumps(d),flush=True);print(log[-24000:].decode(errors='replace'),flush=True)
sys.exit(rc if rc else bool(d['source_mismatches']))
