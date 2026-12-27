import pathlib,subprocess,json,hashlib,os,time,resource,traceback,shutil,platform,signal
repo=pathlib.Path('/home/alex/work/cell-fcf2-v8-smoke-feature-v1-20261223')
out=pathlib.Path('/home/alex/work/cell-fcf2-v8-smoke-feature-evidence-v1-20261223')
prep_raw=(out/'PREPARED.json').read_bytes()
assert hashlib.sha256(prep_raw).hexdigest()=='4f90c3db9330b6763b25c85392730e748e31b77395118a97cd7dfbacd07ea268'
prep=json.loads(prep_raw)
pair_inputs=[
 ('release',out/'official-release-v1/RESULT.json','27aaf7ccd9d1f80d76bf210e0383858a92710b1db40c00ee66f8a0d18153ba13','false'),
 ('sandbox',pathlib.Path('/home/alex/work/cell-fcf2-v8-default-sandbox-evidence-v1-20261223/official-artifacts-v2/RESULT.json'),'f20e83a47bd30806285b4c0e97134f8b65bad3038362dbbac39b3233cd3dd41c','true')]
pairs=[]
for name,path,digest,sandbox in pair_inputs:
 raw=path.read_bytes()
 assert hashlib.sha256(raw).hexdigest()==digest
 obj=json.loads(raw)
 assert obj['status']=='VERIFIED_OFFICIAL_CI_ARTIFACT_PAIR' and len(obj['assets'])==3
 pairs.append((name,obj,sandbox))
def dump(path,obj):
 with path.open('x') as stream:json.dump(obj,stream,indent=2);stream.write('\n')
def guard():
 assert subprocess.check_output(['/usr/bin/git','rev-parse','HEAD'],cwd=repo,text=True).strip()==prep['product_head']
 assert subprocess.check_output(['/usr/bin/git','diff','--name-only'],cwd=repo,text=True).splitlines()==['.github/workflows/v8-canary.yml']
 for rel,p in prep['files'].items():
  raw=(repo/rel).read_bytes()
  assert len(raw)==p['bytes'] and hashlib.sha256(raw).hexdigest()==p['sha256'],rel
 raw=(repo/'codex-rs/rust-toolchain.toml').read_bytes()
 assert len(raw)==78 and hashlib.sha256(raw).hexdigest()=='e8b379eaa492bf59d35187de269afd1c4f55d85e0322f6fea32803a3fec1a380'
 for _,pair,_ in pairs:
  for row in pair['assets']:
   raw=pathlib.Path(row['path']).read_bytes()
   assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
 return {'head':prep['product_head'],'prepared_files_unchanged':11,'extra_toolchain_guard':True,'both_original_artifact_pairs_unchanged':True}
