import time
started=time.monotonic()
import os,signal,resource
os.umask(0o077)
signal.signal(signal.SIGALRM,lambda *_:os._exit(124))
signal.setitimer(signal.ITIMER_REAL,12)
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
import hashlib,io,json,re,stat,sys,zipfile
from pathlib import Path,PurePosixPath
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-whole-archive-bd719729-20261231-v2")
OUT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-whole-ray-archive-integrity-audit-bd7197-v1")
OUT.mkdir(mode=0o700,exist_ok=False)
def sha(b):return hashlib.sha256(b).hexdigest()
def write(name,b):
 with (OUT/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"path":name,"bytes":len(b),"sha256":sha(b)}
source=write("AUDIT_SOURCE.py",sys.orig_argv[-1].encode())
intent=write("INTENT.json",(json.dumps({"schema":"hepta.whole-ray.archive-audit-intent.v1","operation":"saved archive CRC/hash/projection inspection only","source":source,"new_numeric_calls":0},sort_keys=True,indent=2)+"\n").encode())
def read_file(name,size,digest):
 p=ROOT/name;fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
 try:
  a=os.fstat(fd);assert stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==size
  with os.fdopen(os.dup(fd),"rb") as f:b=f.read(size+1)
  z=os.fstat(fd);n=os.lstat(p)
  assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
  assert (a.st_dev,a.st_ino)==(n.st_dev,n.st_ino)
  assert len(b)==size and sha(b)==digest
  return b
 finally:os.close(fd)
def unpack(b,count):
 out={}
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  zz=z.infolist();assert len(zz)==count and len({x.filename for x in zz})==count
  assert sum(x.file_size for x in zz)<24*1024*1024
  for x in zz:
   n=x.filename;p=PurePosixPath(n)
   assert not p.is_absolute() and ".." not in p.parts and "\\" not in n
   assert not x.is_dir() and not x.flag_bits&1 and x.file_size<=12*1024*1024
   assert stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG)
   q=z.read(x);assert len(q)==x.file_size;out[n]=q
 return out
praw=read_file("WHOLE_RAY_COMPLETE.private.zip",3477912,"1f729b78af47544a06255f2fe1369c1db211081d174732e4cb96b7a8e313ad04")
uraw=read_file("WHOLE_RAY_COMPLETE.public.zip",3479455,"78818b9c7539085996ebb4b19a993c86b29dcd8786ed2c65f21d4f6796d97154")
private=unpack(praw,35);public=unpack(uraw,36)
pmraw=read_file("ORIGINAL_MEMBER_MANIFEST.json",6175,"dc70dd4e771c9809ba047073e1b924e0d1f7daa3b3453cf08c1cec0961e1de6f")
umraw=read_file("PUBLIC_PROJECTION_MANIFEST.json",17058,"a8cee02eb1ac484d4cf51025b85c5d64d019a821be53e93a638dfc7f5a8a3693")
assert private["ORIGINAL_MEMBER_MANIFEST.json"]==pmraw and public["PUBLIC_PROJECTION_MANIFEST.json"]==umraw
pm=json.loads(pmraw);um=json.loads(umraw)
assert len(pm["files"])==len(um["files"])==34
assert len({x["path"] for x in pm["files"]})==34
assert set(private)=={x["path"] for x in pm["files"]}|{"ORIGINAL_MEMBER_MANIFEST.json"}
assert len({x["public_member"] for x in um["files"]})==34
assert {x["original_member"] for x in um["files"]}=={x["path"] for x in pm["files"]}
assert set(public)=={x["public_member"] for x in um["files"]}|{"PUBLIC_PROJECTION_MANIFEST.json","README_PUBLIC_PROJECTION.md"}
for d in pm["files"]:
 b=private[d["path"]];assert len(b)==d["bytes"] and sha(b)==d["sha256"]
