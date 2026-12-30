taskset -c 0,1 nice -n 15 python3 - <<'PY'
import hashlib,json,os,pathlib,resource,signal,subprocess,time
resource.setrlimit(resource.RLIMIT_AS,(4*1024**3,4*1024**3))
root=pathlib.Path('/home/qian-qi/hepta-cell-rsi-0cac303a-20261229');base=root/'continuation_cargo_deny_019_v1';snapshot=base/'snapshot';(base/'tmp').mkdir();(base/'xdg-cache').mkdir()
anchors={'codex-rs/Cargo.lock':'f6e76802cbc4c30923a7324a28086d9860588155','codex-rs/Cargo.toml':'7dce4790c11fdbfdf8ab858e47c93ab71f06c9f8','codex-rs/deny.toml':'77c98c1343d14e2963de9278c31d2e1b5f183f26'}
identity={}
for rel,expected in anchors.items():
 data=(snapshot/rel).read_bytes();actual=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest();assert actual==expected
 identity[rel]={'git_blob_sha1':actual,'sha256':hashlib.sha256(data).hexdigest()}
toolchain='/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin'
env={**os.environ,'CARGO_HOME':str(base/'cargo-home'),'CARGO_TARGET_DIR':str(base/'target'),'RUSTUP_TOOLCHAIN':'1.96.0','CARGO':toolchain+'/cargo','RUSTC':toolchain+'/rustc','PATH':toolchain+':'+str(base/'bin')+':'+os.environ.get('PATH',''),'CARGO_TERM_COLOR':'always','CARGO_NET_GIT_FETCH_WITH_CLI':'false','CARGO_BUILD_JOBS':'2','RAYON_NUM_THREADS':'2','TMPDIR':str(base/'tmp'),'XDG_CACHE_HOME':str(base/'xdg-cache')}
args=[str(base/'bin/cargo-deny'),'--log-level','warn','--manifest-path','./codex-rs/Cargo.toml','--all-features','check']
start=time.monotonic();stop_reason=None;peak=0
with (base/'logs/check.stdout').open('wb') as out,(base/'logs/check.stderr').open('wb') as err:
 p=subprocess.Popen(args,cwd=snapshot,env=env,stdout=out,stderr=err,start_new_session=True)
 while p.poll() is None:
  elapsed=time.monotonic()-start
  size=subprocess.run(['du','-sx','--block-size=1',str(base)],capture_output=True,text=True,timeout=20);allocated=int(size.stdout.split()[0]);peak=max(peak,allocated)
  if elapsed>570:stop_reason='570 second bounded check timeout'
  if allocated>4*1024**3-256*1024**2:stop_reason='disk guard before 4 GiB task budget'
  if stop_reason:
   os.killpg(p.pid,signal.SIGTERM)
   try:p.wait(timeout=10)
   except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=5)
   break
  time.sleep(2)
 exit_code=p.wait(timeout=5)
checks={}
for rel,expected in identity.items():
 checks[rel]={repo:hashlib.sha256((root/repo/rel).read_bytes()).hexdigest() for repo in ['source','publication_v2']};checks[rel]['snapshot']=hashlib.sha256((snapshot/rel).read_bytes()).hexdigest();assert all(v==expected['sha256'] for v in checks[rel].values())
logs={}
for name in ['check.stdout','check.stderr']:
 data=(base/'logs'/name).read_bytes();logs[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
r={'command':args,'cwd':str(snapshot),'observed_exit_code':exit_code,'stop_reason':stop_reason,'elapsed_seconds':time.monotonic()-start,'peak_task_allocated_bytes':peak,'cpu_affinity':sorted(os.sched_getaffinity(0)),'nice':os.getpriority(os.PRIO_PROCESS,0),'virtual_memory_limit_bytes':4*1024**3,'source_matches_original_ci_head':'d81470eeff49325566d80e3533b829ec1c4b06c6','original_ci_graph_policy_identities':identity,'source_lock_and_policy_hashes_unchanged':checks,'logs':logs,'scope':'Local dependency-check reproduction with exact official version and arguments. Read-only tested-source snapshot, independent Cargo cache, native ROG host, existing Rust 1.96.0. Not an observation of the original GitHub job cause.'}
(base/'CHECK_RECEIPT.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
PY
