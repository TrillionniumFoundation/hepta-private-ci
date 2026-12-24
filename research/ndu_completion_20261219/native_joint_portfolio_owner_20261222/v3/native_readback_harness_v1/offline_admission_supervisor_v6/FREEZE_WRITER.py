"""Freeze v6 source and byte evidence; AST only, no runtime module import."""
import ast,difflib,hashlib,io,json,os,sys,tarfile
from pathlib import Path
payload=json.load(sys.stdin)
base=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v6")
previous=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v5")
assert hashlib.sha256((previous/"SOURCE_MANIFEST.json").read_bytes()).hexdigest()=="96344eb4867fc502ddb55cd3815f4e091b0c7444e5fda93f58a147b1f90b5c94"
files=payload["files"]
for name in ("source/isolate.py","source/owned_copy.py","source/supervisor.py"):
 assert files[name]==(previous/name).read_text()
for name in ("CACHE_READBACK_SOURCE.py","OWNED_CACHE_READBACK_RESULT.json","INPUT_PIN_RECEIPT.json","V2_CHANGE_ZH.md","V3_CHANGE_ZH.md","V4_CHANGE_ZH.md","V5_CHANGE_ZH.md"):
 assert files[name]==(previous/name).read_text()
old_bp=(previous/"source/bounded_process.py").read_text()
parts=payload["bounded_patch"]
expected=old_bp.replace("LOG_BYTES = 64 * 1024**2\n","LOG_BYTES = 64 * 1024**2\nFILE_COUNT_LIMIT = 88000\n").replace("if files > 50000:","if files > FILE_COUNT_LIMIT:")
expected=expected.replace("def command(logdir, name, argv, cwd, overrides, seconds, guard):",parts["helper"]+"def command(logdir, name, argv, cwd, overrides, seconds, guard):")
assert parts["original"] in expected
expected=expected.replace(parts["original"],parts["changed"])
assert files["source/bounded_process.py"]==expected
old=json.loads((previous/"CONFIG.json").read_bytes());new=json.loads(files["CONFIG.json"])
assert old["phase_budgets"]==new["phase_budgets"] and old["cache_source"]==new["cache_source"]
assert old["isolation_device_exception"]==new["isolation_device_exception"]
for key in ("bytes","sha256","plaintext_sha256"):assert old["cache_input_manifest"][key]==new["cache_input_manifest"][key]
profile=json.loads(files["RESOURCE_PROFILE.json"])
assert profile["file_count_limit"]==88000 and profile["envelope"]==87898
archive_root=Path(profile["source_root"])
assert hashlib.sha256((archive_root/"MANIFEST.json").read_bytes()).hexdigest()==profile["source_manifest_sha256"]
assert hashlib.sha256((archive_root/"RESULT.json").read_bytes()).hexdigest()==profile["source_result_sha256"]
assert files["ARCHIVE_METADATA_RESULT.json"]==(archive_root/"RESULT.json").read_text()
receipt=json.loads(files["ARCHIVE_METADATA_RECEIPT.json"])
assert receipt["status"]["exit_code"]==0 and all(receipt["status"][k] for k in ("output_complete","output_durable","terminal_publication_confirmed"))
assert receipt["streams"]["stdout"]["eof"] and receipt["streams"]["stderr"]["eof"]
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
patch="".join(difflib.unified_diff(old_bp.splitlines(True),expected.splitlines(True),fromfile="v5/source/bounded_process.py",tofile="v6/source/bounded_process.py"))
write("BOUNDED_PROCESS_V5_TO_V6.patch",patch)
cache=(previous/"inputs/PINNED_CACHE_INPUTS.json.xz").read_bytes()
assert len(cache)==117944 and hashlib.sha256(cache).hexdigest()=="f0df7bc2794c100640b4f43764f6c804bdceea36164a6048d917fc0fc9b391f9"
write("inputs/PINNED_CACHE_INPUTS.json.xz",cache)
review=dict(schema="hepta.native-offline-admission.static-review.v6",checks=checks,phase="SOURCE_ONLY",
 runtime_module_imports=0,runtime_module_calls=0,Cargo_calls=0,cache_copy_calls=0,Rust_tests=0,Native_runs=0,
 changed_runtime_modules=["source/bounded_process.py"],other_three_runtime_modules_equal_v5=True,
 file_count_limit_old=50000,file_count_limit_new=88000,time_RAM_CPU_directory_byte_limits_unchanged=True,
 filesystem_network_permissions_equal_v5=True,existing_failures_unchanged=True,
 final_deadline_check_added=True,final_check_executed=False,byte_archive_readback=True)
