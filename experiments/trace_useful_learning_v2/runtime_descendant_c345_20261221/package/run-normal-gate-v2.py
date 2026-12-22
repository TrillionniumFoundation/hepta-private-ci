import hashlib,json,os,pathlib,resource,subprocess,sys,time,re
R=pathlib.Path('/private/tmp/hepta-ridge-descendant-combination-d01ae8c518bc');S=R/'source'
attempt=sys.argv[1];suite=sys.argv[2]
assert suite in ['libs','agentd','agentd-build'] and re.fullmatch(suite+r'-attempt[1-9][0-9]*',attempt)
O=R/('gate-'+attempt);O.mkdir()
M=R/('gate-source-'+attempt)/'FULL_SOURCE_MANIFEST.json';m=json.loads(M.read_bytes())
def verify():
 return [e['path'] for e in m['files'] if hashlib.sha256(os.readlink(S/e['path']).encode() if (S/e['path']).is_symlink() else (S/e['path']).read_bytes()).hexdigest()!=e['sha256']]
assert not verify()
T=R/'target-c3-c4-c5-rust196-main'
assert not list(R.glob('GENERATED_*RETIRED*'))
assert not list(T.glob('GENERATED_*RETIRED*'))
if attempt=='libs-attempt1':assert not T.exists()
tmp=R/'tmp-c3-c4-c5-main';tmp.mkdir(exist_ok=True,mode=0o700)
e=dict(os.environ,PATH='/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin',RUSTUP_TOOLCHAIN='1.96.0',CARGO_BUILD_JOBS='2',CARGO_TARGET_DIR=str(T),CARGO_NET_OFFLINE='true',TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp))
cmd=['/opt/homebrew/bin/just','test']
if suite=='libs':cmd+=['-p','codex-hepta-neuron','-p','codex-hepta-intelligence','--lib']
else:cmd+=['-p','codex-hepta-agentd','--test','decision_replay_binding']
cmd+=['--locked','--offline','--test-threads','2']
if suite=='agentd-build':cmd+=['--no-run']
start=time.time();u0=resource.getrusage(resource.RUSAGE_CHILDREN)
record={'schema':'hepta.descendant-normal-gate.v1','attempt':attempt,'suite':suite,'compile_only':suite=='agentd-build','command':cmd,'cwd':str(S/'codex-rs'),'source':str(S),'manifest':str(M),'manifest_sha256':hashlib.sha256(M.read_bytes()).hexdigest(),'tree':m['tree'],'codex_tree':m['codex_tree'],'source_count':len(m['files']),'start_unix':start,'environment':{k:e.get(k) for k in ['PATH','RUSTUP_TOOLCHAIN','CARGO_BUILD_JOBS','CARGO_TARGET_DIR','CARGO_NET_OFFLINE','TMPDIR','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','CARGO_BUILD_TARGET','CARGO_INCREMENTAL','CARGO_PROFILE_DEV_OPT_LEVEL','CARGO_PROFILE_DEV_DEBUG','CARGO_PROFILE_TEST_OPT_LEVEL','CARGO_PROFILE_TEST_DEBUG']},'scope':'new independent C3 C4 C5 code; new target; no restoration of retired C1/C2 target or cancelled Linux gate; normal unchanged local nextest profile'}
(O/'START.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record),flush=True)
with (O/'gate.log').open('xb') as log:
 p=subprocess.Popen(cmd,cwd=S/'codex-rs',env=e,stdout=log,stderr=subprocess.STDOUT)
 (O/'CHILD.json').write_text(json.dumps({'pid':p.pid})+'\n');rc=p.wait()
u1=resource.getrusage(resource.RUSAGE_CHILDREN);raw=(O/'gate.log').read_bytes()
record.update(exit_code=rc,wall_seconds=time.time()-start,child_user_cpu_seconds=u1.ru_utime-u0.ru_utime,child_system_cpu_seconds=u1.ru_stime-u0.ru_stime,child_maxrss_bytes_darwin=u1.ru_maxrss,source_mismatches=verify(),log_bytes=len(raw),log_sha256=hashlib.sha256(raw).hexdigest())
for j in [S/'codex-rs/target/nextest/local/junit.xml',T/'nextest/local/junit.xml']:
 if j.is_file() and j.stat().st_mtime>=start:
  b=j.read_bytes();(O/'junit.xml').write_bytes(b);record.update(junit_original_path=str(j),junit_sha256=hashlib.sha256(b).hexdigest());break
(O/'RESULT.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record),flush=True);print(raw[-16000:].decode(errors='replace'),flush=True)
sys.exit(rc if rc else bool(record['source_mismatches']))
