import os,pathlib,json,hashlib,subprocess,time,resource,shutil,sys,re
root=pathlib.Path('/private/tmp/hepta-g4-detached-fit-d01ae8c518bc-v1')
src=root/'source';out=root/'gate-attempt1'
if out.exists():raise RuntimeError('create-only gate destination exists')
out.mkdir()
def sha(b):return hashlib.sha256(b).hexdigest()
manifest_bytes=(root/'candidate-v1/FULL_SOURCE_MANIFEST.json').read_bytes()
if sha(manifest_bytes)!='19a3948b94b6d226ae0342f8414e2624b374e8a0e58282a0a2c7d5eb5e9bb861':raise RuntimeError('candidate manifest changed')
manifest=json.loads(manifest_bytes)
def source_changes():
 changes=[]
 for e in manifest['files']:
  p=src/e['path']
  b=os.fsencode(os.readlink(p)) if e['mode']=='120000' else p.read_bytes()
  if len(b)!=e['bytes'] or sha(b)!=e['sha256']:changes.append(e['path'])
 return changes
if source_changes():raise RuntimeError('frozen input changed')
target=root/'target-c7c-rust196-main'
if target.exists():raise RuntimeError('new target unexpectedly exists')
tmp=root/'tmp-c7c';tmp.mkdir()
env=dict(os.environ)
overrides={'PATH':'/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin','RUSTUP_TOOLCHAIN':'1.96.0','CARGO_BUILD_JOBS':'1','CARGO_TARGET_DIR':str(target),'TMPDIR':str(tmp),'TMP':str(tmp),'TEMP':str(tmp),'GIT_NO_LAZY_FETCH':'1','CARGO_NET_OFFLINE':'true'}
env.update(overrides)
def inspect(cmd):
 p=subprocess.run(cmd,capture_output=True,text=True,cwd=src/'codex-rs',env=env,timeout=20)
 return {'command':cmd,'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
versions={name:inspect(cmd) for name,cmd in {'rustc':['rustc','-Vv'],'cargo':['cargo','-V'],'just':['/opt/homebrew/bin/just','--version'],'nextest':['cargo','nextest','--version']}.items()}
if any(v['exit_code'] for v in versions.values()) or 'rustc 1.96.0 ' not in versions['rustc']['stdout']:raise RuntimeError('exact tools unavailable')
ps=inspect(['/bin/ps','-axo','pid=,comm='])
rust=[line for line in ps['stdout'].splitlines() if pathlib.Path(line.split(maxsplit=1)[-1]).name in ['cargo','rustc','cargo-nextest','clippy-driver','rustfmt']]
pressure=inspect(['/usr/bin/memory_pressure','-Q']);m=re.search(r'free percentage:\s*(\d+)%',pressure['stdout']);percent=int(m.group(1)) if m else None
markers=[str(p) for base in [root,src] for p in base.glob('GENERATED*')]
free=shutil.disk_usage(root).free
command=['/usr/bin/nice','-n','19','/opt/homebrew/bin/just','test','-p','codex-hepta-agentd','--test','decision_replay_binding','--locked','--offline','--test-threads','1']
retired=[]
for path,expected in [
('/private/tmp/hepta-detached-readout-fit-d01ae8c518bc-v1/GENERATED_CARGO_TARGET_RETIRED_CLEANUP795_523.json','0c02cf274dc22b1502f3d4f6746aa3376459fcaf85f5a9a07015a044c669bb32'),
('/private/tmp/hepta-readout-g4-authorization-d01ae8c518bc-v1/GENERATED_CARGO_TARGET_RETIRED_CLEANUP795_587.json','9ebe9f6d31bf52c431f6cfa8bc090cfd91976bf98e1c08ae2c277d54989f3a0e')]:
 b=pathlib.Path(path).read_bytes()
 if sha(b)!=expected:raise RuntimeError('retirement record changed')
 retired.append({'path':path,'sha256':sha(b),'observed':json.loads(b)})
start={'schema':'hepta.c7c.gate-start.v1','command':command,'cwd':str(src/'codex-rs'),'env_overrides':overrides,
'inherited_build_environment':{k:env.get(k) for k in ['CARGO_HOME','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','CARGO_BUILD_TARGET','CARGO_PROFILE_DEV_OPT_LEVEL','CARGO_PROFILE_DEV_DEBUG','CARGO_INCREMENTAL']},
'versions':versions,'tree':manifest['tree'],'codex_tree':manifest['codex_tree'],'source_manifest_sha256':sha(manifest_bytes),'source_count':manifest['count'],'source_bytes':manifest['bytes'],
'cpu_count':os.cpu_count(),'memory_pressure':pressure,'memory_free_percentage':percent,'disk_free_bytes':free,'rust_processes':rust,
'new_target':str(target),'new_target_preexisted':False,'new_source_retirement_markers':markers,'retired_history':retired,'prior_c7b_complete_pass':False,'start_unix_ns':time.time_ns()}
for name,b in [('START.json',(json.dumps(start,indent=2)+'\n').encode()),('FULL_SOURCE_MANIFEST.json',manifest_bytes)]:
 with (out/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
if pressure['exit_code'] or percent is None or percent<30:raise RuntimeError('memory pressure bound')
if free<25*1024**3 or markers:raise RuntimeError('new resource unavailable or retired')
print(json.dumps({'start':str(out/'START.json'),'tree':manifest['tree'],'command':command}),flush=True)
started=time.monotonic()
with (out/'gate.log').open('xb') as log:
 proc=subprocess.Popen(command,cwd=src/'codex-rs',env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 for line in iter(proc.stdout.readline,b''):
  log.write(line);log.flush();sys.stdout.buffer.write(line);sys.stdout.buffer.flush()
 rc=proc.wait();os.fsync(log.fileno())
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
junit=src/'codex-rs/target/nextest/local/junit.xml'
jmeta={'path':str(junit),'present':junit.is_file(),'native_xml_copied':False}
if junit.is_file():
 b=junit.read_bytes()
 with (out/'NATIVE_JUNIT.xml').open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 jmeta.update({'native_xml_copied':True,'bytes':len(b),'sha256':sha(b)})
changes=source_changes()
result={'schema':'hepta.c7c.gate-result.v1','exit_code':rc,'wall_seconds':time.monotonic()-started,'child_user_cpu_seconds':usage.ru_utime,'child_system_cpu_seconds':usage.ru_stime,'child_ru_maxrss_native':usage.ru_maxrss,'ru_maxrss_platform':'macOS native bytes; not summed process-tree RSS','junit':jmeta,'source_changes':changes,'log_bytes':(out/'gate.log').stat().st_size,'log_sha256':sha((out/'gate.log').read_bytes()),'end_unix_ns':time.time_ns(),'functional_pass':rc==0 and not changes}
with (out/'RESULT.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
print(json.dumps(result),flush=True)
sys.exit((rc if rc>=0 else 128-rc) if not changes else 1)
