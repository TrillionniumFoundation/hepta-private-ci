import base64,hashlib,json,pathlib,stat,sys,urllib.request,zipfile
p=json.load(sys.stdin);root=pathlib.Path(p["root"]);root.mkdir(parents=True,exist_ok=False)
raw=urllib.request.urlopen(p["url"],timeout=30).read(1024*1024+1)
assert len(raw)==p["expected_bytes"] and hashlib.sha256(raw).hexdigest()==p["expected_sha256"]
zip_path=root/"ORIGINAL_ARTIFACT.zip";zip_path.write_bytes(raw)
def identity(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
files=[];rows=[];receipts=[];case_bindings=[];postprocess=[]
with zipfile.ZipFile(zip_path) as z:
 assert z.testzip() is None
 members=z.infolist()
 assert len(set(i.filename for i in members))==len(members) and sum(i.file_size for i in members)<=16*1024*1024
 for info in members:
  name=pathlib.PurePosixPath(info.filename)
  assert not name.is_absolute() and ".." not in name.parts and not info.is_dir()
  assert stat.S_IFMT(info.external_attr>>16)!=stat.S_IFLNK and info.file_size<=4*1024*1024
  b=z.read(info);assert len(b)==info.file_size
  target=root/"original"/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
  files.append({"path":str(name),"content":b.decode("utf-8")})
  rows.append({"path":str(name),"crc32":info.CRC,**identity(b)})
lookup={x["path"]:x["content"] for x in files}
parsed={name:json.loads(text) for name,text in lookup.items() if name.endswith(".json")}
for name,r in parsed.items():
 if not isinstance(r,dict):continue
 if r.get("schema_version")==1 and "log_file" in r:
  b=lookup[r["log_file"]].encode()
  assert len(b)==r["log_bytes"] and hashlib.sha256(b).hexdigest()==r["log_sha256"]
  assert r["source_sha"]==p["source"] and r["tested_sha"]==p["source"]
  assert str(r["run_id"])==str(p["run"]) and str(r["run_attempt"])=="1"
  assert r["before"]["commit"]==p["source"] and r["after"]["commit"]==p["source"]
  receipts.append({"receipt":name,"log_file":r["log_file"],"log_bytes":len(b),"log_sha256":r["log_sha256"],"log_exact":True,"status":r["status"],"exit_code":r["exit_code"],"passed":r.get("observed_passed_tests"),"failed":r.get("observed_failed_tests"),"command":r["command"],"before_equals_after":r["before"]==r["after"]})
 elif name.endswith(".cases.json"):
  stage=name.replace(".cases.json",".json")
  assert stage in parsed
  if "log_file" in r:
   assert r["log_file"]==parsed[stage]["log_file"] and r["log_sha256"]==parsed[stage]["log_sha256"] and r["log_bytes"]==parsed[stage]["log_bytes"]
  case_bindings.append({"cases":name,"execution_receipt":stage,"value":r})
 elif r.get("mutating_postprocess") is True:
  assert r["tested_source"]["commit"]==p["source"] and r["before"]["commit"]==p["source"] and r["after"]["commit"]==p["source"]
  log=name.removesuffix(".json")+".log";b=lookup[log].encode()
  assert len(b)==r["log_bytes"] and hashlib.sha256(b).hexdigest()==r["log_sha256"]
  postprocess.append({"receipt":name,"log_file":log,"log_exact":True,"returncode":r["returncode"],"status":r["status"],"command":r["command"],"before":r["before"],"after":r["after"]})
archive={"schema":"hepta.original-actions-artifact-verification.v2","source":p["source"],"run":p["run"],"attempt":1,"artifact_id":p["artifact"],"zip":identity(raw),"crc_all_members":True,"members":rows}
verification={"execution_receipts":receipts,"case_bindings":case_bindings,"postprocess":postprocess,"reader_scope":"Classify command receipts by original schema_version=1; cases records bind through their matching command receipt and have no independent run fields."}
result={"files":files,"archive_verification":archive,"receipt_verification":verification,"zip_base64":base64.b64encode(raw).decode()}
for n,v in [("ARCHIVE_VERIFICATION.json",archive),("RECEIPT_VERIFICATION.json",verification)]:
 (root/n).write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
(root/"ARCHIVE_PAYLOAD.json").write_text(json.dumps(result))
print(json.dumps({"root":str(root),"archive":archive,"receipts":receipts,"case_summary":[{"path":v["cases"],"passed":v["value"].get("passed"),"reason":v["value"].get("reason")} for v in case_bindings],"postprocess":postprocess,"payload_bytes":(root/"ARCHIVE_PAYLOAD.json").stat().st_size,"summary":parsed.get("SUMMARY.json")}))
