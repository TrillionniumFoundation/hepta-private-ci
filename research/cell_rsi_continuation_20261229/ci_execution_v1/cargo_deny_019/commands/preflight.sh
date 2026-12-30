nice -n 15 python3 - <<'PY'
import hashlib,json,os,pathlib,platform,shutil,subprocess
root=pathlib.Path('/home/qian-qi/hepta-cell-rsi-0cac303a-20261229')
r={'platform':platform.platform(),'machine':platform.machine(),'allowed_cpus':sorted(os.sched_getaffinity(0)),'disk':dict(zip(['total','used','free'],shutil.disk_usage(root))),'commands':{name:shutil.which(name) for name in ['curl','tar','taskset','nice','timeout','python3','cargo-deny','docker']},'files':{},'toolchain':{},'sizes':{}}
for repo in ['source','publication_v2']:
 for name in ['codex-rs/Cargo.lock','codex-rs/Cargo.toml','codex-rs/rust-toolchain.toml','codex-rs/deny.toml','.github/workflows/cargo-deny.yml']:
  p=root/repo/name
  if p.is_file():
   b=p.read_bytes();r['files'][repo+'/'+name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
for args in [['/home/qian-qi/.cargo/bin/rustup','toolchain','list'],['/home/qian-qi/.cargo/bin/rustup','which','--toolchain','1.96.0','cargo']]:
 p=subprocess.run(args,capture_output=True,text=True,timeout=30);r['toolchain'][' '.join(args)]={'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
for rel in ['source/codex-rs','source/third_party','source/patches','source/.cargo']:
 p=root/rel
 if p.exists():
  x=subprocess.run(['du','-sx','--block-size=1',str(p)],capture_output=True,text=True,timeout=60);r['sizes'][rel]={'exit_code':x.returncode,'stdout':x.stdout,'stderr':x.stderr}
print(json.dumps(r,indent=2))
PY