write("STATIC_REVIEW.json",json.dumps(review,sort_keys=True,separators=(",",":"))+"\n")
groups=[["source/isolate.py","source/bounded_process.py","source/owned_copy.py"],
 ["source/supervisor.py","CONFIG.json","REQUESTS.json"],
 ["SOURCE_BINDINGS.json","CACHE_READBACK_SOURCE.py","OWNED_CACHE_READBACK_RESULT.json","INPUT_PIN_RECEIPT.json","V2_CHANGE_ZH.md","V3_CHANGE_ZH.md","V4_CHANGE_ZH.md","V5_CHANGE_ZH.md"],
 ["PROTOCOL_ZH.md","V6_CHANGE_ZH.md","RESOURCE_PROFILE.json","ARCHIVE_METADATA_RESULT.json","ARCHIVE_METADATA_RECEIPT.json","BOUNDED_PROCESS_V5_TO_V6.patch","FREEZE_WRITER.py","STATIC_REVIEW.json","SOURCE_MANIFEST.json","inputs/PINNED_CACHE_INPUTS.json.xz"]]
manifest=dict(schema="hepta.native-offline-admission.source-manifest.v6",phase="SOURCE_ONLY_NOT_EXECUTED",files=records.copy(),publication_groups=groups)
write("SOURCE_MANIFEST.json",json.dumps(manifest,sort_keys=True,separators=(",",":"))+"\n")
actual={row["path"]:row["lines"] for row in records};assert sorted(actual)==sorted(name for group in groups for name in group)
totals=[sum(actual[name] for name in group) for group in groups];assert all(total<500 for total in totals)
archive=base/"FULL_SOURCE.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for row in records:
  content=(base/row["path"]).read_bytes();assert hashlib.sha256(content).hexdigest()==row["sha256"]
  info=tarfile.TarInfo(row["path"]);info.size=len(content);info.mtime=0;info.mode=0o644;tar.addfile(info,io.BytesIO(content))
with tarfile.open(archive,"r:xz") as tar:
 members=tar.getmembers();assert len(members)==len(records)
 for member,row in zip(members,records):assert member.name==row["path"] and tar.extractfile(member).read()==(base/row["path"]).read_bytes()
private=Path("/home/qian-qi/.cache/ndu-native-offline-admission-private-review-282018167c22-v6")
private.mkdir(exist_ok=True,mode=0o700)
data=(json.dumps(payload["private_archive_execution"],sort_keys=True,separators=(",",":"))+"\n").encode()
private_file=private/"ARCHIVE_METADATA_H_EXECUTION_01.private.json"
with private_file.open("xb") as h:os.chmod(private_file,0o600);h.write(data);h.flush();os.fsync(h.fileno())
def ident(path):
 data=path.read_bytes();return dict(path=str(path),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
result=dict(manifest=ident(base/"SOURCE_MANIFEST.json"),archive=ident(archive),files=len(records),publication_group_lines=totals,
 private_archive_H=ident(private_file),AST_only=True,byte_readback=True,Cargo_calls=0,Native_calls=0)
with (base/"DELIVERY.json").open("x") as h:json.dump(result,h,sort_keys=True);h.write("\n");h.flush();os.fsync(h.fileno())
print(json.dumps(result,sort_keys=True),flush=True)
