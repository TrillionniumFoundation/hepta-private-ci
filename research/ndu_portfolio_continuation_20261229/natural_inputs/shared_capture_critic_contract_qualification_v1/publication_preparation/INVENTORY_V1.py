import hashlib,json,os,subprocess,sys
from pathlib import Path
c=json.load(sys.stdin);os.umask(0o077)
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def read(p,pin=None):
 f=Path(p);assert f.is_file() and not f.is_symlink(),str(f);b=f.read_bytes()
 if pin:assert len(b)==pin["bytes"] and ident(b)["sha256"]==pin["sha256"],str(f)
 return b
def scan(v,path):
 if isinstance(v,dict):
  for k,x in v.items():
   if k.lower() in {"launch_nonce","lease_key","session_key","access_token","refresh_token","password","kernel_id","session_id","endpoint"} and x:raise ValueError("private field "+k+" in "+path)
   scan(x,path)
 elif isinstance(v,list):
  for x in v:scan(x,path)
R=Path(c["checkout"]);assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=R).decode().strip()==c["base"]
assert not subprocess.check_output(["git","status","--porcelain=v1","--untracked-files=all"],cwd=R)
known={};reverse={}
for raw in subprocess.check_output(["git","ls-tree","-r","-z",c["base"]],cwd=R).split(b"\0"):
 if raw:
  a,n=raw.split(b"\t",1);oid=a.decode().split()[2];known[n.decode()]=oid;reverse.setdefault(oid,[]).append(n.decode())
assert not any(k.startswith(c["canonical"]+"/") for k in known)
freeze=json.loads(read(c["freeze"]["path"],c["freeze"]));assert len(freeze["sources"])==21
planned=[]
for r in freeze["sources"]:
 planned.append(dict(path=r["source_path"],pin={"bytes":r["bytes"],"sha256":r["sha256"]},relative_path="frozen_repo/"+r["canonical_path"],category="science_source",source_group=r["group"]))
planned.extend(c["extras"]);rows=[]
for item in planned:
 b=read(item["path"],item.get("pin"));s=b.decode();suffix=Path(item["relative_path"]).suffix
 assert suffix not in {".pt",".npz",".zip",".db",".sqlite",".bin",".f32"},item["path"]
 if suffix==".json":scan(json.loads(s),item["path"])
 if suffix==".jsonl":
  for line in s.splitlines():
   if line:scan(json.loads(line),item["path"])
 x=ident(b);prior=reverse.get(x["git_blob_sha1"],[]);lines=len(s.splitlines())
 mechanical=bool(prior) or suffix in {".json",".jsonl",".log",".stdout",".stderr"}
 rows.append(dict(source_path=item["path"],original_path=item["path"],relative_path=item["relative_path"],category=item["category"],source_group=item.get("source_group"),**x,physical_lines=lines,counted_handwritten_lines=0 if mechanical else lines,existing_identical_git_paths=prior[:1],existing_identical_commit=c["base"] if prior else None,line_classification="Exact prior Git blob or immutable machine evidence" if mechanical else "Full source or protocol text"))
assert len({r["relative_path"] for r in rows})==len(rows)
root=Path(c["output"]);root.mkdir()
with (root/"INVENTORY_V1.py").open("x") as f:f.write(c["source"])
def save(name,obj):
 b=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
 with (root/name).open("xb") as f:f.write(b)
 return dict(path=str(root/name),**ident(b))
save("INPUT_CONFIG_V1.json",{k:v for k,v in c.items() if k!="source"})
pin=save("INVENTORY_V1.json",{"schema":"hepta.critic-contract-publication-inventory.v1","passed":True,"base":c["base"],"files":rows,"science_source_count":21,"actual_public_count":4,"private_payload_count":0})
print(json.dumps({"passed":True,"inventory":pin,"files":len(rows),"payload_bytes":sum(r["bytes"] for r in rows),"counted":[{k:r[k] for k in ["relative_path","source_group","counted_handwritten_lines"]} for r in rows if r["counted_handwritten_lines"]]}))
