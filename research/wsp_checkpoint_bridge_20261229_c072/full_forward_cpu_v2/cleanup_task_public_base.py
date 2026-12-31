import hashlib,json,os,pathlib,stat,sys,time
ROOT=pathlib.Path("/home/qq/c072-wsp-laya-cpu-20261229-v1")
def sha(path):
 h=hashlib.sha256()
 with path.open("rb") as f:
  for chunk in iter(lambda:f.read(2**20),b""):h.update(chunk)
 return h.hexdigest()
def write(path,value):
 with path.open("x") as f:json.dump(value,f,sort_keys=True);f.write("\n")
owner=json.loads((ROOT/"TASK_OWNER.json").read_text())
assert owner["task"]=="wsp-c072-laya-cpu-v1"
science=ROOT/"science_output_v2"
assert sha(science/"RESULT.public.json")=="ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86576511c8678bf"
assert sha(science/"PROGRESS.public.ndjson")=="da6bb4cf48669d32080a9888dfbc06fc4c2441daaf4713eb200192577a9eaa88"
fresh=science/"PRIVATE_FRESH_TENSORS.npz"
assert sha(fresh)=="7d6f31c7e956e055ae934777945b0062a64b679b60e9902dc17116b273ed42f1"
download=json.loads((ROOT/"public_base_download_v1/RESULT.json").read_text())
assert download["status"]=="PASS_EXACT_PUBLIC_BASE_DOWNLOAD"
base=ROOT/"public_base"
assert base.is_dir() and not base.is_symlink() and not ROOT.is_symlink()
manifest_path=ROOT/"public-base-manifest.json"
assert sha(manifest_path)=="3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701"
manifest=json.loads(manifest_path.read_text())
expected={**manifest["files"],"base-manifest.json":{"size":1416,"sha256":"3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701"}}
all_entries=list(base.rglob("*"))
assert {str(p.relative_to(base)) for p in all_entries if p.is_file()}==set(expected)
assert {str(p.relative_to(base)) for p in all_entries if p.is_dir()}=={"encoder","tokenizer"}
assert not any(p.is_symlink() for p in all_entries)
records=[]
for name,item in sorted(expected.items()):
 p=base/name;st=p.stat()
 assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size==item["size"] and sha(p)==item["sha256"]
 records.append({"file":name,"bytes":st.st_size,"sha256":item["sha256"],"inode":st.st_ino})
record_dir=ROOT/"public_base_cleanup_v1";record_dir.mkdir(mode=0o700,exist_ok=False)
start=time.monotonic();removed=[]
try:
 for r in records:
  p=base/r["file"];st=p.stat()
  assert st.st_ino==r["inode"] and st.st_size==r["bytes"] and st.st_nlink==1
  p.unlink();removed.append({k:v for k,v in r.items() if k!="inode"})
  write(record_dir/("removed_%02d.json"%len(removed)),removed[-1])
 (base/"encoder").rmdir();(base/"tokenizer").rmdir();base.rmdir()
 assert not base.exists()
 assert sha(fresh)=="7d6f31c7e956e055ae934777945b0062a64b679b60e9902dc17116b273ed42f1"
 assert sha(science/"RESULT.public.json")=="ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86576511c8678bf"
 result={"schema":"hepta.wsp.task-owned-public-cache-cleanup.v1","status":"PASS_ONLY_TASK_PUBLIC_BASE_REMOVED","removed":removed,"removed_bytes":sum(x["bytes"] for x in removed),"removed_file_count":len(removed),"task_public_base_directory_absent":True,"private_fresh_output_retained_and_sha_verified":True,"private_fresh_output_sha256":sha(fresh),"science_result_retained_and_sha_verified":True,"private_input_archive_retained":(ROOT/"PRIVATE_FORWARD_PAYLOAD.tar.gz").is_file(),"isolated_dependency_environment_retained":(ROOT/"venv/bin/python").exists(),"pocket4_original_files_accessed_or_modified":False,"wall_seconds_unlink_phase":time.monotonic()-start}
except Exception as exc:
 result={"schema":"hepta.wsp.task-owned-public-cache-cleanup.v1","status":"FAILED_CLEANUP_RETAINED_NO_AUTOMATIC_RETRY","removed":removed,"error_type":type(exc).__name__,"error":str(exc)}
write(record_dir/"RESULT.json",result);print(json.dumps(result,sort_keys=True))
raise SystemExit(0 if result["status"]=="PASS_ONLY_TASK_PUBLIC_BASE_REMOVED" else 1)