freeze=json.loads(private["whole_run/SOURCE_FREEZE.json"])
assert sha(private["whole_run/SOURCE_FREEZE.json"])=="25e019da2e78c4bdc94c974b81429cefd3cc381f145224bbaf4d79e9d2e2a73d"
assert len(freeze["files"])==21
closure=[]
for x in freeze["files"]:
 d=x["descriptor"]
 if x["roles"]==["runtime:python"]:
  assert d=={"path":"/usr/bin/python3.14","bytes":7477160,"sha256":"52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
  closure.append({"roles":x["roles"],"packaged":False,"reason":"Host interpreter identity is recorded; interpreter binary not copied."})
 else:
  m=[n for n,b in private.items() if len(b)==d["bytes"] and sha(b)==d["sha256"]]
  assert len(m)==1
  closure.append({"roles":x["roles"],"packaged":True,"member":m[0]})
assert sum(x["packaged"] for x in closure)==20
critical={
"whole_run/actual_once/RESULT.json":(4566,"df8d345d9f597cf0171547307a265df984665b147c68a19fd7e235f01bbab3a6"),
"whole_run/actual_once/ROW_CERTIFICATES.jsonl":(6035327,"c0db3a0d44c53486816a385469a715e498e8784628ae427273a96beb31cff02a"),
"whole_run/ROOT_TOOL_OBSERVATIONS.private.json":(5639,"033490166d5a4c0078d323400ef8b15fd949ec984313b3116d2df2eb1642c6c1"),
"whole_run/INDEPENDENT_SOURCE_REVIEW.json":(10891,"885f9aeedcc5028c8d844882492fe3cb475e110d53f1d59f4143209e82e5f273")}
for n,(size,digest) in critical.items():assert len(private[n])==size and sha(private[n])==digest
am=json.loads(private["whole_run/actual_once/ARTIFACT_MANIFEST.json"])
for d in am["files"]:
 b=private["whole_run/actual_once/"+d["path"]];assert len(b)==d["bytes"] and sha(b)==d["sha256"]
assert len(am["files"])==2

docs={n:json.loads(b) for n,b in private.items() if n.endswith(".json")}
secret_values=set()
key_rx=re.compile(r"(?:launch_nonce|access_token|refresh_token|authorization|password|credential|capability_token|api_key|private_key)",re.I)
def collect(v,depth=0):
 assert depth<=32
 if isinstance(v,dict):
  for k,x in v.items():
   if key_rx.search(k) and isinstance(x,str) and x and not x.startswith(("REDACTED","OMITTED")):secret_values.add(x)
   collect(x,depth+1)
 elif isinstance(v,list):
  for x in v:collect(x,depth+1)
 elif isinstance(v,str) and v.lstrip().startswith(("{","[")):
  try:q=json.loads(v)
  except (ValueError,TypeError):return
  collect(q,depth+1)
for d in docs.values():collect(d)
assert len(secret_values)==um["sensitive_value_count"]==1
assert all(len(s)>=8 for s in secret_values)
git_rx=re.compile(r"(?<![0-9a-f])[0-9a-f]{40}(?![0-9a-f])")
changes=[]
def compare(a,b,path,depth=0):
 assert depth<=40 and type(a) is type(b)
 if isinstance(a,dict):
  assert set(a)==set(b)
  for k in a:compare(a[k],b[k],path+"/"+k,depth+1)
 elif isinstance(a,list):
  assert len(a)==len(b)
  for i,(x,y) in enumerate(zip(a,b)):compare(x,y,path+"/"+str(i),depth+1)
 elif isinstance(a,str):
  expected=a
  used_secret=any(s in a for s in secret_values)
  for s in secret_values:expected=expected.replace(s,"REDACTED_CAPABILITY_VALUE")
  used_git=bool(git_rx.search(expected))
  expected=git_rx.sub("OMITTED_UNREVIEWED_GIT_OBJECT_LOCATOR",expected)
  assert b==expected
  if a!=b:changes.append({"path":path,"capability_value_removed":used_secret,"git_locator_removed":used_git})
 else:assert a==b
kept=changed=0;rows=[]
for r in um["files"]:
 n=r["original_member"];m=r["public_member"];a=private[n];b=public[m]
 assert {"bytes":len(a),"sha256":sha(a)}==r["original"]
 assert {"bytes":len(b),"sha256":sha(b)}==r["public"]
 assert (a==b) is r["original_bytes_retained"]
 if a==b:
  assert not r["projection_reasons"];kept+=1
 else:
  assert r["projection_reasons"]==["JSON_PUBLIC_PROJECTION"] and n.endswith(".json")
  x=json.loads(a);y=json.loads(b);meta=y.pop("_public_projection")
  assert meta["original_bytes"]==len(a) and meta["original_sha256"]==sha(a)
  assert meta["not_original_bytes"] is True and meta["scientific_source_or_row_reexecution"] is False
  assert meta["omissions"]==["capability credential values where present","unreviewed retrievable Git object locators in JSON provenance where present"]
  prior_meta=x.pop("_public_projection",None)
  if prior_meta is not None:changes.append({"path":n+"/_public_projection","prior_projection_metadata_replaced_with_current_original_byte_identity":True})
  compare(x,y,n);changed+=1
 if n.endswith((".py",".jsonl",".gz")):assert a==b
 rows.append({"original_member":n,"public_member":m,"bytes_retained":a==b,"public_bytes":len(b),"public_sha256":sha(b)})
assert (kept,changed)==(28,6)
for n,b in public.items():
 assert all(s.encode() not in b for s in secret_values)
assert public["whole_run/actual_once/ROW_CERTIFICATES.jsonl"]==private["whole_run/actual_once/ROW_CERTIFICATES.jsonl"]
assert public["whole_run/actual_once/RESULT.json"]==private["whole_run/actual_once/RESULT.json"]
assert public["frozen_saved/head_log.jsonl"]==private["frozen_saved/head_log.jsonl"]
assert public["frozen_saved/panel.jsonl.gz"]==private["frozen_saved/panel.jsonl.gz"]
assert not any(n in sys.modules for n in ("numpy","scipy","torch","ctypes","fractions","random"))

report={"schema":"hepta.whole-ray.archive-integrity-independent-audit.v1","review_pass":True,
"source":source,"intent":intent,
"private_archive":{"bytes":len(praw),"sha256":sha(praw),"members":35},
"public_archive":{"bytes":len(uraw),"sha256":sha(uraw),"members":36},
"original_manifest":{"bytes":len(pmraw),"sha256":sha(pmraw),"files":34},
"projection_manifest":{"bytes":len(umraw),"sha256":sha(umraw),"files":34},
"all_member_crc_and_length_checks_pass":True,"all_unique_safe_names_pass":True,
"all_manifest_member_sha_checks_pass":True,"opaque_scientific_bytes_unchanged":True,
"original_retained":kept,"projected_json":changed,
"projection_semantic_changes":changes,"forbidden_capability_values_remaining":0,
"sensitive_capability_value_count":len(secret_values),"source_input_closure":closure,
"mapping":rows,
"row_json_decodes":0,"exact_fraction_recomputations":0,"new_score_native_model_reference_guard_calls":0,
"scope":"Completed archive bytes, manifests and permitted JSON projection changes only. This audit does not re-run original analysis or recompute certificate margins.",
"elapsed_before_fsync_seconds":time.monotonic()-started}
identity=write("RESULT.json",(json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
d=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(d)
finally:os.close(d)
assert time.monotonic()-started<12
signal.setitimer(signal.ITIMER_REAL,0)
print(json.dumps({"status":"PASS","result":identity,"elapsed_including_fsync_seconds":time.monotonic()-started,"scientific_calls":0}),flush=True)
