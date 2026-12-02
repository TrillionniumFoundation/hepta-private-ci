"""Package immutable Belief science and its independent certificate audit."""
from pathlib import Path
import hashlib,json,os,shutil,stat,sys,time,zipfile
C,W=time.process_time(),time.monotonic()
def sha_file(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def write(p,x):
    raw=(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return hashlib.sha256(raw).hexdigest()
root=Path(sys.argv[1]).resolve();source=Path(__file__).resolve().parent
os.umask(0o077)
out=root/"evidence_v1";out.mkdir(mode=0o700,exist_ok=False)
assert shutil.disk_usage(root).free>=1073741824
files={}
def add(name,p):
    assert name not in files and not name.startswith("/") and ".." not in Path(name).parts
    st=p.lstat();assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and not p.is_symlink()
    files[name]=p
for folder in ("execution_v1","independent_audit_v1","process_receipts_v1","source_revisions"):
    for p in sorted((root/folder).rglob("*")):
        if p.is_file():add(str(p.relative_to(root)),p)
for p in sorted(root.glob("*.json")):add(p.name,p)
for p in sorted(source.iterdir()):
    if p.is_file():add("source/"+p.name,p)
alias=root.parent/"wsp3fa-representation-alias-v1"
add("input/INPUTS_ORIGINAL128.zip",alias/"INPUTS_ORIGINAL128.zip")
add("input/INPUT_MANIFEST.json",alias/"INPUT_MANIFEST.json")
assert sha_file(alias/"INPUTS_ORIGINAL128.zip")=="64ad017c4aa68eb7a6bb6ea7edc7eef34c3e7776bb9d2878cac9035fc3d3da3e"
assert sha_file(alias/"INPUT_MANIFEST.json")=="9507719b891ef41cfbad9fb1f9a8fdf06e162684da04069450ae97456d2dc5fb"
for folder in ("execution_v1","independent_audit_v1"):
    m=json.loads((root/folder/"MANIFEST.json").read_text())
    for name,pin in m.items():
        p=root/folder/name
        assert p.stat().st_size==pin["bytes"] and sha_file(p)==pin["sha256"]
manifest={n:{"bytes":p.stat().st_size,"sha256":sha_file(p)} for n,p in sorted(files.items())}
assert sum(v["bytes"] for v in manifest.values())<134217728
mh=write(out/"BUNDLE_MANIFEST.json",manifest)
archive=out/"Hepta_Belief_Affine_Nonseparability_20261202.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
    for n,p in sorted(files.items()):
        info=zipfile.ZipInfo(n,(2026,12,2,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
        info.external_attr=(stat.S_IFREG|0o600)<<16
        z.writestr(info,p.read_bytes())
    z.write(out/"BUNDLE_MANIFEST.json","BUNDLE_MANIFEST.json")
assert archive.stat().st_size<134217728
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None and len(z.namelist())==len(manifest)+1
    assert set(z.namelist())==set(manifest)|{"BUNDLE_MANIFEST.json"}
    for n,pin in manifest.items():
        b=z.read(n);assert len(b)==pin["bytes"] and hashlib.sha256(b).hexdigest()==pin["sha256"]
receipt={"schema":"hepta.belief-exact-certificate.bundle.v1","status":"COMPLETE_FULL_MEMBER_READBACK",
         "file":archive.name,"bytes":archive.stat().st_size,"sha256":sha_file(archive),
         "members":len(manifest)+1,"source_member_bytes":sum(x["bytes"] for x in manifest.values()),
         "bundle_manifest_sha256":mh,"CPU_seconds":time.process_time()-C,"wall_seconds":time.monotonic()-W,
         "new_model_forwards":0,"new_solvers":0,"new_worlds":0,"production_adoption":False}
write(out/"BUNDLE_RECEIPT.json",receipt)
print(json.dumps(receipt,sort_keys=True),flush=True)
