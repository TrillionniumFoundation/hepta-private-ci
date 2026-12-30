taskset -c 0,1 nice -n 15 python3 - <<'PY'
import hashlib,json,os,pathlib,resource,subprocess,tarfile,time
resource.setrlimit(resource.RLIMIT_AS,(4*1024**3,4*1024**3))
base=pathlib.Path('/home/qian-qi/hepta-cell-rsi-0cac303a-20261229/continuation_cargo_deny_019_v1')
base.mkdir(exist_ok=False);(base/'downloads').mkdir();(base/'bin').mkdir();(base/'logs').mkdir();(base/'cargo-home').mkdir();(base/'target').mkdir()
url='https://github.com/EmbarkStudios/cargo-deny/releases/download/0.19.0/cargo-deny-0.19.0-x86_64-unknown-linux-musl.tar.gz';expected='0e8c2aa59128612c90d9e09c02204e912f29a5b8d9a64671b94608cbe09e064f';archive=base/'downloads/cargo-deny-0.19.0-x86_64-unknown-linux-musl.tar.gz'
args=['curl','--fail','--location','--silent','--show-error','--proto','=https','--connect-timeout','20','--max-time','120','--output',str(archive),url]
t=time.monotonic();p=subprocess.run(args,capture_output=True,timeout=140);(base/'logs/download.stdout').write_bytes(p.stdout);(base/'logs/download.stderr').write_bytes(p.stderr)
r={'command':args,'exit_code':p.returncode,'elapsed_seconds':time.monotonic()-t,'expected_sha256':expected,'cpu_affinity':sorted(os.sched_getaffinity(0)),'nice':os.getpriority(os.PRIO_PROCESS,0),'memory_limit_bytes':4*1024**3}
if archive.exists():
 b=archive.read_bytes();r['actual_bytes']=len(b);r['actual_sha256']=hashlib.sha256(b).hexdigest()
(base/'DOWNLOAD.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
if p.returncode: raise SystemExit(p.returncode)
assert r['actual_sha256']==expected and r['actual_bytes']==8265108
with tarfile.open(archive,'r:gz') as tf:
 members=tf.getmembers();selected=[m for m in members if pathlib.PurePosixPath(m.name).name=='cargo-deny' and m.isfile()];assert len(selected)==1 and selected[0].size<100*1024**2
 data=tf.extractfile(selected[0]).read();binary=base/'bin/cargo-deny';binary.write_bytes(data);binary.chmod(0o755)
 for m in members:
  assert not pathlib.PurePosixPath(m.name).is_absolute() and '..' not in pathlib.PurePosixPath(m.name).parts
 versions={}
for name,args in [('version',[str(binary),'--version']),('help',[str(binary),'--help']),('check-help',[str(binary),'check','--help'])]:
 p=subprocess.run(args,capture_output=True,timeout=20);(base/'logs'/f'{name}.stdout').write_bytes(p.stdout);(base/'logs'/f'{name}.stderr').write_bytes(p.stderr);versions[name]={'exit_code':p.returncode,'stdout_bytes':len(p.stdout),'stderr_bytes':len(p.stderr)}
 if name=='version': versions[name]['stdout']=p.stdout.decode()
 assert p.returncode==0
receipt={'version_observations':versions,'binary_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'binary_bytes':binary.stat().st_size,'archive_sha256':expected}
(base/'INSTALL.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt,indent=2))
PY
