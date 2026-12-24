"""Freeze builder v4 only: two final stage guards, no runtime executions."""
import ast,difflib,hashlib,io,json,os,resource,sys,tarfile,time
from pathlib import Path
START=time.monotonic();CPU=time.process_time();payload=json.load(sys.stdin)
base=Path("/home/qian-qi/.cache/ndu-native-build-readback-supervisor-282018167c22-v4")
parent=Path("/home/qian-qi/.cache/ndu-native-build-readback-supervisor-282018167c22-v3")
borrowed=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v6")
assert hashlib.sha256((parent/"SOURCE_MANIFEST.json").read_bytes()).hexdigest()=="a4270aa982027a8528e83f88d9383f830016b4f13496219e61557e57c4fc3180"
borrowed_manifest=(borrowed/"SOURCE_MANIFEST.json").read_bytes()
assert hashlib.sha256(borrowed_manifest).hexdigest()=="a567d51fd6c3cf83b20b4650a2a4e2b5f9abeb1da7f4c5daccc61abca8ee550b"
borrowed_checks=[]
for row in json.loads(borrowed_manifest)["files"]:
 data=(borrowed/row["path"]).read_bytes()
 assert len(data)==row["bytes"] and hashlib.sha256(data).hexdigest()==row["sha256"]
 borrowed_checks.append(dict(path=row["path"],bytes=len(data),sha256=row["sha256"]))
files=payload["files"];checks=[]
for name in ("source/readback_process.py","source/seal_receipt.py"):
 assert files[name]==(parent/name).read_text()
expected=(parent/"source/control_common.py").read_text().replace(str(parent),str(base)).replace("execution_v1/build_readback_v3","execution_v1/build_readback_v4")
assert files["source/control_common.py"]==expected
for name in ("source/build.py","source/readback.py"):
 expected=(parent/name).read_text().replace('evidence["final_storage_before_report"]=guard.scan()','evidence["final_storage_before_report"]=guard.scan()\n            guard.check()')
 if name.endswith("/build.py"):
  expected=expected.replace('print(json.dumps(dict(result=item,succeeded=report["succeeded"]),sort_keys=True),flush=True)\n        return 0 if report["succeeded"] else 1',
   'print(json.dumps(dict(result=item,succeeded=report["succeeded"]),sort_keys=True),flush=True)\n        if report["succeeded"]:\n            guard.check()\n        return 0 if report["succeeded"] else 1')
 else:
  expected=expected.replace('print(json.dumps(dict(result=result,succeeded=succeeded),sort_keys=True),flush=True)\n        return 0 if succeeded else 1',
   'print(json.dumps(dict(result=result,succeeded=succeeded),sort_keys=True),flush=True)\n        if succeeded:\n            guard.check()\n        return 0 if succeeded else 1')
 assert files[name]==expected
assert files["BUDGETS.json"]==(parent/"BUDGETS.json").read_text()
snapshot=json.loads(files["V6_METADATA_PREREQUISITES.json"])
for receipt in snapshot["receipts"]:
 assert receipt["exit_code"]==0 and all(receipt[k] is True for k in ("output_complete","output_durable","terminal_publication_confirmed","stdout_eof","stderr_eof"))
 data=Path(receipt["result"]["path"]).read_bytes()
 assert len(data)==receipt["result"]["bytes"] and hashlib.sha256(data).hexdigest()==receipt["result"]["sha256"]
 report=json.loads(data);assert report["succeeded"] is True and report["failure"] is None
 assert report["evidence"]["native_before"]==report["evidence"]["native_after"]
 assert all(c["final_postcondition"]["passed"] and not c["timed_out"] for c in report["actual_commands"])
for name,text in files.items():
 path=Path(name);assert not path.is_absolute() and ".." not in path.parts
 if name.endswith(".py"):
  tree=ast.parse(text,filename=name)
  assert not any(isinstance(n,ast.ImportFrom) and n.module=="__future__" for n in ast.walk(tree))
  checks.append(dict(path=name,ast_parse=True,module_imported=False,module_executed=False))
 if name.endswith(".json"):json.loads(text)
