#!/usr/bin/env python3
"""Seal existing native HIA evidence; no program evaluation or training."""
import base64,hashlib,io,json,os,pathlib,stat,tarfile
R=pathlib.Path("/home/qian-qi/hepta-circuit-gain-dcd208d0bfcd")
B=R/"HIA_ROW4_PUBLICATION_BUNDLE.json"
data=B.read_bytes()
if hashlib.sha256(data).hexdigest()!="93bb9d838f7cd8a7215d103c904ff7f231992fbe883ed40230698b3d5ea40221": raise RuntimeError("bundle pin")
bundle=json.loads(data)
files={}
for x in bundle["files"]:
 name=x["name"]
 if name in files or pathlib.PurePosixPath(name).is_absolute() or ".." in pathlib.PurePosixPath(name).parts: raise RuntimeError("bad member")
 raw=base64.b64decode(x["content"],validate=True) if x["encoding"]=="base64" else x["content"].encode()
 if x.get("expected_sha256") and hashlib.sha256(raw).hexdigest()!=x["expected_sha256"]: raise RuntimeError("artifact pin "+name)
 files[name]=raw
def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
manifest={"schema":"hepta.hia-row4.existing-evidence-archive.v1","native_source_job":"1a24c5e5de2-e37d-147c9","files":[{"name":n,**identity(raw)} for n,raw in sorted(files.items())],"original_context_failures_preserved":True,"new_evaluations":0,"new_training":0,"adopted":False}
files["ARCHIVE_MEMBERS.json"]=(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode()
os.umask(0o077)
O=R/"hia-row4-publication-01";O.mkdir(mode=0o700,exist_ok=False)
for n,raw in files.items():
 with (O/n).open("xb") as f:f.write(raw)
arc=O/"hia-row4-native-evidence.tar.xz"
with arc.open("xb") as out:
 with tarfile.open(fileobj=out,mode="w:xz",preset=6) as tf:
  for n,raw in sorted(files.items()):
   ti=tarfile.TarInfo(n);ti.size=len(raw);ti.mode=0o600;ti.mtime=0
   tf.addfile(ti,io.BytesIO(raw))
 out.flush();os.fsync(out.fileno())
with tarfile.open(arc,"r:xz") as tf:
 if {x.name for x in tf.getmembers()}!=set(files):raise RuntimeError("archive members")
 for x in tf.getmembers():
  if not x.isfile() or tf.extractfile(x).read()!=files[x.name]:raise RuntimeError("archive roundtrip")
pub=[]
prefix="qualification/decentralized_learning_20261206/hia_circuit_row4/"
for n in ["README.zh-CN.md","PROTOCOL.json","ARCHIVE_MEMBERS.json","row4.hia","WORKLOAD.json","OBJECTIVE.json","COST_POLICY.json","hia-row4-native-evidence.tar.xz"]:
 raw=(O/n).read_bytes();pub.append({"path":prefix+n,"native_path":str(O/n),**identity(raw),"encoding":"base64" if n.endswith(".xz") else "utf-8"})
receipt={"schema":"hepta.hia-row4.publication-manifest.v1","entries":pub,"archive_members":len(files),"all_members_roundtripped":True,"source_bundle_sha256":hashlib.sha256(data).hexdigest(),"new_execution":False,"adopted":False}
with (O/"PUBLICATION_MANIFEST.json").open("x") as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps(receipt,sort_keys=True),flush=True)
for n in ["OUTER_EXECUTION.json","raw/EXECUTION.json","ARCHIVE_RECEIPT.json","ARCHIVE_MEMBERS.json"]:
 p=R/"attempt-01"/n
 print(json.dumps({"gain_path":n,"exists":p.is_file(),"content":p.read_text() if p.is_file() and p.stat().st_size<65536 else None},sort_keys=True),flush=True)
