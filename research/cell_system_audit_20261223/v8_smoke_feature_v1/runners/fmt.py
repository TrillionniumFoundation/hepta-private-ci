import pathlib,subprocess,json,hashlib,os,time,resource,traceback
repo=pathlib.Path('/home/alex/work/cell-fcf2-v8-smoke-feature-v1-20261223')
out=pathlib.Path('/home/alex/work/cell-fcf2-v8-smoke-feature-evidence-v1-20261223')
target=pathlib.Path('/home/alex/work/cell-fcf2-v8-smoke-feature-evidence-v1-20261223/cargo-smoke-targets/rusty-v8-cargo-smoke-x86_64-unknown-linux-gnu-true')
prep=json.loads((out/'PREPARED.json').read_bytes())
artifact_raw=pathlib.Path('/home/alex/work/cell-fcf2-v8-default-sandbox-evidence-v1-20261223/official-artifacts-v2/RESULT.json').read_bytes()
assert hashlib.sha256(artifact_raw).hexdigest()=='f20e83a47bd30806285b4c0e97134f8b65bad3038362dbbac39b3233cd3dd41c'
artifact=json.loads(artifact_raw)
assert artifact['status']=='VERIFIED_OFFICIAL_CI_ARTIFACT_PAIR' and len(artifact['assets'])==3
archive=next(r['path'] for r in artifact['assets'] if r['name'].endswith('.a.gz'))
binding=next(r['path'] for r in artifact['assets'] if r['name'].endswith('.rs'))
def guard():
 assert subprocess.check_output(['/usr/bin/git','rev-parse','HEAD'],cwd=repo,text=True).strip()==prep['product_head']
 assert subprocess.check_output(['/usr/bin/git','diff','--name-only'],cwd=repo,text=True).splitlines()==['.github/workflows/v8-canary.yml']
 for rel,p in prep['files'].items():
  b=(repo/rel).read_bytes()
  assert len(b)==p['bytes'] and hashlib.sha256(b).hexdigest()==p['sha256'],rel
 for row in artifact['assets']:
  raw=pathlib.Path(row['path']).read_bytes()
  assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
 raw=(repo/'codex-rs/rust-toolchain.toml').read_bytes()
 assert len(raw)==78 and hashlib.sha256(raw).hexdigest()=='e8b379eaa492bf59d35187de269afd1c4f55d85e0322f6fea32803a3fec1a380'
 return {'official_artifacts_unchanged':True,'all_prepared_pins_unchanged':True,'files':len(prep['files']),'head':prep['product_head']}
env=dict(os.environ);bad=[k for k in env if k.startswith(('CARGO_PROFILE_','RUSTY_V8','V8_')) or k in ('RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','LD_PRELOAD','LD_LIBRARY_PATH')]
assert bad==[],bad
env.update(PATH='/home/alex/hepta-source-layout-tools-nextest-r1/bin:/home/alex/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',RUSTUP_TOOLCHAIN='1.96.0',CARGO_BUILD_JOBS='1',CARGO_INCREMENTAL='0',CARGO_TARGET_DIR=str(target),CARGO_TERM_COLOR='never',RUST_MIN_STACK='8388608',PYTHONDONTWRITEBYTECODE='1')
env.update(RUSTY_V8_ARCHIVE=archive,RUSTY_V8_SRC_BINDING_PATH=binding)
assert json.loads((out/'SMOKE_RESULT.json').read_bytes())['status']=='PASS'
assert json.loads((out/'FIX_RESULT.json').read_bytes())['status']=='COMMAND_SUCCEEDED_NEEDS_RAW_REVIEW'
before=guard();assert target.is_dir()
command=['/home/alex/.cargo/bin/just','fmt']
begin={'command':command,'cwd':str(repo/'codex-rs'),'source_before':before,'environment':{k:env[k] for k in ('PATH','RUSTUP_TOOLCHAIN','CARGO_BUILD_JOBS','CARGO_INCREMENTAL','CARGO_TARGET_DIR','CARGO_TERM_COLOR','RUST_MIN_STACK','RUSTY_V8_ARCHIVE','RUSTY_V8_SRC_BINDING_PATH')},'unexpected_override_keys':bad,'automatic_retries':0}
with (out/'FMT_BEGIN.json').open('x') as f:json.dump(begin,f,indent=2);f.write('\n')
start=time.monotonic_ns();cpu0=resource.getrusage(resource.RUSAGE_CHILDREN);rc=None;err=None;timed=False
try:
 with (out/'FMT.stdout.log').open('xb') as a,(out/'FMT.stderr.log').open('xb') as b:
  p=subprocess.Popen(command,cwd=repo/'codex-rs',env=env,stdout=a,stderr=b)
  rc=p.wait(timeout=1800)
except subprocess.TimeoutExpired:
 timed=True;p.terminate()
 try:rc=p.wait(timeout=15)
 except subprocess.TimeoutExpired:p.kill();rc=p.wait(timeout=15)
 err='original command exceeded timeout; retained, no retry'
except BaseException:
 err=traceback.format_exc()
end=time.monotonic_ns();cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
after=None
try:after=guard()
except BaseException:err=(err or '')+traceback.format_exc()
result={'schema':'hepta.v8-workflow-smoke-feature-fmt.v1','status':'COMMAND_SUCCEEDED_NEEDS_RAW_REVIEW' if rc==0 and err is None else 'FAILED','returncode':rc,'timed_out':timed,'error':err,'original_elapsed_ns':end-start,'children_cpu_seconds':cpu.ru_utime+cpu.ru_stime-cpu0.ru_utime-cpu0.ru_stime,'children_peak_rss_kib_not_additive':cpu.ru_maxrss,'source_before':before,'source_after':after,'command':command,'prior_attempt':'SMOKE_RESULT.json: exact patched workflow run block passed6 release and6 sandbox cases; published artifact pairs, no new native source build','test_cases_added':0,'assertions_disabled':False,'sandbox_disabled':False,'default_features_used':True}
with (out/'FMT_RESULT.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps(result),flush=True)
raise SystemExit(0 if result['status']=='COMMAND_SUCCEEDED_NEEDS_RAW_REVIEW' else 1)