base.mkdir(exist_ok=False,mode=0o700);records=[]
def put(name,value):
 data=value if isinstance(value,bytes) else value.encode() if isinstance(value,str) else (json.dumps(value,sort_keys=True,separators=(",",":"))+"\n").encode()
 path=base/name;path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as h:h.write(data);h.flush();os.fsync(h.fileno())
 records.append(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),lines=data.count(b"\n")))
for name,text in files.items():put(name,text)
patch=""
for name in sorted(k for k in files if k.startswith("source/")):
 patch+="".join(difflib.unified_diff((parent/name).read_text().splitlines(True),files[name].splitlines(True),
  fromfile="v3/"+name,tofile="v4/"+name))
put("SOURCE_V3_TO_V4.patch",patch)
put("BORROWED_SOURCE_POSTREAD.json",dict(source_manifest_sha256=hashlib.sha256(borrowed_manifest).hexdigest(),
 actual_after_metadata_readback=True,files=borrowed_checks,runtime_module_imports=0,
 scope="Separate current byte readback; original metadata RESULT objects not changed"))
put("STATIC_REVIEW.json",dict(schema="hepta.native-build-readback.static-review.v4",checks=checks,phase="SOURCE_ONLY",
 AST_only=True,metadata_reexecuted=False,Cargo_calls=0,Native_calls=0,old_Rust_tests=0,
 synthetic_timeout_tests=0,budgets_byte_equal_v3=True,borrowed_v6_source_unchanged=True,
 stream_helper_byte_equal_v3=True,seal_byte_equal_v3=True,post_report_failure_requires_nonzero_H=True,
 only_semantic_runtime_change="build/readback final scan check plus post-fsync/flush check before returning zero"))
groups=[["source/control_common.py","source/build.py","source/seal_receipt.py"],
 ["source/readback_process.py","source/readback.py","SOURCE_BINDINGS.json"],
 ["REQUESTS.json","BUDGETS.json","PROTOCOL_ZH.md","FREEZE_WRITER.py","STATIC_REVIEW.json","SOURCE_MANIFEST.json","V6_METADATA_PREREQUISITES.json","BORROWED_SOURCE_POSTREAD.json"],
 ["REVIEW_NOTE_ZH.md","SOURCE_V3_TO_V4.patch"]]
put("SOURCE_MANIFEST.json",dict(schema="hepta.native-build-readback.source-manifest.v4",phase="SOURCE_ONLY",
 files=records.copy(),publication_groups=groups))
line_by={r["path"]:r["lines"] for r in records}
assert sorted(line_by)==sorted(n for g in groups for n in g)
totals=[sum(line_by[n] for n in g) for g in groups];assert all(n<500 for n in totals)
archive=base/"FULL_SOURCE.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for row in records:
  data=(base/row["path"]).read_bytes();assert hashlib.sha256(data).hexdigest()==row["sha256"]
  info=tarfile.TarInfo(row["path"]);info.size=len(data);info.mtime=0;info.mode=0o644;tar.addfile(info,io.BytesIO(data))
with tarfile.open(archive,"r:xz") as tar:
 members=tar.getmembers();assert len(members)==len(records)
 for member,row in zip(members,records):assert member.name==row["path"] and tar.extractfile(member).read()==(base/row["path"]).read_bytes()
private=Path("/home/qian-qi/.cache/ndu-native-offline-admission-private-review-282018167c22-v6/actual_execution_v1")
private.mkdir(parents=True,exist_ok=True,mode=0o700)
private_path=private/"COMPLETE_METADATA_CHAIN_01.private.json"
data=(json.dumps(payload["private_metadata_chain"],sort_keys=True,separators=(",",":"))+"\n").encode()
with private_path.open("xb") as h:os.chmod(private_path,0o600);h.write(data);h.flush();os.fsync(h.fileno())
def ident(path):
 data=path.read_bytes();return dict(path=str(path),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
result=dict(manifest=ident(base/"SOURCE_MANIFEST.json"),archive=ident(archive),files=len(records),group_lines=totals,
 private_actual_metadata=ident(private_path),AST_only=True,byte_readback=True,Cargo_calls=0,Native_calls=0,
 usage=dict(wall_seconds=time.monotonic()-START,cpu_seconds=time.process_time()-CPU,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
with (base/"DELIVERY.json").open("x") as h:json.dump(result,h,sort_keys=True);h.write("\n");h.flush();os.fsync(h.fileno())
print(json.dumps(result,sort_keys=True),flush=True)
