import subprocess,json,pathlib,hashlib,os,shutil
repo='/home/alex/work/cell-fcf2-learn-a2-owner-v7-20261223'
r={'source_repo':repo,'disk_free':shutil.disk_usage(repo).free,'env_keys_only':sorted(k for k in os.environ if k.startswith(('RUSTY_V8','V8_','CARGO_','RUSTFLAGS','LD_PRELOAD','LD_LIBRARY_PATH'))),'commits':{},'files':{}}
for head in ['555b6055d7ff17abf1e503821dd95f9839213511','b86253c338c667d1af2eb07abaa58a70be4b9da7']:
 p=subprocess.run(['/usr/bin/git','-C',repo,'cat-file','-e',head+'^{commit}'],capture_output=True);r['commits'][head]={'returncode':p.returncode,'stderr':p.stderr.decode()}
for p in ['codex-rs/v8-poc/Cargo.toml','codex-rs/v8-poc/src/lib.rs','codex-rs/v8-poc/BUILD.bazel','codex-rs/Cargo.lock','codex-rs/Cargo.toml','justfile','AGENTS.md']:
 b=(pathlib.Path(repo)/p).read_bytes();r['files'][p]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()}
p=subprocess.run(['/usr/bin/rg','--files','--hidden','-g','*rusty*v8*','/home/alex/.cargo','/home/alex/.cache'],capture_output=True,timeout=30);r['cache_search']={'argv':['rg','--files','--hidden','-g','*rusty*v8*','/home/alex/.cargo','/home/alex/.cache'],'returncode':p.returncode,'stdout':p.stdout.decode()[:24000],'stderr':p.stderr.decode()[:4000]}
print(json.dumps(r,sort_keys=True))