import base64,hashlib,json,os,pathlib,stat,sys
ROOT=pathlib.Path("/tmp/wsp601614-theta-endpoint-batch-transport-preparation-20261218-v1/manifest_transfer")
PLAN={'size': 513265, 'sha256': '15ba994b4741bd6486be6e469ac168564266bf2e3f61556c56a024cd362ac288', 'version': '66306:54600287:513265:1797630877811163015:1797630877811163015', 'path': '/home/qq/.local/state/hepta-research/wsp601614-theta200m-20261218-v1/archives_reproduction_v1/batched_transport_v1/MANIFEST.json.gz'}
def new_json(path,obj):
 b=(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode();fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def parse_response(raw):
 d=raw.get("structuredContent")
 if not d:
  texts=[x["text"] for x in raw.get("content",[]) if x.get("type")=="text"]
  if texts:
   try:d=json.loads(texts[0])
   except ValueError:pass
 return d
mode=sys.argv[1]
if mode=="init":
 ROOT.mkdir(mode=0o700,exist_ok=False)
 (ROOT/"metadata").mkdir();(ROOT/"metadata"/"attempts").mkdir();(ROOT/"metadata"/"accepted").mkdir()
 v=os.statvfs(ROOT);assert v.f_bavail*v.f_frsize>=64*1024*1024+PLAN["size"]
 part=ROOT/"metadata"/"MANIFEST.json.gz.part"
 fd=os.open(part,os.O_RDWR|os.O_CREAT|os.O_EXCL,0o600);os.ftruncate(fd,PLAN["size"]);os.fsync(fd);s=os.fstat(fd);os.close(fd)
 new_json(ROOT/"metadata"/"PARTIAL_IDENTITY.json",{"dev":s.st_dev,"inode":s.st_ino,"size":s.st_size,"path":str(part)})
 new_json(ROOT/"metadata"/"PLAN_FROZEN.json",PLAN)
 print(json.dumps({"initialized":True,"root":str(ROOT),"partial_is_placeholder":True}))
elif mode=="accept":
 envelope=json.load(sys.stdin);req=envelope["request"];response_json=envelope["response_json"];raw=json.loads(response_json);d=parse_response(raw)
 assert req["host"]=="ai395" and req["path"]==PLAN["path"] and req["limit"]==65536 and (req.get("expected_version")==PLAN["version"] or ("expected_version" not in req and req["offset"]==0))
 offset=req["offset"];attempt=envelope["attempt"];assert type(offset)is int and offset%65536==0 and 0<=offset<PLAN["size"] and type(attempt)is int and attempt>0
 out=ROOT/"metadata"/"attempts"/("%09d-attempt-%04d.json"%(offset,attempt))
 assert not out.exists()
 if not isinstance(d,dict) or "data_base64" not in d:
  new_json(out,{"request":req,"attempt":attempt,"response_json":response_json,"accepted":False});print(json.dumps({"accepted":False,"offset":offset}));sys.exit(0)
 b=base64.b64decode(d["data_base64"],validate=True)
 assert len(b)==min(65536,PLAN["size"]-offset) and d["offset"]==offset and d["next_offset"]==offset+len(b)
 assert d["path"]==PLAN["path"] and d["size"]==PLAN["size"] and d["version"]==PLAN["version"] and d["eof"]==(offset+len(b)==PLAN["size"])
 sha=hashlib.sha256(b).hexdigest();assert sha==d["chunk_sha256"]
 v=os.statvfs(ROOT);assert v.f_bavail*v.f_frsize>=64*1024*1024+len(b)
 ident=json.loads((ROOT/"metadata"/"PARTIAL_IDENTITY.json").read_text());part=pathlib.Path(ident["path"])
 fd=os.open(part,os.O_RDWR|os.O_NOFOLLOW);s=os.fstat(fd);assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and (s.st_dev,s.st_ino,s.st_size)==(ident["dev"],ident["inode"],ident["size"])
 assert os.pwrite(fd,b,offset)==len(b);os.fsync(fd);assert os.pread(fd,len(b),offset)==b;os.close(fd)
 template=response_json.replace(d["data_base64"],"@@ORIGINAL_DATA_BASE64_FROM_PARTIAL@@")
 assert template!=response_json and template.replace("@@ORIGINAL_DATA_BASE64_FROM_PARTIAL@@",base64.b64encode(b).decode())==response_json
 receipt={"request":req,"attempt":attempt,"accepted":True,"bytes":len(b),"chunk_sha256":sha,"version":d["version"],"original_response_json_sha256":hashlib.sha256(response_json.encode()).hexdigest(),"original_response_json_template":template,"template_marker":"@@ORIGINAL_DATA_BASE64_FROM_PARTIAL@@","roundtrip_exact":True}
 new_json(out,receipt);new_json(ROOT/"metadata"/"accepted"/("%09d.json"%offset),{"offset":offset,"attempt":attempt,"bytes":len(b),"sha256":sha,"version":d["version"],"attempt_receipt":str(out)})
 print(json.dumps({"accepted":True,"offset":offset,"bytes":len(b),"sha256":sha}))
else:raise ValueError("unknown mode")
