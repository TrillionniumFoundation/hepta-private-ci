import pathlib,subprocess,json,hashlib,sys,time,os
src=pathlib.Path('/home/alex/work/cell-fcf2-learn-a2-owner-v7-20261223')
repo=pathlib.Path('/home/alex/work/cell-fcf2-v8-default-sandbox-v1-20261223')
out=pathlib.Path('/home/alex/work/cell-fcf2-v8-default-sandbox-evidence-v1-20261223')
head='b86253c338c667d1af2eb07abaa58a70be4b9da7'
out.mkdir(exist_ok=False)
records=[]
def run(args,cwd=src):
 p=subprocess.run(args,cwd=cwd,capture_output=True,timeout=120)
 r={'argv':args,'cwd':str(cwd),'returncode':p.returncode,'stdout':p.stdout.decode(),'stderr':p.stderr.decode()};records.append(r)
 (out/'PREPARE_COMMANDS.json').write_text(json.dumps(records,indent=2)+'\n')
 if p.returncode:raise RuntimeError('prepare command failed; retained')
 return p.stdout.decode()
def pin(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()}
before=run(['/usr/bin/git','status','--porcelain=v1','--untracked-files=no'])
run(['/usr/bin/git','worktree','add','--detach','--no-checkout',str(repo),head])
run(['/usr/bin/git','sparse-checkout','set','--cone','.cargo','.config','codex-rs','scripts','third_party','.github','apps/hepta-ui-shared','docs/modules'],repo)
run(['/usr/bin/git','checkout','--detach',head],repo)
assert run(['/usr/bin/git','status','--porcelain=v1','--untracked-files=no'],repo)==''
assert run(['/usr/bin/git','rev-parse','HEAD'],repo).strip()==head
assert run(['/usr/bin/git','rev-parse','HEAD^{tree}'],repo).strip()=='09f4ebf1346b712343c913781b888913d0ecf890'
path=repo/'codex-rs/v8-poc/Cargo.toml';raw=path.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='e98d307ee1683087debb02cf5fba46cc1a23177a25cd6b03f74f1539239312c9'
assert raw.count(b'[features]\nsandbox = ["v8/v8_enable_sandbox"]')==1
(out/'Cargo.toml.before').write_bytes(raw)
changed=raw.replace(b'[features]\n',b'[features]\n# Match the sandbox-enabled native archive and the Bazel wrapper feature.\ndefault = ["sandbox"]\n')
path.write_bytes(changed);(out/'Cargo.toml.after').write_bytes(changed)
diff=run(['/usr/bin/git','diff','--','codex-rs/v8-poc/Cargo.toml'],repo)
(out/'SOURCE.diff').write_text(diff)
dirty=run(['/usr/bin/git','diff','--name-only'],repo).splitlines()
assert dirty==['codex-rs/v8-poc/Cargo.toml']
assert run(['/usr/bin/git','status','--porcelain=v1','--untracked-files=no'])==before
paths=['AGENTS.md','justfile','rust-toolchain.toml','codex-rs/Cargo.toml','codex-rs/Cargo.lock','codex-rs/v8-poc/Cargo.toml','codex-rs/v8-poc/src/lib.rs','codex-rs/v8-poc/BUILD.bazel','.cargo/config.toml','codex-rs/.cargo/config.toml','scripts/run-nextest.py']
files={p:pin(repo/p) for p in paths if (repo/p).is_file()}
r={'status':'PREPARED_NOT_TESTED','product_head':head,'product_tree':'09f4ebf1346b712343c913781b888913d0ecf890','checkout':str(repo),'source_common_tracked_status_before_after_equal':True,'changed_files':dirty,'files':files,'cargo_runs':0,'tests':0}
(out/'PREPARED.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps(r))
