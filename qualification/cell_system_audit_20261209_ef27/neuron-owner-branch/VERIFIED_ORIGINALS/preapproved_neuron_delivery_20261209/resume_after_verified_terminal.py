import json,os,sys,time,shutil,subprocess,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
B=Path(__file__).resolve().parent;S=B/'source'; old=json.loads((B/'native-v1/start.json').read_text());D=B/sys.argv[1];man=B/sys.argv[2];approval=B/sys.argv[3]
assert approval.is_file() and json.loads(approval.read_text())['prior_terminal_verified']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
m=json.loads(man.read_text())
for f in m:assert sha(S/f['path'])==f['sha256'],f['path']
plan=json.loads((B/'PLAN_v1.json').read_text());assert old['names']==plan['test_names'] and sha(B/'PLAN_v1.json')==old['plan_sha256']
D.mkdir(mode=0o700); cwd=S/'codex-rs'; j=cwd/'target/nextest/local/junit.xml'
if j.exists():shutil.copyfile(j,D/'junit.before.xml');j.unlink()
meta={**old,'source_manifest_file':man.name,'manifest_sha256':sha(man),'started_ns':time.time_ns(),'prior_terminal_evidence':approval.name}
dump(D/'start.json',meta);env=dict(os.environ,**old['environment']);t=time.monotonic()
with (D/'stdout').open('wb') as a,(D/'stderr').open('wb') as b:z=subprocess.run(old['command'],cwd=cwd,env=env,stdout=a,stderr=b)
meta.update(exit_code=z.returncode,seconds=time.monotonic()-t,stdout_sha256=sha(D/'stdout'),stderr_sha256=sha(D/'stderr'),junit_exists=j.is_file())
if j.is_file():
 shutil.copyfile(j,D/'junit.xml'); root=ET.parse(j);obs=[c.attrib['name'] for c in root.iter('testcase')];bad=[c.attrib['name'] for c in root.iter('testcase') if any(q.tag in ['failure','error','skipped'] for q in c)];meta.update(observed=obs,junit_sha256=sha(j),missing=sorted(set(old['names'])-set(obs)),extra=sorted(set(obs)-set(old['names'])),not_passed=bad)
target=Path(env['CARGO_TARGET_DIR'])/'debug'; files=[]
for p in [*target.glob('deps/codex_hepta_infer_worker_host-*'),*target.glob('deps/final_use_process-*'),target/'test_final_use_issuer']:
 if not p.is_file() or not os.access(p,os.X_OK) or p.suffix=='.d':continue
 st=p.stat()
 if st.st_mtime_ns<old['started_ns']:continue
 with p.open('rb') as fp:
  if fp.read(4)!=b'\x7fELF':continue
  fp.seek(0);h=hashlib.file_digest(fp,'sha256').hexdigest()
 files.append(dict(path=str(p),size=st.st_size,mtime_ns=st.st_mtime_ns,sha256=h,compiled_after_this_attempt=st.st_mtime_ns>=meta['started_ns']))
meta['fresh_binaries']=files;dump(D/'command.json',meta);print(json.dumps({k:meta.get(k) for k in ['exit_code','seconds','junit_exists','missing','extra','not_passed','fresh_binaries']}))
if z.returncode:sys.exit(z.returncode)
assert len(meta['observed'])==10 and not(meta['missing'] or meta['extra'] or meta['not_passed'])