"""Unexecuted documentation correction only; preserve first frozen source privately."""
import ast,hashlib,io,json,os,resource,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin);start=time.monotonic()
base=Path("/home/qian-qi/.cache/ndu-native-state-reduced-profile-controller-282018167c22-v2")
root=Path("/home/qian-qi/.cache/ndu-native-state-reduced-profile-282018167c22-v2/execution_v1")
private=Path("/home/qian-qi/.cache/ndu-native-state-reduced-profile-private-review-282018167c22-v2/source_freeze_01")
assert not root.exists() and not private.exists()
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
def pin(data):return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def compact(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
old_manifest=(base/"SOURCE_MANIFEST.json").read_bytes()
assert pin(old_manifest)==dict(bytes=3428,sha256="2da407cdb161a1185bcdeb8351ee2296227af0f34a95bcb0f11ff71002da4944")
old=json.loads(old_manifest)
for row in old["files"]:assert pin((base/row["path"]).read_bytes())=={k:row[k] for k in ("bytes","sha256")}
archive=(base/"FULL_SOURCE.tar.xz").read_bytes()
assert pin(archive)==dict(bytes=27164,sha256="3fc1a5daf9762de34173fb1729055310799980b61817c0233c31ea97761bab8b")
private.mkdir(parents=True,mode=0o700)
def private_put(name,data):
 path=private/name
 with path.open("xb") as h:os.chmod(path,0o600);h.write(data);h.flush();os.fsync(h.fileno())
 assert path.read_bytes()==data
 return dict(path=str(path),**pin(data))
preserved=[private_put("SOURCE_MANIFEST.private.json",old_manifest),private_put("FULL_SOURCE.private.tar.xz",archive),
 private_put("SOURCE_FREEZE_H.private.json",compact(p["original_H"]))]
def replace(name,data):
 tmp=base/(name+".amendment01")
 with tmp.open("xb") as h:h.write(data);h.flush();os.fsync(h.fileno())
 assert tmp.read_bytes()==data
 os.replace(tmp,base/name)
 assert (base/name).read_bytes()==data
for name,text in p["changes"].items():
 assert name in ("AUTH_FIELDS.json","PROTOCOL_ZH.md");replace(name,text.encode())
auth=json.loads((base/"AUTH_FIELDS.json").read_bytes())
requests=json.loads((base/"REQUESTS.json").read_bytes())["requests"]
keys={row["phase"]:row["request"]["idempotency_key"] for row in requests}
for field in ("owned_prepare","seal_h","seal_actual_outer_h"):
 assert auth[field]["idempotency_key"]==keys[auth[field]["phase"]]
ast.parse(p["writer"]);replace("AMENDMENT_01.py",p["writer"].encode())
review=json.loads((base/"STATIC_REVIEW.json").read_bytes())
review["unexecuted_document_amendment"]=dict(changed_documents=sorted(p["changes"]),
 runtime_bytes_unchanged=True,requests_unchanged=True,original_first_freeze_private=preserved,
 new_phase_runs=0,writer="AMENDMENT_01.py")
replace("STATIC_REVIEW.json",compact(review))
groups=old["publication_groups"];groups[-1].insert(-3,"AMENDMENT_01.py")
names=[r["path"] for r in old["files"]]+["AMENDMENT_01.py"]
def row(name):
 data=(base/name).read_bytes()
 return dict(path=name,**pin(data),lines=data.count(b"\n"))
line_map={n:row(n)["lines"] for n in names};line_map["SOURCE_MANIFEST.json"]=1
counts=[sum(line_map[n] for n in group) for group in groups];assert all(c<500 for c in counts)
replace("PUBLICATION_GROUPS.json",compact(dict(groups=groups,lines=counts)))
records=[row(n) for n in names];manifest=dict(old,files=records,publication_groups=groups)
replace("SOURCE_MANIFEST.json",compact(manifest))
archive_temp=base/"FULL_SOURCE.amendment01.tar.xz";all_names=names+["SOURCE_MANIFEST.json"]
with tarfile.open(archive_temp,"x:xz",preset=6) as tar:
 for name in all_names:
  data=(base/name).read_bytes();info=tarfile.TarInfo(name);info.size=len(data);info.mtime=0;info.mode=0o644;tar.addfile(info,io.BytesIO(data))
with tarfile.open(archive_temp,"r:xz") as tar:
 assert tar.getnames()==all_names
 for member in tar.getmembers():assert tar.extractfile(member).read()==(base/member.name).read_bytes()
os.replace(archive_temp,base/"FULL_SOURCE.tar.xz")
for old_row in old["files"]:
 if old_row["path"].endswith(".py"):assert pin((base/old_row["path"]).read_bytes())=={k:old_row[k] for k in ("bytes","sha256")}
assert not root.exists() and time.monotonic()-start<25
changed=[row(n) for n in ("AUTH_FIELDS.json","PROTOCOL_ZH.md","AMENDMENT_01.py","STATIC_REVIEW.json","PUBLICATION_GROUPS.json","SOURCE_MANIFEST.json")]
print(json.dumps(dict(changed=changed,archive=pin((base/"FULL_SOURCE.tar.xz").read_bytes()),
 private_preserved=preserved,group_lines=counts,new_execution_calls=0),sort_keys=True),flush=True)
