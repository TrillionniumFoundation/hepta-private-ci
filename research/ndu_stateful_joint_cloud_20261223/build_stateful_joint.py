"""Source-only assembly for the frozen single stateful joint request.

This builder uses only standard-library byte/AST operations. It neither imports
the candidate modules nor plans, allocates, submits or evaluates any runtime.
"""
import argparse
import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import zipfile
import zlib

PARENT_MANIFEST_SHA="69f0fd9023b8808d07f66cbd05efb170bc1f5c2f68e48f6344204e73b5dcb06e"
STATEFUL_MANIFEST_SHA="c782581f1f0962243ea9d4f7c593395638be2039e899222a854ac3841073df3a"
ACTUAL_MANIFEST_SHA="6ff0e711709c3c384a416237fa0b55e093b72b26635897a502876ca03d4999f3"
INPUTS={
 "head8.f32le":{"bytes":3308588,"sha256":"90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654"},
 "stateful_train_inputs.private.zip":{"bytes":580684,"sha256":"6689b628aed6014f15ddccbf28e14f233549e1dda772d32f721fb1db87f7046d"}}
PARTS=["stateful_joint_results.part%02d"%i for i in range(1,25)]
USER_ARTIFACTS=PARTS+["stateful_joint_artifact_index.json","stateful_joint_execution_status.json"]
AUTOMATIC_ARTIFACTS=["hepta-input-attestation.json","hepta-process-resources.json"]

