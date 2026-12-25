"""Freeze builder v3 source only; derive the stdin adapter from pinned v6."""
import ast,difflib,hashlib,io,json,os,sys,tarfile
from pathlib import Path
payload=json.load(sys.stdin)
base=Path("/home/qian-qi/.cache/ndu-native-build-readback-supervisor-282018167c22-v3")
files=payload["files"]
borrowed=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v6")
assert hashlib.sha256((borrowed/"SOURCE_MANIFEST.json").read_bytes()).hexdigest()=="a567d51fd6c3cf83b20b4650a2a4e2b5f9abeb1da7f4c5daccc61abca8ee550b"
parent=Path("/home/qian-qi/.cache/ndu-native-build-readback-supervisor-282018167c22-v2")
assert hashlib.sha256((parent/"SOURCE_MANIFEST.json").read_bytes()).hexdigest()=="1e3b2ab6e8b1a6592f5429ecabbc375f740d0a7876c85fc521d49416abdef713"
old_budget=json.loads((parent/"BUDGETS.json").read_bytes());new_budget=json.loads(files["BUDGETS.json"])
assert {k:v for k,v in old_budget.items() if k!="shared_owned_tree"}=={k:v for k,v in new_budget.items() if k!="shared_owned_tree"}
checks=[]
for name,text in files.items():
 path=Path(name);assert not path.is_absolute() and ".." not in path.parts
 if name.endswith(".py"):
  tree=ast.parse(text,filename=name)
  assert not any(isinstance(n,ast.ImportFrom) and n.module=="__future__" for n in ast.walk(tree))
  checks.append(dict(path=name,ast_parse=True,imported_or_executed=False))
 if name.endswith(".json"):json.loads(text)
prior=(borrowed/"source/bounded_process.py").read_text()
body=prior[prior.index("def command("):]
assert body.count("LOG_BYTES")==1
body=body.replace("def command(logdir, name, argv, cwd, overrides, seconds, guard):","def input_command(logdir, name, argv, cwd, overrides, seconds, guard, input_path):")
body=body.replace('with open("/dev/null", "rb", buffering=0) as null_input:','with input_path.open("rb", buffering=0) as null_input:')
body=body.replace('available = max(0, LOG_BYTES-sum(x["stored"] for x in counts.values()))','available = max(0, 131072-row["stored"])')
body=body.replace('"COMBINED_OUTPUT_CAP"','"NATIVE_OUTPUT_STREAM_CAP"')
body=body.replace("environment_overrides=overrides, command_wall_seconds=seconds, usage_before=before))","environment_overrides=overrides, command_wall_seconds=seconds, usage_before=before,\n        stdin=identity(input_path), per_stream_byte_limit=131072))")
body=body.replace("returncode=code, launch_error=launch_error, stop_reason=reason, streams=counts,","returncode=code, child_created=process is not None, launch_error=launch_error, stop_reason=reason, streams=counts,")
header='"""Bounded fixed-input capture derived from pinned v6, including its final deadline gate."""\nimport os\nimport selectors\nimport signal\nimport subprocess\nimport time\nfrom bounded_process import final_command_check, identity, write_json\n\n'
assert files["source/readback_process.py"]==header+body
assert 'final = final_command_check(started, seconds, guard)' in body
base.mkdir(exist_ok=False,mode=0o700);records=[]
def put(name,data):
 if isinstance(data,str):data=data.encode()
 path=base/name;path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as h:h.write(data);h.flush();os.fsync(h.fileno())
 records.append(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),lines=data.count(b"\n")))
for name,text in files.items():put(name,text)
patch=""
for name in sorted(k for k in files if k.startswith("source/")):
 patch+="".join(difflib.unified_diff((parent/name).read_text().splitlines(True),files[name].splitlines(True),
  fromfile="v2/"+name,tofile="v3/"+name))
put("SOURCE_V2_TO_V3.patch",patch)
review=dict(schema="hepta.native-build-readback.static-review.v3",checks=checks,stream_helper_derivation_verified=True,
 phase="SOURCE_ONLY",Cargo_calls=0,Native_calls=0,old_Rust_tests=0,metadata_reexecuted=False,
 runtime_authorized=False,compiled_type_correctness_unknown=True,AST_only=True,
 parent_v2_preserved=True,time_RAM_CPU_byte_budgets_equal_v2=True,shared_final_helper="pinned v6 bounded_process.final_command_check",
 final_helper_executed=False,synthetic_timeout_experiments=0,
 admission_binding="v6 source only; real three-stage success is mandatory and not presumed",
 review_changes=["preserved OWNER-through-fsync/flush and fresh-directory-only failure handling",
 "shared final command/program deadline gate after settled child and finalized streams",
 "explicit final_postcondition and timed_out checks at metadata/build/Git/seal/Native consumers"])
put("STATIC_REVIEW.json",json.dumps(review,sort_keys=True,separators=(",",":"))+"\n")
groups=[["source/control_common.py","source/build.py","source/seal_receipt.py"],
 ["source/readback_process.py","source/readback.py","SOURCE_BINDINGS.json"],
 ["REQUESTS.json","BUDGETS.json","PROTOCOL_ZH.md","FREEZE_WRITER.py","STATIC_REVIEW.json","SOURCE_MANIFEST.json"],
 ["REVIEW_NOTE_ZH.md","SOURCE_V2_TO_V3.patch"]]
manifest=dict(schema="hepta.native-build-readback.source-manifest.v3",phase="SOURCE_ONLY",files=records.copy(),publication_groups=groups)
put("SOURCE_MANIFEST.json",json.dumps(manifest,sort_keys=True,separators=(",",":"))+"\n")
lines={r["path"]:r["lines"] for r in records}
assert sorted(lines)==sorted(n for g in groups for n in g)
totals=[sum(lines[p] for p in g) for g in groups];assert all(n<500 for n in totals)
archive=base/"FULL_SOURCE.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for r in records:
  data=(base/r["path"]).read_bytes();assert hashlib.sha256(data).hexdigest()==r["sha256"]
  item=tarfile.TarInfo(r["path"]);item.size=len(data);item.mtime=0;item.mode=0o644;tar.addfile(item,io.BytesIO(data))
with tarfile.open(archive,"r:xz") as tar:
 members=tar.getmembers();assert len(members)==len(records)
 for m,r in zip(members,records):assert m.name==r["path"] and tar.extractfile(m).read()==(base/r["path"]).read_bytes()
def ident(path):
 data=path.read_bytes();return dict(path=str(path),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
result=dict(manifest=ident(base/"SOURCE_MANIFEST.json"),archive=ident(archive),files=len(records),group_lines=totals,AST_only=True,Cargo_calls=0,Native_calls=0)
with (base/"DELIVERY.json").open("x") as h:json.dump(result,h,sort_keys=True);h.write("\n");h.flush();os.fsync(h.fileno())
print(json.dumps(result,sort_keys=True),flush=True)
