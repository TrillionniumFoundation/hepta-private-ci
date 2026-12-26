import pathlib,subprocess,json,hashlib,sys,time,os
src=pathlib.Path('/home/alex/work/cell-fcf2-v8-default-sandbox-v1-20261223')
repo=pathlib.Path('/home/alex/work/cell-fcf2-v8-smoke-feature-v1-20261223')
out=pathlib.Path('/home/alex/work/cell-fcf2-v8-smoke-feature-evidence-v1-20261223')
head='d4ea41d2a699c53ae3bae08c78a309ea083b944b'
assert out.is_dir() and not (out/'PREPARED.json').exists()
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
assert run(['/usr/bin/git','rev-parse','HEAD^{tree}'],repo).strip()=='7edc15c6397386f3b57264165611a2ed5cee6fbd'
path=repo/'.github/workflows/v8-canary.yml';raw=path.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='1cc0fb599f93aabfd3c5dd48acf7d44d2a0f0be2b11bc19f9b277f65c0cec9ba'
assert raw.count(b'cargo_args=(test -p codex-v8-poc)')==1
(out/'v8-canary.yml.before').write_bytes(raw)
changed=raw.replace(b'cargo_args=(test -p codex-v8-poc)',b'cargo_args=(test -p codex-v8-poc --no-default-features)')
path.write_bytes(changed);(out/'v8-canary.yml.after').write_bytes(changed)
diff=run(['/usr/bin/git','diff','--','.github/workflows/v8-canary.yml'],repo)
(out/'SOURCE.diff').write_text(diff)
dirty=run(['/usr/bin/git','diff','--name-only'],repo).splitlines()
assert dirty==['.github/workflows/v8-canary.yml']
assert run(['/usr/bin/git','status','--porcelain=v1','--untracked-files=no'])==before
paths=['.github/workflows/v8-canary.yml','AGENTS.md','justfile','rust-toolchain.toml','codex-rs/Cargo.toml','codex-rs/Cargo.lock','codex-rs/v8-poc/Cargo.toml','codex-rs/v8-poc/src/lib.rs','codex-rs/v8-poc/BUILD.bazel','.cargo/config.toml','codex-rs/.cargo/config.toml','scripts/run-nextest.py']
files={p:pin(repo/p) for p in paths if (repo/p).is_file()}
r={'status':'PREPARED_NOT_TESTED','product_head':head,'product_tree':'7edc15c6397386f3b57264165611a2ed5cee6fbd','checkout':str(repo),'source_common_tracked_status_before_after_equal':True,'changed_files':dirty,'files':files,'cargo_runs':0,'tests':0}
(out/'PREPARED.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps(r))
