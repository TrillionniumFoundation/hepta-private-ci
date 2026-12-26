import ast,collections,hashlib,io,json,os,struct,sys,time,zipfile
from pathlib import Path
request=json.load(sys.stdin);started=time.monotonic()
root=Path(request["root"]);run=root/"first_training_q1";science=run/"science"
out=root/"first_training_q1_coverage_readback";out.mkdir(exist_ok=False)
def record(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def write(name,raw):
 p=out/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb",buffering=0) as f:
  view=memoryview(raw)
  while view:
   n=f.write(view)
   if not n:raise OSError("short write")
   view=view[n:]
  os.fsync(f.fileno())
 if p.read_bytes()!=raw:raise OSError("readback")
 return record(raw)
def emit(name,obj):return write(name,(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
emit("REQUEST.json",request);write("READONLY_COVERAGE.py",request["script"].encode())
archive=root/"first_training_q1.original.zip";archive_raw=archive.read_bytes()
if record(archive_raw)!=request["archive"]:raise ValueError("archive identity")
outer_raw=(run/"FILE_MANIFEST.json").read_bytes();outer=json.loads(outer_raw)
with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
 if z.testzip() is not None:raise ValueError("ZIP CRC")
 names=z.namelist()
 if len(names)!=len(set(names)) or set(names)!=set(outer["files"])|{"FILE_MANIFEST.json"}:raise ValueError("archive members")
 if z.read("FILE_MANIFEST.json")!=outer_raw:raise ValueError("manifest words")
 for name,wanted in outer["files"].items():
  raw=(run/name).read_bytes()
  if record(raw)!=wanted or z.read(name)!=raw:raise ValueError("outer member "+name)
smraw=(science/"FILE_MANIFEST.json").read_bytes();sm=json.loads(smraw)
for name,wanted in sm["files"].items():
 if record((science/name).read_bytes())!=wanted:raise ValueError("science member "+name)
source_raw=(run/"source/SOURCE_MANIFEST.json").read_bytes()
if record(source_raw)["sha256"]!=request["science_manifest"]:raise ValueError("source manifest")
source=json.loads(source_raw)
journal_raw=(science/"data/journal.jsonl").read_bytes();rows=[json.loads(line) for line in journal_raw.splitlines()]
def npy(raw):
 if raw[:6]!=b"\x93NUMPY":raise ValueError("NPY")
 version=tuple(raw[6:8])
 if version==(1,0):size=struct.unpack("<H",raw[8:10])[0];start=10
 elif version in ((2,0),(3,0)):size=struct.unpack("<I",raw[8:12])[0];start=12
 else:raise ValueError("NPY version")
 header=ast.literal_eval(raw[start:start+size].decode("utf-8" if version==(3,0) else "latin1"))
 if set(header)!={"descr","fortran_order","shape"} or header["fortran_order"]:raise ValueError("NPY header")
 body=raw[start+size:];dtype=header["descr"]
 if dtype not in ("<f8","|u1","<i8","|b1","<u8"):raise ValueError("dtype "+repr(dtype))
 count=1
 for size in header["shape"]:
  if type(size) is not int or size<0:raise ValueError("shape")
  count*=size
 width=1 if dtype in ("|u1","|b1") else 8
 if len(body)!=count*width:raise ValueError("array length")
 return {"dtype":dtype,"shape":list(header["shape"]),"words":count,"payload":record(body)},body
inventory={};examples={}
for name in sorted(sm["files"]):
 if not name.endswith(".npz"):continue
 raw=(science/name).read_bytes();arrays={};tree=None
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  if z.testzip() is not None or len(z.namelist())!=len(set(z.namelist())):raise ValueError("NPZ")
  for member in z.namelist():
   if not member.endswith(".npy") or "/" in member:raise ValueError("NPZ member")
   meta,body=npy(z.read(member));arrays[member[:-4]]=meta
   if member=="typed_tree_json.npy":
    if meta["dtype"]!="|u1":raise ValueError("typed tree bytes")
    tree=json.loads(body)
 inventory[name]={"file":record(raw),"arrays":arrays,"typed_tree":tree}
returned=[x for x in rows if x.get("phase")=="returned_call"]
for row in returned:
 p=row["original"]["path"]
 if p not in inventory:
  p=str(Path(p).relative_to(science)) if Path(p).is_absolute() else "data/"+p
 if p not in inventory:raise ValueError("returned original "+p)
 if inventory[p]["file"]!={k:row["original"][k] for k in ("bytes","sha256")}:raise ValueError("returned identity")
 for kind in ("terminal","head_reverse","implicit","head","qvi_step","terminal_reverse"):
  if row["kind"]==kind and kind not in examples:examples[kind]={"event":row,"snapshot":inventory[p]}
extra=[x for x in rows if x.get("phase")=="retained_arrays"]
for row in extra:
 p=row["path"]
 if p not in inventory:p=str(Path(p).relative_to(science)) if Path(p).is_absolute() else "data/"+p
 if p not in inventory or inventory[p]["file"]!={k:row[k] for k in ("bytes","sha256")}:raise ValueError("extra array identity")
failure=json.loads((science/"FAILURE.json").read_bytes())
summary={"schema":"hepta.head-only.failed-first-run.retained-coverage.v1","original_job_exit_code":1,
 "original_failure_unchanged":True,"original_archive":record(archive_raw),"outer_manifest":record(outer_raw),"science_manifest":record(smraw),
 "outer_payloads":len(outer["files"]),"archive_members":len(outer["files"])+1,"science_payloads":len(sm["files"]),
 "source_manifest":record(source_raw),"journal":record(journal_raw),"journal_rows":len(rows),
 "npz_files":len(inventory),"returned_call_snapshots":len(returned),"explicit_array_snapshots":len(extra),
 "phase_counts":dict(collections.Counter(x["phase"] for x in rows)),
 "operator_counts":dict(collections.Counter(x["kind"] for x in returned)),
 "ledger_entered_equal_completed":all(x["entered"]==x["completed"] for x in failure["ledgers"]),
 "return_retention_failures":[r for x in failure["ledgers"] for r in x["return_retention_failures"]],
 "terminal_and_gradient_shapes":{k:{"event":v["event"],"arrays":v["snapshot"]["arrays"],"typed_tree":v["snapshot"]["typed_tree"]} for k,v in examples.items()},
 "new_model_or_optimizer_or_exp_log_calls":0,
 "scope":"Archive/member/NPY structure and journal identity audit only. No recovered final CE/law calculation or selection has run.",
 "readback_wall_seconds":time.monotonic()-started}
emit("ALL_ARRAY_INVENTORY.json",{"files":inventory})
emit("READONLY_RETAINED_COVERAGE.json",summary)
if len(returned)!=546 or len(extra)!=330 or len(inventory)!=876:raise ValueError("fixed saved snapshot counts")
if not summary["ledger_entered_equal_completed"] or summary["return_retention_failures"]:raise ValueError("operator retention")
print(json.dumps({k:v for k,v in summary.items() if k!="terminal_and_gradient_shapes"},sort_keys=True))
print(json.dumps({"out":str(out),"summary":record((out/"READONLY_RETAINED_COVERAGE.json").read_bytes()),
 "inventory":record((out/"ALL_ARRAY_INVENTORY.json").read_bytes()),"examples":{k:v["snapshot"]["typed_tree"] for k,v in examples.items()}},sort_keys=True))
