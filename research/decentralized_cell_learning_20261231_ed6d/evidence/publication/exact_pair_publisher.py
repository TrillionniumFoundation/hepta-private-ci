import base64,datetime,gzip,hashlib,json,pathlib,re,subprocess,sys
request=json.load(sys.stdin)
payload=json.loads(gzip.decompress(base64.b64decode(request["payload_gzip_base64"])))
repo=payload["repository"];branch=payload["branch"];parent=payload["parent"]
assert repo=="TrillionniumFoundation/Trillionnium-Chain"
assert branch=="feature/chain-native-cluster-review-20261227-f83"
assert len(payload["commits"])==2
receipt_path=pathlib.Path("/Users/qianqi/hepta-decentral-ed6d-publish")/(request["operation"]+".json")
receipt={"operation":request["operation"],"repository":repo,"branch":branch,"parent":parent,"started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"stages":[]}
def save():
 tmp=receipt_path.with_suffix(".json.tmp")
 tmp.write_text(json.dumps(receipt,indent=2)+"\n");tmp.replace(receipt_path)
def api(endpoint,method="GET",body=None):
 args=["/opt/homebrew/bin/gh","api","--method",method,endpoint]
 if body is not None:args+=["--input","-"]
 p=subprocess.run(args,input=None if body is None else json.dumps(body,ensure_ascii=False),capture_output=True,text=True,timeout=55)
 if p.returncode:raise RuntimeError(method+" "+endpoint+": "+p.stderr.strip())
 return json.loads(p.stdout)
def identity(line):
 m=re.fullmatch(r"(.*) <([^<>]+)> ([0-9]+) \+0000",line)
 if not m:raise ValueError("expected a complete UTC identity")
 return {"name":m[1],"email":m[2],"date":datetime.datetime.fromtimestamp(int(m[3]),datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
def parse_commit(spec):
 raw=base64.b64decode(spec["raw_commit_base64"],validate=True)
 expected=hashlib.sha1(b"commit "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
 assert expected==spec["expected_commit_sha"]
 header,message=raw.split(b"\n\n",1)
 fields={};parents=[]
 for line in header.decode("utf-8").split("\n"):
  key,value=line.split(" ",1)
  assert key in ("tree","parent","author","committer"),key
  if key=="parent":parents.append(value)
  else:
   assert key not in fields;fields[key]=value
 assert len(parents)==1
 return {"expected":expected,"tree":fields["tree"],"parents":parents,"author":identity(fields["author"]),"committer":identity(fields["committer"]),"message":message.decode("utf-8")}
try:
 save()
 specs=[(s,parse_commit(s)) for s in payload["commits"]]
 assert specs[0][1]["parents"]==[parent]
 assert specs[1][1]["parents"]==[specs[0][1]["expected"]]
 expected_tip=specs[1][1]["expected"]
 assert api("user")["login"]=="ProfHepta"
 ref=api(f"repos/{repo}/git/ref/heads/{branch}")["object"]["sha"]
 if ref==expected_tip:
  for spec,commit in specs:
   remote=api(f"repos/{repo}/git/commits/{commit['expected']}")
   assert remote["tree"]["sha"]==commit["tree"]
   assert [p["sha"] for p in remote["parents"]]==commit["parents"]
  receipt.update({"status":"already_published_verified","source_commit":specs[0][1]["expected"],"metadata_commit":expected_tip,"remote_head":ref});save();print(json.dumps(receipt));sys.exit(0)
 assert ref==parent,("concurrent ref change",ref,parent)
 current=parent
 current_tree=api(f"repos/{repo}/git/commits/{current}")["tree"]["sha"]
 for spec,commit in specs:
  assert commit["parents"]==[current]
  files=[];seen=set();file_records=[]
  for f in spec["files"]:
   path=f["path"];assert path not in seen and not path.startswith("/") and ".." not in path.split("/")
   seen.add(path);mode=f["mode"];assert mode in ("100644","100755")
   data=f["content"].encode("utf-8");assert hashlib.sha256(data).hexdigest()==f["sha256"]
   files.append({"path":path,"mode":mode,"type":"blob","content":f["content"]})
   file_records.append({"path":path,"mode":mode,"sha256":f["sha256"]})
  stage={"name":spec["name"],"expected_commit":commit["expected"],"expected_tree":commit["tree"],"files":file_records}
  receipt["stages"].append(stage);save()
  tree=api(f"repos/{repo}/git/trees","POST",{"base_tree":current_tree,"tree":files})
  stage["created_tree"]=tree["sha"];save();assert tree["sha"]==commit["tree"]
  created=api(f"repos/{repo}/git/commits","POST",{k:commit[k] for k in ("message","tree","parents","author","committer")})
  stage["created_commit"]=created["sha"];save();assert created["sha"]==commit["expected"],"Git commit identity differs; ref was not updated"
  assert [p["sha"] for p in created["parents"]]==commit["parents"]
  current=created["sha"];current_tree=tree["sha"]
 assert current==expected_tip
 ref=api(f"repos/{repo}/git/ref/heads/{branch}")["object"]["sha"]
 assert ref==parent,("concurrent ref change before update",ref,parent)
 api(f"repos/{repo}/git/refs/heads/{branch}","PATCH",{"sha":expected_tip,"force":False})
 receipt["ref_update_submitted"]=True;save()
 observed=api(f"repos/{repo}/git/ref/heads/{branch}")["object"]["sha"];assert observed==expected_tip
 receipt.update({"status":"published","source_commit":specs[0][1]["expected"],"metadata_commit":expected_tip,"remote_head":observed,"completed_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()})
 save();print(json.dumps(receipt))
except Exception as exc:
 receipt.update({"status":"failed_or_indeterminate","error":str(exc)});save();print(json.dumps(receipt));sys.exit(1)
