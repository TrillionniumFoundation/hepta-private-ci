import gzip,hashlib,io,json,os,stat,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin);started=time.monotonic();base=Path(p["base"]);out=Path(p["output"]);out.mkdir(mode=0o700,exist_ok=False)
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def put(name,raw):
 if not isinstance(raw,bytes):raw=(json.dumps(raw,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
 f=out/name;f.parent.mkdir(parents=True,exist_ok=True)
 with f.open("xb") as h:h.write(raw);h.flush();os.fsync(h.fileno())
 assert f.read_bytes()==raw
 return pin(raw)
def read(f):
 assert time.monotonic()-started<45 and f.resolve(strict=True)==f
 a=f.lstat();assert stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=2<<20
 raw=f.read_bytes();b=f.lstat()
 assert all(getattr(a,k)==getattr(b,k) for k in ("st_dev","st_ino","st_size","st_mode","st_mtime_ns","st_ctime_ns"))
 assert len(raw)==a.st_size
 return raw
manifest_raw=read(base/"MANIFEST.json");assert pin(manifest_raw)==p["manifest"]
manifest=json.loads(manifest_raw);expected=manifest["files"]|{"MANIFEST.json":p["manifest"]}
assert set(str(f.relative_to(base)) for f in base.rglob("*") if f.is_file())==set(expected)
bodies={}
for name,identity in expected.items():
 raw=read(base/name);assert pin(raw)==identity;bodies[name]=raw
assert len(bodies)==16 and sum(x["bytes"] for n,x in expected.items() if n!="MANIFEST.json")==manifest["actual_bytes"]
parent=json.loads(bodies["PARENT_RESULT.json"]);driver=json.loads(bodies["worker/DRIVER_RESULT.json"]);result=json.loads(bodies["worker/RESULT.json"])
assert parent["passed"] is True and parent["first_error"] is None and parent["child_exit_code"]==0
assert parent["source_and_runtime_unchanged"] is True and parent["before"]==parent["after"]==driver["before"]==driver["after"]
assert parent["before"]["source"]["publication"]==p["source_publication"]
assert parent["adopted"]["complete"] is True and parent["adopted"]["final_waitid"]=="ECHILD"
assert driver["passed"] is True and driver["first_error"] is None and result["passed"] is True and result["failure"] is None
with gzip.GzipFile(fileobj=io.BytesIO(bodies["worker/CASE_RESULTS.jsonl.gz"])) as f:case_raw=f.read(65537)
assert len(case_raw)<=65536
cases=[json.loads(row) for row in case_raw.splitlines()];assert cases==result["cases"] and len(cases)==53
assert all(row["passed"] is True and row["index"]==i for i,row in enumerate(cases))
assert sum(row["rejection"] is not None for row in cases)==32
put("CASE_RESULTS.jsonl",case_raw)
for name in ("PARENT_RESULT.json","MANIFEST.json","worker/SUBJECT_SUMMARY.json"):put("originals/"+name,bodies[name])
archive=out/"ALL_ORIGINAL_OUTPUTS.tar.xz"
with archive.open("xb") as f:
 with tarfile.open(fileobj=f,mode="w:xz",preset=6) as tar:
  for name,raw in sorted(bodies.items()):
   info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600;info.mtime=0;tar.addfile(info,io.BytesIO(raw))
 f.flush();os.fsync(f.fileno())
with tarfile.open(archive,"r:xz") as tar:
 members=tar.getmembers();assert len(members)==16 and {m.name for m in members}==set(bodies)
 for member in members:
  assert member.isfile() and member.size==len(bodies[member.name])
  with tar.extractfile(member) as f:assert f.read(member.size+1)==bodies[member.name]
assert {name:pin(read(base/name)) for name in expected}==expected
put("ARCHIVE_SOURCE.py",p["source"].encode())
put("ACTUAL_H.json",p["actual_H"])
summary=dict(schema="hepta.hard-mac.qualification-delivery.v1",passed=True,original_files=16,original_bytes=sum(len(x) for x in bodies.values()),archive=pin(archive.read_bytes()),source_publication=p["source_publication"],source_freeze_sha256=p["source_freeze_sha256"],actual_H=p["actual_H"],parent_identity=expected["PARENT_RESULT.json"],finite_cases=53,expected_negative_cases=32,parent_verification=parent["verification"],parent_wall_ns=parent["wall_through_checks_ns"],parent_CPU_ns=parent["parent_CPU_through_checks_ns"],original_outputs_unchanged=True,new_cost_calculations=0,new_LP_solves=0,new_models=0,scope="Saved original output publication only; synthetic qualification does not prove real data cost direction or model improvement.")
put("SUMMARY.json",summary)
files={str(f.relative_to(out)):pin(f.read_bytes()) for f in out.rglob("*") if f.is_file()}
put("DELIVERY_MANIFEST.json",dict(files=files,original_output_manifest=p["manifest"]))
print(json.dumps(dict(passed=True,original_files=16,archive=summary["archive"],summary=pin((out/"SUMMARY.json").read_bytes()),files=len(files)+1),sort_keys=True))
