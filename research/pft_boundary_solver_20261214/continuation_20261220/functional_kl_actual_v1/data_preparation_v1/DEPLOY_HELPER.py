import sys,json,pathlib,hashlib,datetime,os
payload=json.load(sys.stdin)
root=pathlib.Path(payload["root"])
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
for p,h in payload["inputs"].items():
 if digest(pathlib.Path(p))!=h: raise ValueError("bound prerequisite differs: "+pathlib.Path(p).name)
for f in payload["files"]:
 if pathlib.Path(f["path"]).name!=f["path"]: raise ValueError("simple source name required")
 if hashlib.sha256(f["content"].encode()).hexdigest()!=f["sha256"]: raise ValueError("source transport differs")
root.mkdir(parents=True,exist_ok=False)
out={"schema":"pft.functional-kl.data-deployment.v1","source_commit":payload["source_commit"],"started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"complete":False,"input_hashes":payload["inputs"],"files":[],"model_calls":0,"tokenizer_calls":0}
(root/"DEPLOYMENT_STARTED.json").write_text(json.dumps(out,indent=2)+"\n")
try:
 for f in payload["files"]:
  p=root/f["path"]
  with p.open("xb") as s:s.write(f["content"].encode())
  if digest(p)!=f["sha256"]:raise ValueError("deployed source differs")
  out["files"].append({"path":f["path"],"sha256":digest(p),"bytes":p.stat().st_size})
 out["complete"]=True
except BaseException as e:
 out["error"]=repr(e)
 raise
finally:
 (root/"DEPLOYMENT_RESULT.json").write_text(json.dumps(out,indent=2)+"\n")
 print(json.dumps(out),flush=True)
