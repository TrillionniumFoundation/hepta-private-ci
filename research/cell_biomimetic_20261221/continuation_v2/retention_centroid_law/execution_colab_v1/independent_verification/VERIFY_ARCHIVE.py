import hashlib,json,sys,tarfile,time,traceback
from pathlib import Path,PurePosixPath
c=json.load(sys.stdin);root=Path(c["output"]);root.mkdir(exist_ok=False)
(root/"VERIFY_ARCHIVE.py").write_text(c["verifier_source"])
(root/"INPUT.json").write_text(json.dumps({k:v for k,v in c.items() if k!="verifier_source"},indent=2)+"\n")
def sha(b):return hashlib.sha256(b).hexdigest()
start=time.perf_counter_ns();cpu=time.process_time_ns()
try:
 raw=Path(c["archive"]).read_bytes()
 assert len(raw)==c["bytes"] and sha(raw)==c["sha256"]
 contents={};total=0
 with tarfile.open(c["archive"],"r:xz") as t:
  for m in t:
   name=PurePosixPath(m.name)
   assert m.isfile() and not name.is_absolute() and ".." not in name.parts and m.name not in contents
   assert m.size<=33554432
   total+=m.size;assert total<=134217728
   b=t.extractfile(m).read();assert len(b)==m.size;contents[m.name]=b
 manifest=json.loads(contents["ARTIFACT_MANIFEST.json"])
 assert set(manifest)==set(contents)-{"ARTIFACT_MANIFEST.json"}
 for name,e in manifest.items():
  assert len(contents[name])==e["bytes"] and sha(contents[name])==e["sha256"]
 for e in c["source_files"]:
  b=contents["centroid_source/"+e["path"]]
  assert len(b)==e["bytes"] and sha(b)==e["sha256"]
 result=json.loads(contents["centroid_evidence/RESULT.json"])
 cloud=json.loads(contents["CLOUD_RESULT.json"])
 assert result["status"]=="PASS_EXACT_CONTINUOUS_COMPANION_AND_CORNER_CHECKS" and result["total_corner_comparisons"]==384 and result["times"]==[0,1,31,127,511]
 assert cloud["status"]=="PASS" and cloud["child_exit_code"]==0
 for name,b in contents.items():
  dest=root/"extracted"/name;dest.parent.mkdir(parents=True,exist_ok=True)
  with dest.open("xb") as f:f.write(b)
 receipt={"status":"PASS_ORIGINAL_ARCHIVE_AND_SOURCE_IDENTITY","archive_bytes":len(raw),"archive_sha256":sha(raw),"members":len(contents),"uncompressed_bytes":total,"source_files_checked":len(c["source_files"]),"original_result":result,"original_cloud_execution":cloud,"new_scientific_executions":0,"wall_ns":time.perf_counter_ns()-start,"cpu_ns":time.process_time_ns()-cpu,"verifier_sha256":sha(c["verifier_source"].encode())}
except BaseException:
 receipt={"status":"FAIL_OR_UNKNOWN_RETAINED","error":traceback.format_exc()};(root/"RESULT.json").write_text(json.dumps(receipt,indent=2)+"\n");raise
(root/"RESULT.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps(receipt,sort_keys=True))
