"""Read-only ZIP identity audit; never imports or executes mathematical modules."""
import hashlib,json,sys,time,zipfile
from pathlib import Path
started=time.monotonic()
def sha(data):return hashlib.sha256(data).hexdigest()
if len(sys.argv)!=3:raise ValueError("public ZIP and private ZIP required")
expected=[
 ("public",28664,"7ba3c45b0389ebdc9d83fd81a4528fb572c5bafa24f6c4962eef3d1f0aa9328f"),
 ("private",51928,"1eb5103affe134f3960aba1c3ed004c0b6071764080d347cf217fbda3d621ff2")]
loaded={};reports=[]
for index,(label,size,digest) in enumerate(expected,1):
 path=Path(sys.argv[index]);raw=path.read_bytes()
 if len(raw)!=size or sha(raw)!=digest:raise ValueError("whole archive identity")
 with zipfile.ZipFile(path) as z:
  entries=z.infolist()
  if len(entries)>32 or len({e.filename for e in entries})!=len(entries):raise ValueError("member names")
  if sum(e.file_size for e in entries)>1024*1024:raise ValueError("uncompressed budget")
  if any(e.is_dir() or e.flag_bits&1 or e.filename.startswith("/") or ".." in e.filename.split("/") for e in entries):raise ValueError("member type")
  data={e.filename:z.read(e) for e in entries}
  if z.testzip() is not None:raise ValueError("CRC failure")
 manifest=json.loads(data["MANIFEST.json"])
 if set(data)-{"MANIFEST.json"}!={item["path"]for item in manifest["files"]}:raise ValueError("manifest membership")
 for item in manifest["files"]:
  member=data[item["path"]]
  if len(member)!=item["bytes"] or sha(member)!=item["sha256"]:raise ValueError("manifest bytes")
 loaded[label]=data
 reports.append(dict(scope=label,bytes=size,sha256=digest,members=len(entries),
                     manifest_files=len(manifest["files"]),CRC_all_members=True,
                     manifest_all_byte_hashes=True))
 if time.monotonic()-started>15:raise TimeoutError("read-only budget")
p=loaded["public"];v=loaded["private"]
if len(p)!=14 or len(v)!=16:raise ValueError("frozen member counts")
for name,data in p.items():
 if name!="MANIFEST.json" and v["attempt/"+name]!=data:raise ValueError("public/private original bytes differ")
if "CHILD_REQUEST.json" in p or "attempt/CHILD_REQUEST.json" not in v:raise ValueError("private request custody")
if sha(p["result/RESULT.json"])!="cf6264b131b56c14fbafc6e97a7823dcf6e8fdc8b0493db31a2f8cf43e55e1d9":raise ValueError("original result binding")
sources={"continuous_count.py":"a1344135ac643ed0848401b8934c26252e42ce8e18e5e2740a5f3d2a497d7c1f","path_oracle.py":"79505c1bbb9efcf1a89b0eb07c7ebc4444cd5081696c0885cfdd2c6ddbf733c4","qualify_reference.py":"96d1b631a29814538f3089ffb543b196492b9bb26ac2c66e1ff5e8e331b0e268"}
for name,digest in sources.items():
 if sha(p["source/"+name])!=digest:raise ValueError("source binding")
terminal=json.loads(p["OUTER_TERMINAL.json"])
child=json.loads(p["CHILD_TERMINAL.json"])
client=json.loads(v["client/PRIVATE_CUSTODY.json"])
status=client["final_status"]
if not terminal["accepted"] or child["exit_code"]!=0 or status["state"]!="succeeded" or status["exit_code"]!=0 or not status["output_complete"] or not status["output_durable"]:raise ValueError("original terminal binding")
if sha(client["request_text"].encode())!="35ccc602a954c0962282ae5f68d2ae7cec21c707bc2a2eeaf28a374450ab81cc":raise ValueError("original request binding")
if time.monotonic()-started>15:raise TimeoutError("final read-only budget")
print(json.dumps(dict(schema="hepta.continuous-prior-math.independent-zip-read.r0",
 accepted=True,archives=reports,shared_original_files=13,source_files_bound=3,
 original_math_outer_exit0_bound=True,original_result_bound=True,
 elapsed_before_print_seconds=time.monotonic()-started,
 candidate_imports=0,oracle_runs=0,new_random_data=0,new_archive_writes=0)),flush=True)
