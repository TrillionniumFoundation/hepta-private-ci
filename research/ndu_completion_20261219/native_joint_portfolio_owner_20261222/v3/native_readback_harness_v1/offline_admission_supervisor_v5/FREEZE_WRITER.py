import ast,hashlib,io,json,os,sys,tarfile
from pathlib import Path
payload=json.load(sys.stdin)
base=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v5")
previous=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v4")
assert hashlib.sha256((previous/"SOURCE_MANIFEST.json").read_bytes()).hexdigest()=="573b91ee956c40284a5c044f864c69431bf0a7c9bb0ceb31e21250d9ad719761"
files=payload["files"]
for name in ("source/owned_copy.py","source/supervisor.py","source/bounded_process.py"):
 assert files[name]==(previous/name).read_text()
for name in ("CACHE_READBACK_SOURCE.py","OWNED_CACHE_READBACK_RESULT.json","INPUT_PIN_RECEIPT.json","V2_CHANGE_ZH.md","V3_CHANGE_ZH.md","V4_CHANGE_ZH.md"):
 assert files[name]==(previous/name).read_text()
old=json.loads((previous/"CONFIG.json").read_bytes());new=json.loads(files["CONFIG.json"])
assert old["phase_budgets"]==new["phase_budgets"] and old["cache_source"]==new["cache_source"]
for key in ("bytes","sha256","plaintext_sha256"):assert old["cache_input_manifest"][key]==new["cache_input_manifest"][key]
assert new["isolation_device_exception"]["allowed_access_mask"]==2
assert new["isolation_device_exception"]["path"]=="/dev/null"
def no_private_fields(value):
 if isinstance(value,dict):
  assert not any(any(tag in key.lower() for tag in ("nonce","session","account","ssh_target")) for key in value)
  for child in value.values():no_private_fields(child)
 elif isinstance(value,list):
  for child in value:no_private_fields(child)
checks=[]
for name,text in files.items():
 path=Path(name);assert not path.is_absolute() and ".." not in path.parts
 if name.endswith(".py"):
  tree=ast.parse(text,filename=name)
  assert not any(isinstance(x,ast.ImportFrom) and x.module=="__future__" for x in ast.walk(tree))
  checks.append(dict(path=name,ast_parse=True,module_imported=False,module_executed=False))
 if name.endswith(".json"):no_private_fields(json.loads(text))
base.mkdir(exist_ok=False,mode=0o700);records=[]
def write(name,data):
 if isinstance(data,str):data=data.encode()
 path=base/name;path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as handle:handle.write(data);handle.flush();os.fsync(handle.fileno())
 records.append(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),lines=0 if name.endswith(".xz") else data.count(b"\n")))
for name,text in files.items():write(name,text)
cache=(previous/"inputs/PINNED_CACHE_INPUTS.json.xz").read_bytes()
assert len(cache)==117944 and hashlib.sha256(cache).hexdigest()=="f0df7bc2794c100640b4f43764f6c804bdceea36164a6048d917fc0fc9b391f9"
write("inputs/PINNED_CACHE_INPUTS.json.xz",cache)
review=dict(schema="hepta.native-offline-admission.static-review.v5",checks=checks,phase="SOURCE_ONLY",
 Landlock_runtime_calls=0,device_open_or_probe_calls=0,Cargo_calls=0,cache_copy_calls=0,Rust_tests=0,Native_runs=0,ast_only=True,
 sole_runtime_change="isolate.py verified /dev/null object WRITE_FILE exception",other_three_runtime_modules_equal_v4=True,
 filesystem_write_permissions_widened=True,exception_scope="one verified character-device object 1:3; no /dev directory grant",
 budgets_unchanged=True,scope="byte freeze and AST parsing only; prior actual jobs retained separately")
write("STATIC_REVIEW.json",json.dumps(review,sort_keys=True,separators=(",",":"))+"\n")
groups=[["source/isolate.py","source/bounded_process.py","source/owned_copy.py"],
 ["source/supervisor.py","CONFIG.json","REQUESTS.json"],
 ["SOURCE_BINDINGS.json","CACHE_READBACK_SOURCE.py","OWNED_CACHE_READBACK_RESULT.json","INPUT_PIN_RECEIPT.json","V2_CHANGE_ZH.md","V3_CHANGE_ZH.md","V4_CHANGE_ZH.md"],
 ["PROTOCOL_ZH.md","V5_CHANGE_ZH.md","FREEZE_WRITER.py","STATIC_REVIEW.json","SOURCE_MANIFEST.json","inputs/PINNED_CACHE_INPUTS.json.xz"]]
manifest=dict(schema="hepta.native-offline-admission.source-manifest.v5",phase="SOURCE_ONLY_NOT_EXECUTED",files=records.copy(),publication_groups=groups)
write("SOURCE_MANIFEST.json",json.dumps(manifest,sort_keys=True,separators=(",",":"))+"\n")
actual={row["path"]:row["lines"] for row in records};assert sorted(actual)==sorted(name for group in groups for name in group)
totals=[sum(actual[name] for name in group) for group in groups];assert all(total<500 for total in totals)
archive=base/"FULL_SOURCE.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for row in records:
  content=(base/row["path"]).read_bytes();info=tarfile.TarInfo(row["path"]);info.size=len(content);info.mtime=0;info.mode=0o644;tar.addfile(info,io.BytesIO(content))
with tarfile.open(archive,"r:xz") as tar:
 members=tar.getmembers();assert len(members)==len(records)
 for member,row in zip(members,records):assert member.name==row["path"] and tar.extractfile(member).read()==(base/row["path"]).read_bytes()
def ident(path):
 data=path.read_bytes();return dict(path=str(path),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
result=dict(manifest=ident(base/"SOURCE_MANIFEST.json"),archive=ident(archive),files=len(records),publication_group_lines=totals,
 AST_only=True,Landlock_runtime_calls=0,device_open_or_probe_calls=0,Cargo_calls=0,Native_calls=0)
with (base/"DELIVERY.json").open("x") as handle:json.dump(result,handle,sort_keys=True);handle.write("\n");handle.flush();os.fsync(handle.fileno())
print(json.dumps(result,sort_keys=True))
