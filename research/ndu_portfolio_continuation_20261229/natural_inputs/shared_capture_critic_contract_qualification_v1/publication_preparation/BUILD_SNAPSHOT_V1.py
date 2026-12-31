import hashlib,json,os,re,subprocess,sys
from pathlib import Path
c=json.load(sys.stdin);os.umask(0o077);os.environ["GIT_NO_LAZY_FETCH"]="1"
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def read(path,pin=None):
 f=Path(path);assert f.is_file() and not f.is_symlink(),str(f)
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
def validate(b,path):
 s=b.decode();suffix=Path(path).suffix
 assert suffix not in {".pt",".npz",".zip",".db",".sqlite",".bin",".f32"},path
 if suffix==".json":scan(json.loads(s),path)
 if suffix==".jsonl":
  for line in s.splitlines():
   if line:scan(json.loads(line),path)
 return s
R=Path(c["checkout"]);base=c["base"]
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=R).decode().strip()==base
assert not subprocess.check_output(["git","status","--porcelain=v1","--untracked-files=all"],cwd=R)
known={}
for item in subprocess.check_output(["git","ls-tree","-r","-z",base],cwd=R).split(b"\0"):
 if item:
  a,n=item.split(b"\t",1);known[n.decode()]=a.decode().split()[2]
assert not any(k.startswith(c["canonical"]+"/") for k in known)
inv=json.loads(read(c["inventory"]["path"],c["inventory"]));assert inv["passed"] and inv["actual_public_count"]==4
rows=inv["files"]
for r in rows:
 b=read(r["source_path"],r);validate(b,r["relative_path"]);assert ident(b)["git_blob_sha1"]==r["git_blob_sha1"]
 for old in r["existing_identical_git_paths"]:assert known[old]==r["git_blob_sha1"]
 r["identical_prior_path_count"]=len(r["existing_identical_git_paths"]);r["existing_identical_git_paths"]=r["existing_identical_git_paths"][:1]
root=Path(c["output"]);root.mkdir();snapshot=root/"snapshot";snapshot.mkdir();generated=root/"generated_originals";generated.mkdir()
def add(path,relative,category):
 b=read(path);s=validate(b,relative);lines=len(s.splitlines())
 rows.append(dict(source_path=str(path),original_path=str(path),relative_path=relative,category=category,**ident(b),physical_lines=lines,counted_handwritten_lines=0 if Path(relative).suffix in {".json",".jsonl",".log"} else lines,existing_identical_git_paths=[],existing_identical_commit=None,line_classification="New preparation/readout text; machine metadata excluded"))
def generate(relative,text,category):
 f=generated/relative;f.parent.mkdir(parents=True,exist_ok=True)
 with f.open("xb") as w:w.write(text.encode())
 add(f,relative,category)
generate("README_ZH.md",c["readme"],"readout")
generate("PUBLICATION_SCOPE_V1.json",json.dumps(c["scope"],ensure_ascii=False,sort_keys=True,indent=2)+"\n","metadata")
generate("publication_preparation/BUILD_SNAPSHOT_V1.py",c["source"],"publication_preparation")
for name in ["INVENTORY_V1.py","INPUT_CONFIG_V1.json"]:add(Path(c["preparation"])/name,"publication_preparation/"+name,"publication_preparation")
generate("publication_preparation/ORIGINAL_INVENTORY_IDENTITY_V1.json",json.dumps({"inventory":c["inventory"],"scope":"Complete original inventory remains on ROG; every reused prior blob has explicit path and base commit evidence."},ensure_ascii=False,indent=2)+"\n","metadata")
def bucket(r):
 cat=r["category"]
 if cat=="science_source":
  if r["existing_identical_git_paths"]:return "01_exact_prior_dependency_snapshots"
  return ("10_" if r["source_group"].startswith("inherited") else "20_")+r["source_group"]
 if cat=="actual_result":return "40_complete_fixed_case_records"
 if cat in {"root_review","source_review"}:return "50_source_and_actual_reviews"
 if cat in {"actual_metadata","execution_metadata"}:return "60_execution_receipts"
 if cat in {"interpretation","readout"}:return "70_readout_and_scope"
 if cat=="publication_preparation":return "80_publication_preparation"
 return "99_metadata"
