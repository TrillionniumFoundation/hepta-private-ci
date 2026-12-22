import json,pathlib,hashlib,subprocess,shutil,time,sys,zipfile,stat,base64,os
root=pathlib.Path("/private/tmp/hepta-hcsn-upper32-comparison-d01ae8c518bc-v1/saved-original-api-v2")
root.mkdir(exist_ok=False)
started=time.monotonic(); cpu=time.process_time()
receipt={"schema":"joint-upper32-original-readback-api-v2","status":"started","scientific_model_calls":0,"training_updates":0,"attempts":1,"commands":[]}
def save():
 (root/"RETRIEVAL_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
save()
try:
 gh=shutil.which("gh")
 if gh is None and pathlib.Path("/opt/homebrew/bin/gh").exists():gh="/opt/homebrew/bin/gh"
 if gh is None:raise RuntimeError("existing gh executable not found")
 m={"path":"tools/hcsn/reflected_comparison_20261221/RAW_RESULTS.zip","type":"file","size":21510946,"sha":"4f821e45183f41d8a9a2774639934742deb824aa"}
 receipt["metadata_origin"]="../saved-original-api/metadata.stdout"
 receipt["metadata_sha256"]="7b16a95203789517d7305e7d1b331f500b009c19c787f47c587cfd359d68332f"
 receipt["transport_adjustment"]="Standard JSON/base64 Git Blob API with Go HTTP/2 client disabled after the retained peer CANCEL; no resource or authorization changes"
 assert hashlib.sha256((root.parent/"saved-original-api/metadata.stdout").read_bytes()).hexdigest()==receipt["metadata_sha256"]
 assert json.loads((root.parent/"saved-original-api/metadata.stdout").read_text())["sha"]==m["sha"]
 receipt["git_blob"]=m["sha"];save()
 out=root/"RAW_RESULTS.zip"
 cmd=[gh,"api","-H","Accept: application/vnd.github+json","repos/TrillionniumFoundation/hepta-private-ci/git/blobs/"+m["sha"]]
 item={"purpose":"fixed JSON base64 blob","argv":cmd,"env_override":{"GODEBUG":"http2client=0"},"status":"started"};receipt["commands"].append(item);save()
 env=dict(os.environ,GODEBUG="http2client=0")
 with (root/"blob.json").open("xb") as dest,(root/"blob.stderr").open("xb") as err:p=subprocess.run(cmd,stdout=dest,stderr=err,timeout=90,env=env)
 item.update(exit_code=p.returncode,status="returned");save()
 if p.returncode:raise RuntimeError("blob API returned nonzero")
 envelope=json.loads((root/"blob.json").read_bytes())
 assert envelope["sha"]==m["sha"] and envelope["size"]==m["size"] and envelope["encoding"]=="base64"
 decoded=base64.b64decode("".join(envelope["content"].split()),validate=True)
 with out.open("xb") as f:f.write(decoded)
 value=out.read_bytes();actual=hashlib.sha256(value).hexdigest()
 assert len(value)==21510946 and actual=="68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f"
 assert hashlib.sha1(b"blob "+str(len(value)).encode()+b"\0"+value).hexdigest()==m["sha"]
 rows=[];data={}
 with zipfile.ZipFile(out) as z:
  infos=z.infolist();names=[x.filename for x in infos]
  assert len(names)==len(set(names))==2076
  for i in infos:
   name=i.filename; pp=pathlib.PurePosixPath(name)
   assert not pp.is_absolute() and ".." not in pp.parts and not i.is_dir()
   assert stat.S_IFMT(i.external_attr>>16)!=stat.S_IFLNK
   raw=z.read(name)
   rows.append({"path":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
   if name=="ARTIFACTS.json" or name=="EXECUTION.json" or name.endswith("/SUMMARY.json") or name.endswith("/WORK.json") or name.endswith("/TIMING.json"):data[name]=raw
  a=json.loads(data["ARTIFACTS.json"]);by={x["path"]:x for x in rows}
  assert len(a["files"])==len({x["path"] for x in a["files"]})
  assert set(by)=={x["path"] for x in a["files"]}|{"ARTIFACTS.json"}
  for x in a["files"]:assert by[x["path"]]==x,x["path"]
  e=json.loads(data["EXECUTION.json"])
  assert e["status"]=="completed" and e["changed_package_files"]==[]
  assert [x["phase"] for x in e["phases"]]==["preflight","initial","bp_search","direct_search","plain_bp"]
  for x in e["phases"]:assert x["exit_code"]==0 and x["completion_gate"] and x["native_work_complete"] and not x["unknown_work_after_last_receipt"]
  for name,raw in data.items():
   dest=root/"selected"/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
  cross=[]
  for name in ["INITIAL.f64le"]+[f"UPDATE_{i:02}.f64le" for i in range(24)]+["FINAL.f64le","FINAL_FIT.csv","FINAL_DEVELOPMENT.csv"]:
   left=z.read("bp_search/"+name);right=z.read("plain_bp/"+name)
   assert left==right
   cross.append({"path":name,"bytes":len(left),"sha256":hashlib.sha256(left).hexdigest(),"equal_bytes":True})
 (root/"ARCHIVE_MEMBER_MANIFEST.json").write_text(json.dumps({"rows":rows,"count":len(rows),"expanded_bytes":sum(x["bytes"] for x in rows)},indent=2)+"\n")
 (root/"CROSS_ARM_IDENTITY.json").write_text(json.dumps({"all_equal":True,"checks":cross},indent=2)+"\n")
 receipt.update(status="verified",bytes=len(value),sha256=actual,members=len(rows),expanded_bytes=sum(x["bytes"] for x in rows),artifact_manifest_entries_verified=len(a["files"]),cross_arm_files_equal=len(cross),phases=[{"phase":x["phase"],"exit_code":x["exit_code"],"wall_seconds":x["wall_seconds"],"cpu_seconds":x["cpu_seconds"]} for x in e["phases"]])
except BaseException as error:
 receipt.update(status="failed",error_type=type(error).__name__,error=str(error))
 receipt.update(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu);save();print(json.dumps(receipt));raise
receipt.update(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu);save();print(json.dumps(receipt))

