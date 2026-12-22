import hashlib,json,pathlib,urllib.request,time,zipfile,sys,stat
root=pathlib.Path("/private/tmp/hepta-hcsn-upper32-comparison-d01ae8c518bc-v1/saved-original")
root.mkdir(exist_ok=False)
url="https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/c1cf61fe1457baa3c7ce8245bca689873eb06100/tools/hcsn/reflected_comparison_20261221/RAW_RESULTS.zip"
expected_size=21510946
expected_sha="68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f"
started=time.monotonic();cpu=time.process_time()
receipt={"schema":"joint-upper32-original-result-readback-v1","url":url,"expected_bytes":expected_size,"expected_sha256":expected_sha,"status":"started","scientific_model_calls":0,"training_updates":0,"attempts":1}
def save(name,obj):
 p=root/name
 p.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
save("RETRIEVAL_RECEIPT.json",receipt)
try:
 req=urllib.request.Request(url,headers={"User-Agent":"hepta-independent-upper32-review/1","Accept-Encoding":"identity"})
 p=root/"RAW_RESULTS.zip"
 with urllib.request.urlopen(req,timeout=30) as response,p.open("xb") as f:
  assert response.status==200 and response.url==url
  receipt["http_status"]=response.status
  total=0
  while True:
   chunk=response.read(min(1048576,expected_size+1-total))
   if not chunk:break
   total+=len(chunk);assert total<=expected_size;f.write(chunk)
 receipt["download_wall_seconds"]=time.monotonic()-started
 raw=p.read_bytes();actual_sha=hashlib.sha256(raw).hexdigest()
 assert len(raw)==expected_size and actual_sha==expected_sha
 with zipfile.ZipFile(p) as z:
  infos=z.infolist();names=[x.filename for x in infos]
  assert len(names)==len(set(names))==2076
  rows=[];data={}
  for info in infos:
   name=info.filename; pp=pathlib.PurePosixPath(name)
   assert not pp.is_absolute() and ".." not in pp.parts and not info.is_dir()
   assert stat.S_IFMT(info.external_attr>>16)!=stat.S_IFLNK
   value=z.read(name)
   rows.append({"path":name,"bytes":len(value),"sha256":hashlib.sha256(value).hexdigest()})
   if name=="ARTIFACTS.json" or name=="EXECUTION.json" or name.endswith("/SUMMARY.json") or name.endswith("/WORK.json") or name.endswith("/TIMING.json") or name.startswith("provenance/"):data[name]=value
  manifest=json.loads(data["ARTIFACTS.json"]);by_name={x["path"]:x for x in rows}
  assert len(manifest["files"])==len({x["path"] for x in manifest["files"]})
  assert set(by_name)=={x["path"] for x in manifest["files"]}|{"ARTIFACTS.json"}
  for row in manifest["files"]:assert by_name[row["path"]]==row,row["path"]
  execution=json.loads(data["EXECUTION.json"])
  assert execution["status"]=="completed" and execution["changed_package_files"]==[]
  assert len(execution["phases"])==5
  assert [x["phase"] for x in execution["phases"]]==["preflight","initial","bp_search","direct_search","plain_bp"]
  for phase in execution["phases"]:
   assert phase["exit_code"]==0 and phase["completion_gate"] and phase["native_work_complete"]
   assert phase["unknown_work_after_last_receipt"] is False
  selected={}
  for name,value in data.items():
   if name=="EXECUTION.json" or name.endswith("/SUMMARY.json") or name.endswith("/WORK.json") or name.endswith("/TIMING.json"):
    out=root/"selected"/name;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(value)
    selected[name]=by_name[name]
  save("ARCHIVE_MEMBER_MANIFEST.json",{"schema":"all-original-archive-members-v1","rows":rows,"count":len(rows),"expanded_bytes":sum(x["bytes"] for x in rows),"all_crc_and_declared_sha256_matched":True})
  save("SELECTED_RECORDS.json",selected)
 receipt.update(status="verified",bytes=len(raw),sha256=actual_sha,members=len(rows),expanded_bytes=sum(x["bytes"] for x in rows),artifact_manifest_entries_verified=len(manifest["files"]),phases=[{"phase":x["phase"],"exit_code":x["exit_code"],"wall_seconds":x["wall_seconds"],"cpu_seconds":x["cpu_seconds"]} for x in execution["phases"]],wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu)
except BaseException as error:
 receipt.update(status="failed",error_type=type(error).__name__,error=str(error),wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu)
 save("RETRIEVAL_RECEIPT.json",receipt)
 print(json.dumps(receipt,ensure_ascii=False));raise
save("RETRIEVAL_RECEIPT.json",receipt)
print(json.dumps(receipt,ensure_ascii=False))