bins={}
for r in rows:bins.setdefault(bucket(r),[]).append(r)
groups=[]
for name,items in sorted(bins.items()):
 items.sort(key=lambda r:r["relative_path"]);part=1;current=[];count=0
 def close(xs,lines,part):
  group=name+("_"+str(part).zfill(2) if part>1 else "")
  for x in xs:x["group"]=group
  groups.append({"name":group,"message":"Archive critic contract "+name.split("_",1)[1].replace("_"," ")+(" part "+str(part) if part>1 else ""),"file_count":len(xs),"handwritten_lines":lines})
 for r in items:
  n=r["counted_handwritten_lines"];assert 0<=n<500,(r["relative_path"],n)
  if current and count+n>=500:close(current,count,part);current=[];count=0;part+=1
  current.append(r);count+=n
 close(current,count,part)
assert len({r["relative_path"] for r in rows})==len(rows)
final=[]
for r in rows:
 rel=c["canonical"]+"/"+r["relative_path"];assert rel not in known and not (R/rel).exists(),rel
 b=read(r["source_path"],r);validate(b,rel);target=snapshot/rel;target.parent.mkdir(parents=True,exist_ok=True)
 with target.open("xb") as w:w.write(b)
 assert target.read_bytes()==b
 final.append({**r,"relative_path":rel,"source_path":str(target),"original_path":r["source_path"],"publication_precondition":{"kind":"absent"}})
assert sum(r["relative_path"].startswith(c["canonical"]+"/actual/results/") for r in final)==4
assert sum("/frozen_repo/" in r["relative_path"] for r in final)==21
all_paths={r["relative_path"] for r in final}
for target in re.findall(r"\]\(([^)]+)\)",c["readme"]):
 if not target.startswith(("https:","http:","#")):assert c["canonical"]+"/"+target in all_paths,target
for r in final:read(r["original_path"],r)
m={"schema":"hepta.publication-manifest.v1","status":"FROZEN_PUBLICATION_SNAPSHOT","source_directory":str(snapshot),"destination_directory":"","approved_base":base,"manifest_self_group":"99_metadata","files":final,"groups":groups,"file_count_excluding_manifest":len(final),"total_bytes_excluding_manifest":sum(r["bytes"] for r in final),"actual_public_file_count":4,"scientific_source_count":21,"private_payload_files":0,"original_inventory":c["inventory"],"scope":c["scope"]}
name=c["canonical"]+"/PUBLICATION_MANIFEST_V1.json";mp=snapshot/name;mb=(json.dumps(m,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
with mp.open("xb") as f:f.write(mb)
assert len([x for x in snapshot.rglob("*") if x.is_file()])==len(final)+1
def save(name,obj):
 b=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
 with (root/name).open("xb") as f:f.write(b)
 return dict(path=str(root/name),**ident(b))
publisher={"name":c["publication_name"],"source_directory":str(snapshot),"approved_base":base,"manifest_sha256":ident(mb)["sha256"],"manifest_name":name,"destination_directory":"","groups":[{"group":g["name"],"message":g["message"]} for g in groups],"file_count":len(final)+1,"allow_existing_directory":True}
pc=save("PUBLISHER_CONFIG_V1.json",publisher);mpin=dict(path=str(mp),**ident(mb))
rp=save("PREPARE_RECEIPT_V1.json",{"schema":"hepta.critic-contract-publication-preparation.v1","passed":True,"manifest":mpin,"publisher_config":pc,"files_including_manifest":len(final)+1,"groups":groups,"payload_bytes":m["total_bytes_excluding_manifest"],"original_public_count":4,"scientific_source_count":21,"private_payload_count":0,"all_originals_unchanged":True,"all_destinations_absent_at_base":True,"scientific_executions":0})
print(json.dumps({"passed":True,"manifest":mpin,"publisher_config":pc,"prepare_receipt":rp,"files":len(final)+1,"payload_bytes":m["total_bytes_excluding_manifest"],"groups":groups}))