def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def git_identity(raw):
 return dict(identity(raw),git_blob_sha1=hashlib.sha1(
  b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())
def encoded(value):
 return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def unique_json(raw):
 def pairs(rows):
  d={}
  for k,v in rows:
   if k in d:raise ValueError("Duplicate JSON key")
   d[k]=v
  return d
 def bad(x):raise ValueError("Nonfinite JSON")
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def relative(name):
 if type(name)is not str:raise TypeError("String source path")
 p=Path(name)
 if not name or p.is_absolute() or str(p)!=name or ".." in p.parts:raise ValueError("Source path")
 return p
def read(path,cap=4<<20):
 path=Path(path)
 if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError("Symlink")
 before=path.lstat()
 if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>cap:raise ValueError("File cap/type")
 raw=path.read_bytes();after=path.lstat()
 fields=("st_dev","st_ino","st_size","st_mode","st_nlink","st_mtime_ns","st_ctime_ns")
 if len(raw)!=before.st_size or any(getattr(before,k)!=getattr(after,k) for k in fields):raise ValueError("File changed")
 return raw
def put(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 if read(path,max(4<<20,len(raw)))!=raw:raise ValueError("Readback mismatch")
def sha_pin(value):
 if type(value)is not str or not re.fullmatch("[a-f0-9]{64}",value):raise ValueError("Complete external SHA required")
 return value
def entry(template,payload):
 text=template.decode()
 for token in ("__PAYLOAD_B64__","__PAYLOAD_SHA256__"):
  if text.count(token)!=1:raise ValueError("One template token required")
 raw=text.replace("__PAYLOAD_B64__",base64.b64encode(zlib.compress(payload,9)).decode())
 raw=raw.replace("__PAYLOAD_SHA256__",identity(payload)["sha256"]).encode()
 ast.parse(raw)
 if len(raw)>262144:raise ValueError("Installed ENTRY size cap")
 return raw

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--locations",required=True)
 p.add_argument("--locations-sha256",required=True)
 p.add_argument("--output",required=True)
 p.add_argument("--request-id",required=True)
 a=p.parse_args();os.umask(0o077)
 location_words=read(a.locations)
 if identity(location_words)["sha256"]!=sha_pin(a.locations_sha256):raise ValueError("Frozen location/configuration pins")
 location=unique_json(location_words)
 out=Path(a.output)
 if not out.is_absolute():raise ValueError("Absolute private build output required")
 resolved_out=out.resolve()
 roots=[Path(location[k]).resolve() for k in ("parent_root","stateful_root","actual_root",
       "joint_root","actual_panel_root","template_root","input_root")]
 if any(resolved_out==root or resolved_out.is_relative_to(root) or root.is_relative_to(resolved_out)
        for root in roots):raise ValueError("Build output must not overlap immutable source/input roots")
 if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}",a.request_id):raise ValueError("Explicit task identifier")
 out.mkdir(mode=0o700)
 files,observed={},{}
 def original(path,descriptor=None):
  raw=read(path);observed[str(Path(path))]=identity(raw)
  if descriptor is not None and identity(raw)!={k:descriptor[k] for k in ("bytes","sha256")}:
   raise ValueError("Original source/input identity differs: "+str(path))
  return raw
 def add(name,raw):
  relative(name)
  if name.startswith("input/") or name=="ENTRY.py":raise ValueError("Reserved closure namespace")
  if name in files:
   if files[name]!=raw:raise ValueError("Conflicting logical source")
   return
  if name.endswith(".py"):ast.parse(raw)
  elif name.endswith(".json"):unique_json(raw)
  files[name]=raw
 def component(root,pin,prefix):
  root=Path(root);raw=original(root/"SOURCE_MANIFEST.json")
  if identity(raw)["sha256"]!=sha_pin(pin):raise ValueError("Frozen component manifest")
  manifest=unique_json(raw);add(prefix+"/SOURCE_MANIFEST.json",raw)
  for name,d in manifest["files"].items():
   add(prefix+"/"+name,original(root/relative(name),d))
 parent=Path(location["parent_root"])
 parent_words=original(parent/"SOURCE_MANIFEST.json")
 if identity(parent_words)["sha256"]!=PARENT_MANIFEST_SHA:raise ValueError("Original carry/DAG source closure")
 parent_manifest=unique_json(parent_words)
 for name,d in parent_manifest["files"].items():
  if name.startswith(("carry/","core/","dag/")):
   add(name,original(parent/"source"/relative(name),d))
 add("lineage/COMBINED_SOURCE_MANIFEST.json",parent_words)
 component(location["stateful_root"],STATEFUL_MANIFEST_SHA,"stateful")
 component(location["actual_root"],ACTUAL_MANIFEST_SHA,"actual")
 component(location["joint_root"],location["joint_manifest_sha256"],"joint")
 component(location["actual_panel_root"],location["actual_panel_manifest_sha256"],"actual_panel")
 template_root=Path(location["template_root"])
 template=original(template_root/"ENTRY_TEMPLATE.py",location["template"])
 for name,d in location["transport_sources"].items():
  add("execution/"+name,original(template_root/relative(name),d))
 if not 1<=len(files)<=96:raise ValueError("Finite complete source closure count")
 inp=Path(location["input_root"])
 declarations=[];input_words={}
 for name,d in INPUTS.items():
  path=inp/name;raw=original(path,d)
  if path.stat().st_mode&0o077:raise ValueError("Private original input permissions")
  input_words[name]=raw
  declarations.append({"name":name,"path":str(path),"bytes":len(raw),"sha256":d["sha256"]})
 private={"schema":"hepta-private-input-manifest-v1","owning_task":a.request_id,
          "is_private":True,"license_name":location["private_license_source_label"],
          "total_bytes":sum(d["bytes"] for d in declarations),"files":declarations}
 if (not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}",private["license_name"])
     or not 1<=len(declarations)<=16 or any(not 0<d["bytes"]<=4<<20 for d in declarations)
     or private["total_bytes"]>8<<20):raise ValueError("Installed declared private input contract")
 private_raw=encoded(private)
 if len(private_raw)>128<<10:raise ValueError("Private declaration cap")
 native_mem=io.BytesIO()
 with zipfile.ZipFile(native_mem,"w",zipfile.ZIP_STORED,allowZip64=False) as z:
  for name,raw in [("manifest.json",private_raw)]+list(input_words.items()):
   info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3
   info.external_attr=(stat.S_IFREG|0o600)<<16;z.writestr(info,raw)
 native_words=native_mem.getvalue()
 if len(native_words)>9<<20:raise ValueError("Installed private native ZIP cap")
 config=unique_json(original(Path(location["configuration_template"]),location["configuration_template_identity"]))
 if config.get("schema")!="stateful-joint-single-execution-v1":raise ValueError("Final one-run schema")
 if config.get("request_id")!=a.request_id:raise ValueError("Task ownership bound before build")
 if any(v is None for v in config.values()):raise ValueError("No final placeholder values")
 if config["inputs"]!=INPUTS or config["declared_artifacts"]!=USER_ARTIFACTS:raise ValueError("Frozen I/O contract")
 config["private_manifest"]=identity(private_raw)
 config["scientific_component_manifests"]={
  "stateful":STATEFUL_MANIFEST_SHA,"actual":ACTUAL_MANIFEST_SHA,
  "joint":sha_pin(location["joint_manifest_sha256"]),
  "actual_panel":sha_pin(location["actual_panel_manifest_sha256"])}
 for row in config["modules"]:
  if row["path"] not in files:raise ValueError("Missing runtime source module")
 if config["io_module_path"] not in files:raise ValueError("Missing pure storage source")
 envelope={"schema":"stateful-joint-source-envelope-v1","configuration":config,
  "files":[{"name":n,**identity(raw),"text":raw.decode()} for n,raw in sorted(files.items())]}
 payload=encoded(envelope)
 if len(payload)>768<<10:raise ValueError("Bounded local embedded-source envelope")
 executable=entry(template,payload)
 for name,raw in files.items():put(out/"source"/relative(name),raw)
 contents={"ENTRY.py":executable,"EMBEDDED_PAYLOAD.json":payload,
  "CONFIGURATION.json":encoded(config),"PRIVATE_INPUT_MANIFEST.private.json":private_raw,
  "PRIVATE_NATIVE_INPUT.original.zip":native_words,
  "SOURCE_LOCATIONS.private.json":location_words,"DECLARED_ARTIFACTS.json":encoded(USER_ARTIFACTS)}
 for name,raw in contents.items():put(out/name,raw)
 manifest={"schema":"stateful-joint-complete-execution-source-v1",
  "files":{n:git_identity(v) for n,v in sorted(files.items())},
  "entry":git_identity(executable),"payload":git_identity(payload),
  "configuration":git_identity(encoded(config)),"candidate_imports":0}
 manifest_words=encoded(manifest);put(out/"SOURCE_MANIFEST.json",manifest_words)
 after={path:identity(read(path)) for path in observed}
 if after!=observed:raise ValueError("Source or input after identity differs")
 receipt={"schema":"stateful-joint-source-build-v1","passed":True,"request_id":a.request_id,
  "source_before":observed,"source_after":after,"source_file_count":len(files),
  "source_raw_bytes":sum(map(len,files.values())),"entry":git_identity(executable),
  "payload":git_identity(payload),"configuration":git_identity(encoded(config)),
  "source_manifest":git_identity(manifest_words),"private_manifest":identity(private_raw),
  "native_private_input_archive":identity(native_words),"private_inputs":INPUTS,
  "byte_categories":{"declared_private_input_raw_max8MiB":private["total_bytes"],
    "private_manifest_separate_max128KiB":len(private_raw),
    "native_input_archive_separate_max9MiB":len(native_words),
    "entry_source_separate_max256KiB":len(executable),
    "internal_source_envelope_max768KiB":len(payload)},
  "user_declared_artifacts":USER_ARTIFACTS,"automatic_native_artifacts":AUTOMATIC_ARTIFACTS,
  "provider_logs":["stdout","stderr"],"complete_original_count":30,
  "candidate_imports":0,"scientific_executions":0,"provider_operations":0}
 put(out/"BUILD_RECEIPT.json",encoded(receipt))
 print(json.dumps({k:receipt[k] for k in ("passed","request_id","source_file_count","source_raw_bytes",
       "entry","payload","configuration","source_manifest","private_manifest","native_private_input_archive")},
       sort_keys=True))

if __name__=="__main__":main()
