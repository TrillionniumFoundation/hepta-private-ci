import os,pathlib,subprocess,json,hashlib,time
p=pathlib.Path.cwd();repo=p/'work';tools=pathlib.Path.home()/'.cargo/bin'
def git(*args):return subprocess.check_output(['git',*args]).decode().strip()
src='6f880686e9f3f4cd9ec6ecb9fdc4cc6f6206f82b'
git('clone','--quiet','--local','--shared','--no-checkout',str(p/'child.git'),str(repo))
git('-C',str(repo),'checkout','--quiet','--detach',src)
assert git('-C',str(repo),'rev-parse','HEAD^{tree}')=='74f1fc80e5bdacc26c147834c444be2695fc7a15'
env={**os.environ,'PATH':str(tools)+':'+os.environ.get('PATH',''),'CARGO_TARGET_DIR':str(p/'target'),'CARGO_BUILD_JOBS':'1','CARGO_PROFILE_DEV_DEBUG':'0'}
argv=[str(tools/'cargo'),'build','--locked','--offline','-p','codex-hepta-neuron','--example','memory_cell_stem']
begin=time.monotonic_ns();r=subprocess.run(argv,cwd=repo/'codex-rs',env=env,capture_output=True)
(p/'BUILD.stdout').write_bytes(r.stdout);(p/'BUILD.stderr').write_bytes(r.stderr);exe=p/'target/debug/examples/memory_cell_stem'
out=dict(source=src,tree=git('-C',str(repo),'rev-parse','HEAD^{tree}'),returncode=r.returncode,elapsed_ns=time.monotonic_ns()-begin,argv=argv,binary=hashlib.sha256(exe.read_bytes()).hexdigest() if exe.is_file() else None)
(p/'BUILD.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out));print(r.stderr.decode()[-3600:] if r.returncode else '');raise SystemExit(r.returncode)