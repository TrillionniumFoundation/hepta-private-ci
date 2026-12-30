taskset -c 0,1 nice -n 15 python3 - <<'PY'
import hashlib,json,os,pathlib,resource,shutil,subprocess,time
resource.setrlimit(resource.RLIMIT_AS,(4*1024**3,4*1024**3))
root=pathlib.Path('/home/qian-qi/hepta-cell-rsi-0cac303a-20261229');source=root/'source';base=root/'continuation_cargo_deny_019_v1';snapshot=base/'snapshot';snapshot.mkdir(exist_ok=False);t=time.monotonic();operations=[]
def copy(src,dst):
 dst.parent.mkdir(parents=True,exist_ok=True);p=subprocess.run(['cp','-a','--reflink=auto',str(src),str(dst)],capture_output=True,timeout=120);operations.append({'source':str(src),'target':str(dst),'exit_code':p.returncode,'stderr':p.stderr.decode()});assert p.returncode==0
for rel in ['codex-rs','third_party','patches','.cargo']:copy(source/rel,snapshot/rel)
for p in source.iterdir():
 if p.is_file() and p.name!='.git':copy(p,snapshot/p.name)
cargo=pathlib.Path('/home/qian-qi/.cargo');own=base/'cargo-home'
for rel in ['registry/cache','registry/index']:copy(cargo/rel,own/rel)
for parent in ['git/db','git/checkouts']:
 for prefix in ['rules_rust-','nucleo-','crossterm-','tokio-tungstenite-','tungstenite-rs-']:
  for p in sorted((cargo/parent).glob(prefix+'*')):copy(p,own/parent/p.name)
records=[];links=[]
for p in sorted(snapshot.rglob('*')):
 if p.is_symlink():
  target=p.resolve();assert target.is_relative_to(snapshot);links.append({'path':str(p.relative_to(snapshot)),'target':os.readlink(p)})
 elif p.is_file():
  data=p.read_bytes();records.append({'path':str(p.relative_to(snapshot)),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()});p.chmod(p.stat().st_mode & ~0o222)
for p in sorted((p for p in snapshot.rglob('*') if p.is_dir() and not p.is_symlink()),key=lambda p:len(p.parts),reverse=True):p.chmod(p.stat().st_mode & ~0o222)
snapshot.chmod(snapshot.stat().st_mode & ~0o222)
raw=json.dumps(records,separators=(',',':'),sort_keys=True).encode();(base/'SNAPSHOT_MANIFEST.json').write_bytes(raw+b'\n')
size=subprocess.run(['du','-sx','--block-size=1',str(base)],capture_output=True,text=True,timeout=30);allocated=int(size.stdout.split()[0]);assert allocated<2*1024**3
receipt={'copied_from':str(source),'source_manifest_sha256':hashlib.sha256(raw+b'\n').hexdigest(),'source_file_count':len(records),'source_regular_bytes':sum(x['bytes'] for x in records),'symlinks':links,'snapshot_read_only':True,'cache_mode':'independent copies with optional copy-on-write; no shared writable symlinks or global config copied','allocated_bytes_after_preparation':allocated,'elapsed_seconds':time.monotonic()-t,'operations':operations,'source_anchor_identities':{x['path']:x for x in records if x['path'] in ['codex-rs/Cargo.lock','codex-rs/Cargo.toml','codex-rs/deny.toml','codex-rs/rust-toolchain.toml']}}
(base/'PREPARE.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps({k:v for k,v in receipt.items() if k!='operations'},indent=2))
PY
