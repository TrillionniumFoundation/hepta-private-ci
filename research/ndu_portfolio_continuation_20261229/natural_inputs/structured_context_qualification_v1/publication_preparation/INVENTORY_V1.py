import hashlib,json,os,subprocess,sys
from pathlib import Path
c=json.load(sys.stdin);os.umask(0o077)
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def read(p,pin=None):
 f=Path(p);assert f.is_file() and not f.is_symlink(),str(f)
 b=f.read_bytes()
 if pin:assert len(b)==pin["bytes"] and ident(b)["sha256"]==pin["sha256"],str(f)
 return b
def scan(v,path):
 if isinstance(v,dict):
  for k,x in v.items():
   if k.lower() in {"launch_nonce","lease_key","session_key","access_token","refresh_token","password","kernel_id","session_id","endpoint"} and x:raise ValueError("private field "+k+" in "+path)
   scan(x,path)
 elif isinstance(v,list):
  for x in v:scan(x,path)
R=Path(c["checkout"]);base=c["base"]
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=R).decode().strip()==base
assert not subprocess.check_output(["git","status","--porcelain=v1","--untracked-files=all"],cwd=R)
known={};reverse={}
for item in subprocess.check_output(["git","ls-tree","-r","-z",base],cwd=R).split(b"\0"):
 if not item:continue
 a,n=item.split(b"\t",1);oid=a.decode().split()[2];name=n.decode();known[name]=oid;reverse.setdefault(oid,[]).append(name)
assert not any(k.startswith(c["canonical"]+"/") for k in known)
a=json.loads(read(c["artifact_review"]["path"],c["artifact_review"]));assert a["passed"] is True and len(a["public_members"])==67
rows=[]
def add(path,rel,category,pin=None):
 b=read(path,pin);s=b.decode();suffix=Path(rel).suffix
 assert suffix not in {".pt",".npz",".zip",".db",".sqlite",".bin",".f32"},rel
 if suffix==".json":scan(json.loads(s),rel)
 if suffix==".jsonl":
  for line in s.splitlines():
   if line:scan(json.loads(line),rel)
 x=ident(b);old=reverse.get(x["git_blob_sha1"],[])
 lines=len(s.splitlines());mechanical=suffix in {".json",".jsonl",".log",".stdout",".stderr"} or bool(old)
 rows.append(dict(source_path=str(path),original_path=str(path),relative_path=rel,category=category,**x,physical_lines=lines,counted_handwritten_lines=0 if mechanical else lines,existing_identical_git_paths=old,existing_identical_commit=base if old else None,line_classification="Exact prior Git blob or immutable machine output" if mechanical else "Full new source/history text"))
for x in a["public_members"]:
 rel=x["relative_path"];category="science_source" if rel.startswith("sources/science_repo/") else ("transport_source" if rel.startswith("sources/transport/") else ("source_review" if rel.startswith("sources/prerequisites/") else "actual_result"))
 add(Path(c["public_root"])/rel,"actual_colab_v1/"+rel,category,x)
for x in c["extras"]:add(x["path"],x["relative_path"],x["category"],x.get("pin"))
listing=subprocess.check_output(["rg","--files",c["observation_root"]]).decode().splitlines()
history=[]
for path in sorted(listing):
 rel=str(Path(path).relative_to(c["observation_root"]))
 if rel.startswith("overview_source_history_v1/"):
  history.append(rel);add(path,"interpretation/"+rel,"interpretation_history")
assert len({x["relative_path"] for x in rows})==len(rows)
root=Path(c["output"]);root.mkdir()
def save(name,obj):
 b=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
 with (root/name).open("xb") as f:f.write(b)
 return dict(path=str(root/name),**ident(b))
with (root/"INVENTORY_V1.py").open("x") as f:f.write(c["source"])
save("INPUT_CONFIG_V1.json",{k:v for k,v in c.items() if k!="source"})
pin=save("INVENTORY_V1.json",{"schema":"hepta.structured-context-publication-inventory.v1","passed":True,"base":base,"files":rows,"actual_public_count":67,"science_source_count":23,"private_payloads":0,"history_files":history,"all_originals_unchanged":True})
print(json.dumps({"passed":True,"inventory":pin,"files":len(rows),"total_bytes":sum(r["bytes"] for r in rows),"counted":[{k:r[k] for k in ("relative_path","category","physical_lines","counted_handwritten_lines")} for r in rows if r["counted_handwritten_lines"]],"history":history,"observation_listing":listing}))