assert platform.system()=='Linux' and platform.machine()=='x86_64'
env=dict(os.environ)
bad=[key for key in env if key.startswith(('CARGO_PROFILE_','RUSTY_V8','V8_')) or key in ('RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','LD_PRELOAD','LD_LIBRARY_PATH')]
assert bad==[],bad
env.update(PATH='/home/alex/hepta-source-layout-tools-nextest-r1/bin:/home/alex/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',RUSTUP_TOOLCHAIN='1.96.0',CARGO_BUILD_JOBS='1',CARGO_INCREMENTAL='0',CARGO_TERM_COLOR='never',RUST_MIN_STACK='8388608',PYTHONDONTWRITEBYTECODE='1')
lines=(repo/'.github/workflows/v8-canary.yml').read_text().splitlines()
step=lines.index('      - name: Smoke test staged artifact with Cargo')
start=next(i for i in range(step+1,len(lines)) if lines[i]=='        run: |')+1
end=next(i for i in range(start,len(lines)) if lines[i].startswith('      - name: '))
assert all(not line.strip() or line.startswith('          ') for line in lines[start:end])
script='\n'.join(line[10:] if line else '' for line in lines[start:end]).rstrip()+'\n'
assert 'cargo_args=(test -p codex-v8-poc --no-default-features)' in script
assert 'cargo_args+=(--features sandbox)' in script
actual_script=out/'ACTUAL_WORKFLOW_SMOKE.sh'
with actual_script.open('x') as stream:stream.write(script)
before=guard()
syntax=subprocess.run(['/usr/bin/bash','-n',str(actual_script)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
(out/'BASH_SYNTAX.stdout.log').write_bytes(syntax.stdout)
(out/'BASH_SYNTAX.stderr.log').write_bytes(syntax.stderr)
assert syntax.returncode==0
target='x86_64-unknown-linux-gnu'
run_temp=out/'cargo-smoke-targets'
run_temp.mkdir()
tools_observed={}
for name,cmd in [('cargo',['/home/alex/.cargo/bin/cargo','--version']),('rustc',['/home/alex/.cargo/bin/rustc','--version']),('rustup',['/home/alex/.cargo/bin/rustup','show','active-toolchain'])]:
 p=subprocess.run(cmd,cwd=repo/'codex-rs',env=env,capture_output=True,text=True,check=True)
 tools_observed[name]={'argv':cmd,'stdout':p.stdout,'stderr':p.stderr}
dump(out/'SMOKE_BEGIN.json',{'source_before':before,'tools':tools_observed,'bash_script_sha256':hashlib.sha256(script.encode()).hexdigest(),'workflow_source_sha256':prep['files']['.github/workflows/v8-canary.yml']['sha256'],'original_artifact_result_pins':[{'name':n,'path':str(p),'sha256':d,'SANDBOX':s} for n,p,d,s in pair_inputs],'scope':'Exact patched Cargo-smoke block with published same-version official artifact pairs; not a new Bazel source build','automatic_retries':0,'test_cases_added':0,'resource_profile':'Original dev defaults; no disabled assertions; build jobs1'})
rows=[];failure=None;whole_start=time.monotonic_ns()
try:
 for name,pair,sandbox in pairs:
  stage=repo/'dist'/target
  assert not stage.exists()
  stage.mkdir(parents=True)
  staged=[]
  for row in pair['assets']:
   if row['name'].endswith(('.a.gz','.rs')):
    dest=stage/row['name'];shutil.copyfile(row['path'],dest)
    raw=dest.read_bytes()
    assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
    staged.append({'path':str(dest),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
  assert len(staged)==2
  child_env={**env,'SANDBOX':sandbox,'TARGET':target,'GITHUB_WORKSPACE':str(repo),'RUNNER_TEMP':str(run_temp),'CARGO_1_95':'/home/alex/.cargo/bin/cargo'}
  command=['/usr/bin/bash',str(actual_script)]
  dump(out/(name+'_BEGIN.json'),{'command':command,'cwd':str(repo),'environment':{k:child_env[k] for k in ['PATH','RUSTUP_TOOLCHAIN','CARGO_BUILD_JOBS','CARGO_INCREMENTAL','CARGO_TERM_COLOR','RUST_MIN_STACK','SANDBOX','TARGET','GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_1_95']},'staged':staged,'source_before':guard()})
  t=time.monotonic_ns();c0=resource.getrusage(resource.RUSAGE_CHILDREN);rc=None;timed=False
  with (out/(name+'.stdout.log')).open('xb') as a,(out/(name+'.stderr.log')).open('xb') as b:
   p=subprocess.Popen(command,cwd=repo,env=child_env,stdout=a,stderr=b,start_new_session=True)
   try:rc=p.wait(timeout=900)
   except subprocess.TimeoutExpired:
    timed=True;os.killpg(p.pid,signal.SIGTERM)
    try:rc=p.wait(timeout=15)
    except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);rc=p.wait(timeout=15)
  elapsed=time.monotonic_ns()-t;c1=resource.getrusage(resource.RUSAGE_CHILDREN)
  raw=(out/(name+'.stdout.log')).read_text()+'\n'+(out/(name+'.stderr.log')).read_text()
  summary='test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out'
  accepted=rc==0 and not timed and raw.count(summary)==1
  row={'variant':name,'SANDBOX':sandbox,'returncode':rc,'timed_out':timed,'status':'PASS' if accepted else 'FAIL','elapsed_ns':elapsed,'children_cpu_seconds':c1.ru_utime+c1.ru_stime-c0.ru_utime-c0.ru_stime,'children_peak_rss_kib_not_additive':c1.ru_maxrss,'actual_six_test_summary_count':raw.count(summary),'source_after':guard(),'command':command,'archive_origin':'Published official same-version archive, not produced by this local execution'}
  rows.append(row);dump(out/(name+'_RESULT.json'),row)
  stage.rename(out/('staged-'+name))
  if not accepted:raise RuntimeError(name+' original workflow smoke failed; no automatic retry')
except BaseException:failure=traceback.format_exc()
after=None
try:after=guard()
except BaseException:failure=(failure or '')+traceback.format_exc()
result={'schema':'hepta.v8-smoke-feature.v1','status':'PASS' if len(rows)==2 and all(row['status']=='PASS' for row in rows) and failure is None else 'FAIL','rows':rows,'error':failure,'source_after':after,'whole_elapsed_ns':time.monotonic_ns()-whole_start,'test_cases_added':0,'scope':'Exact patched workflow run block, x86_64 Linux release and sandbox official pairs; other platforms and Bazel source build not executed','new_source_builds':0,'automatic_retries':0}
dump(out/'SMOKE_RESULT.json',result)
print(json.dumps(result),flush=True)
raise SystemExit(0 if result['status']=='PASS' else 1)
