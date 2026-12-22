#!/usr/bin/env python3
"""Normal exact-source C6 Linux gate, with immediate native JUnit retention."""
import hashlib,json,os,pathlib,shutil,stat,subprocess,sys,time,xml.etree.ElementTree as ET
root=pathlib.Path('/home/qian-qi/hepta-c6-linux-qualification-d01ae8c518bc-v1')
src=root/'source';run=root/'gate-attempt1'
def sha(b):return hashlib.sha256(b).hexdigest()
def save(p,x):
 with p.open('x') as f:json.dump(x,f,indent=2);f.write('\n')
def inspect_source(manifest):
 changes=[]
 for row in manifest['files']:
  p=src/row['path'];s=p.lstat()
  if row['mode']=='120000':
   if not stat.S_ISLNK(s.st_mode):raise RuntimeError('source type')
   data=os.readlink(p).encode();mode='120000'
  else:
   if not stat.S_ISREG(s.st_mode):raise RuntimeError('source type')
   data=p.read_bytes();mode='100755' if s.st_mode&0o111 else '100644'
  if sha(data)!=row['sha256'] or mode!=row['mode']:
   changes.append({'path':row['path'],'sha256':sha(data),'mode':mode})
 return changes
run.mkdir()
raw=(root/'FULL_SOURCE_MANIFEST.json').read_bytes()
if sha(raw)!='468e5d4c84e6046337aaa1333aae0b006b5042d2e3e9140fcf7b9259fae1d7d8':raise RuntimeError('manifest identity')
manifest=json.loads(raw)
if inspect_source(manifest):raise RuntimeError('source before gate differs')
if manifest['tree']!='978a4f1e6a9b3b2cfeb49ce4326472493fb66f04' or manifest['codex_tree']!='41ad1330a70f779c4076d122af4e04ab439872fb':raise RuntimeError('tree identity')
cache=json.loads((root/'CACHE_FINAL_READINESS_V1.json').read_bytes())
if cache['verified_index_rows']!=1293 or cache['verified_archives']!=1292 or cache['missing_archives']!=[{'name':'winreg','version':'0.56.0'}]:raise RuntimeError('unexpected cache closure')
target=root/'target-c6-linux-rust196';target.mkdir()
tmp=pathlib.Path('/tmp/hc6-d01ae8c518bc-v1');tmp.mkdir()
env=os.environ.copy();env.update({
 'PATH':str(root/'tools/bin')+':/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin',
 'RUSTUP_TOOLCHAIN':'1.96.0','CARGO_HOME':str(root/'cargo-home-c6'),'CARGO_TARGET_DIR':str(target),
 'CARGO_BUILD_JOBS':'2','TMPDIR':str(tmp),'GIT_NO_LAZY_FETCH':'1'})
overrides={k:v for k,v in env.items() if k in ['RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','CARGO_INCREMENTAL'] or k.startswith('CARGO_PROFILE_')}
if overrides:raise RuntimeError('unplanned profile overrides: '+repr(overrides))
def describe(argv):
 p=subprocess.run(argv,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=30)
 if p.returncode:raise RuntimeError(p.stdout)
 return p.stdout
memory={s.split(':')[0]:s.split(':')[1].strip() for s in pathlib.Path('/proc/meminfo').read_text().splitlines()}
if int(memory['MemAvailable'].split()[0])<24*1024*1024:raise RuntimeError('less than 24GiB available')
native=src/'codex-rs/target/nextest/local/junit.xml'
if native.exists():raise RuntimeError('stale native JUnit')
cmd=[str(root/'tools/bin/just'),'test','-p','codex-hepta-agentd','--test','decision_replay_binding','--locked','--offline','--test-threads','2']
start={'schema':'hepta.c6.exact-linux-gate.v1','command':cmd,'cwd':str(src/'codex-rs'),
 'env':{k:env[k] for k in ['PATH','RUSTUP_TOOLCHAIN','CARGO_HOME','CARGO_TARGET_DIR','CARGO_BUILD_JOBS','TMPDIR','GIT_NO_LAZY_FETCH']},
 'tree':manifest['tree'],'codex_tree':manifest['codex_tree'],'full_source_manifest_sha256':sha(raw),'source_count':len(manifest['files']),
 'cargo_lock_sha256':sha((src/'codex-rs/Cargo.lock').read_bytes()),'rustc':describe(['rustc','-Vv']),
 'just':describe([str(root/'tools/bin/just'),'--version']),'nextest':describe([str(root/'tools/bin/cargo-nextest'),'--version']),
 'observed_memory':{k:memory[k] for k in ['MemTotal','MemAvailable','SwapTotal','SwapFree']},'disk':shutil.disk_usage(root)._asdict(),
 'requested_runtime_limits':{'cpu_quota_percent':400,'memory_max_bytes':25769803776,'nice':15,'timeout_seconds':7200},
 'native_junit_original_path':str(native),'native_junit_capture_path':str(run/'native-junit.xml'),
 'fresh_target_not_retired_output_restore':True,'start_unix_ns':time.time_ns()}
save(run/'START.json',start);print(json.dumps(start),flush=True);started=time.monotonic()
with (run/'gate.log').open('xb') as log:
 p=subprocess.Popen(cmd,cwd=src/'codex-rs',env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 for line in iter(p.stdout.readline,b''):
  log.write(line);log.flush();sys.stdout.buffer.write(line);sys.stdout.buffer.flush()
 code=p.wait();log.flush();os.fsync(log.fileno())
junit={'exists':native.exists()}
if native.exists():
 data=native.read_bytes()
 with (run/'native-junit.xml').open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 parsed=ET.fromstring(data)
 junit.update({'bytes':len(data),'sha256':sha(data),'attributes':parsed.attrib,'testcases':[{'attributes':case.attrib,'child_tags':[x.tag for x in case]} for case in parsed.iter('testcase')]})
else:junit['reason']='No native XML produced; no replacement generated.'
changes=inspect_source(manifest)
result={'exit_code':code,'elapsed_seconds':time.monotonic()-started,'source_changes':changes,'log_sha256':sha((run/'gate.log').read_bytes()),'log_bytes':(run/'gate.log').stat().st_size,'native_junit':junit,'end_unix_ns':time.time_ns()}
save(run/'RESULT.json',result)
print(json.dumps({k:v for k,v in result.items() if k!='native_junit'}),flush=True)
print(json.dumps({'native_junit':{k:v for k,v in junit.items() if k!='testcases'}}),flush=True)
if changes:raise RuntimeError('source changed during gate')
raise SystemExit(code)
