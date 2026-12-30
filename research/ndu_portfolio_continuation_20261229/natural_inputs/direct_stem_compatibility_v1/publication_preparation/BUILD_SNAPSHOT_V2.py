import ast,difflib,hashlib,json,os,re,subprocess,sys
from pathlib import Path
c=json.load(sys.stdin);os.umask(0o077);os.environ["GIT_NO_LAZY_FETCH"]="1"
C=Path(c["continuation"]);R=Path(c["checkout"]);base=c["base"];canonical=c["canonical"]
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def read(path,pin=None):
 p=Path(path);assert p.is_file() and not p.is_symlink(),str(p);b=p.read_bytes()
 if pin:assert len(b)==pin["bytes"] and ident(b)["sha256"]==pin["sha256"],str(p)
 return b
def scan(v,path):
 if isinstance(v,dict):
  for k,x in v.items():
   if k.lower()=="session_id" and x:
    assert x=="direct-compat-smoke-v1",("unreviewed session value",path,k)
   if k.lower() in {"launch_nonce","lease_key","session_key","access_token","refresh_token","password","kernel_id","endpoint"} and x:raise ValueError("private field "+k+" in "+path)
   scan(x,path)
 elif isinstance(v,list):
  for x in v:scan(x,path)
def validate(b,path):
 s=b.decode();suffix=Path(path).suffix
 assert suffix in {".py",".md",".json",".jsonl",".patch",".log",".txt"},path
 if suffix==".json":scan(json.loads(s),path)
 if suffix==".jsonl":
  for line in s.splitlines():
   if line:scan(json.loads(line),path)
 if suffix==".py":ast.parse(s,filename=path)
 return s
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=R,text=True).strip()==base
assert not subprocess.check_output(["git","status","--porcelain=v1","--untracked-files=all"],cwd=R)
tree={}
for item in subprocess.check_output(["git","ls-tree","-r","-z",base],cwd=R).split(b"\0"):
 if item:
  a,n=item.split(b"\t",1);tree[n.decode()]=a.decode().split()[2]
prior_by_blob={}
for p,h in tree.items():prior_by_blob.setdefault(h,p)
inv=json.loads(read(c["inventory"]["path"],c["inventory"]));extra=json.loads(read(c["extra_inventory"]["path"],c["extra_inventory"]))
application=json.loads(read(c["application"]["path"],c["application"]));app={x["canonical_path"]:x for x in application["rows"]}
assert inv["passed"] and extra["passed"] and len(inv["public_members"])==64
rows=[];sha_map={};aliases=[];public_map=[];deps={};expected={};history=[]
def add(path,dest,pin,category,force=False,count_override=None,classification=None):
 b=read(path,pin);s=validate(b,dest);h=ident(b);lines=len(s.splitlines())
 if not force and h["sha256"] in sha_map:
  target=sha_map[h["sha256"]];aliases.append({"original_path":str(path),"repository_path":target,**h});return target
 previous=prior_by_blob.get(h["git_blob_sha1"])
 count=lines
 kind="New or historical handwritten source/document"
 if Path(dest).suffix in {".json",".jsonl",".log"}:count=0;kind="Frozen JSON metadata or retained execution log"
 elif previous:count=0;kind="Exact already-published Git blob; immutable provenance attached"
 elif Path(dest).suffix==".patch":count=0;kind="Machine-generated difference of frozen sources already represented and counted as source files; no additional algorithm"
 if count_override is not None:count=count_override;kind=classification
 pre={"kind":"absent"}
 if dest in tree:
  assert dest in app and app[dest]["application"]=="replace_if_exact_precondition",dest
  oldpath=C/"natural_inputs/direct_stem_compatibility_source_v2/source_history/original_head"/dest
  old=read(oldpath,app[dest]["baseline"]);oldid=ident(old)
  assert tree[dest]==oldid["git_blob_sha1"]==app[dest]["remote"]["git_blob_sha1"],dest
  delta=list(difflib.unified_diff(old.decode().splitlines(),s.splitlines(),n=0))
  count=sum(x.startswith(("+","-")) and not x.startswith(("+++","---")) for x in delta)
  kind="Only changed lines against exact retained prior Git blob; unchanged production lines are mechanical"
  pre={"kind":"matches_exact_prior_blob","retained_prior_source":str(oldpath),**oldid}
  expected[dest]=oldid["git_blob_sha1"]
 assert 0<=count<500,(dest,count)
 row={"relative_path":dest,"source_path":str(path),"original_path":str(path),**h,"physical_lines":lines,"counted_handwritten_lines":count,"line_classification":kind,"category":category,"publication_precondition":pre,"identical_prior_git_path":previous,"identical_prior_git_commit":base if previous else None}
 rows.append(row);sha_map.setdefault(h["sha256"],dest);return dest
science_prefix="sources/science_repo/"
for x in inv["public_members"]:
 member=x["member"];path=x["source_path"];b=read(path,x)
 if member.startswith(science_prefix):
  dest=member[len(science_prefix):]
  if dest in tree and ident(b)["git_blob_sha1"]==tree[dest]:
   deps[dest]={"path":dest,**ident(b),"base_commit":base,"original_path":path}
   mode="unchanged_existing_dependency"
  else:
   cat="01_profile_and_consumer"
   if "/hia_renewal/native_renewal.py" in dest:cat="02_native_import_admission"
   if "/compatibility_qualification_v1/" in dest:cat="10_qualification_sources"
   dest=add(path,dest,x,cat,True);mode="canonical_qualified_source"
 elif member.startswith("sources/"):
  dest=canonical+"/"+member[len("sources/"):]
  cat="30_transport_sources" if member.startswith("sources/transport/") else "31_prerequisite_evidence"
  dest=add(path,dest,x,cat,True);mode="exact_public_file"
 else:
  dest=add(path,canonical+"/actual/"+member,x,"50_actual_results",True);mode="exact_public_file"
 public_map.append({"original_member":member,"original_path":x["original_path"],"materialized_public_path":path,"repository_path":dest,"mode":mode,**ident(b)})
assert len(deps)==8 and sum(m["mode"]=="canonical_qualified_source" for m in public_map)==12
for x in inv["historical_files"]:
 path=x["path"]
 if "/source_repo/" in path or "/source_history/original_head/" in path:continue
 rel=str(Path(path).relative_to(C))
 if rel.startswith("root_direct_stem_actual_review_v1/"):
  dest=canonical+"/reviews/root_actual/"+rel.split("/",1)[1];cat="60_root_actual_review"
 elif rel.startswith("natural_inputs/direct_stem_compatibility_source_v2/"):
  dest=canonical+"/source_history/core_v2/"+rel.split("/",2)[2];cat="40_core_history"
 elif rel.startswith("natural_inputs/direct_stem_compatibility_qualification_source_v2/"):
  dest=canonical+"/source_history/qualification_v2/"+rel.split("/",2)[2];cat="41_qualification_history"
 else:dest=canonical+"/source_history/transport_v2/"+rel.split("/",2)[2];cat="42_transport_history"
 add(path,dest,x,cat)
for x in extra["files"]:
 path=x["path"];rel=str(Path(path).relative_to(C))
 if rel.startswith("natural_inputs/direct_stem_compatibility_source_v1/"):
  dest=canonical+"/source_history/core_v1/"+rel.split("/",2)[2];cat="40_core_history"
 elif rel.startswith("natural_inputs/direct_stem_compatibility_qualification_source_v1/"):
  dest=canonical+"/source_history/qualification_v1/"+rel.split("/",2)[2];cat="41_qualification_history"
 elif rel.startswith("natural_inputs/direct_stem_compatibility_transport_source_v1/"):
  dest=canonical+"/source_history/transport_v1/"+rel.split("/",2)[2];cat="42_transport_history"
 else:dest=canonical+"/reviews/"+rel;cat="61_source_reviews"
 add(path,dest,x,cat)
q1=C/"natural_inputs/direct_stem_compatibility_qualification_source_v1/source_repo/tools/hcsn/direct_stem_20261227/compatibility_qualification_v1/full.py"
add(q1,canonical+"/source_history/qualification_v1/full.py",None,"41_qualification_history")
oldcore=C/"natural_inputs/direct_stem_compatibility_source_v1/source_repo/tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py"
old=read(oldcore,{"bytes":31058,"sha256":"1fed5144724f001f990d221b32447bfe3eb0f081710751b9eca4dc11142d63be"})
new=read(app["tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py"]["qualified_source"]["path"])
patch=C/"natural_inputs/direct_stem_compatibility_source_v2/REVISION_V2.patch"
derived="".join(difflib.unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),fromfile="candidate_v1/tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py",tofile="candidate_v2/tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py",n=4))
assert derived.encode()==read(patch)
history.append({"version":"core_v1_native","original_path":str(oldcore),**ident(old),"representation":"Exact current canonical source plus retained byte-exact unified V1-to-V2 patch; unchanged prior Git source is already public","patch_path":str(patch),"patch_sha256":ident(read(patch))["sha256"],"recomputed_diff_exact":True})
for x in c["additional_files"]:
 add(x["path"],canonical+"/"+x["destination"],x.get("pin"),x["category"])
for a in application["rows"]:
 if "diff" in a:add(a["diff"]["path"],canonical+"/canonical_application/"+Path(a["diff"]["path"]).name,a["diff"],"43_canonical_application")
root=Path(c["output"]);root.mkdir();snapshot=root/"snapshot";snapshot.mkdir();generated=root/"generated_originals";generated.mkdir()
def generate(dest,text,cat):
 f=generated/dest;f.parent.mkdir(parents=True,exist_ok=True)
 with f.open("xb") as w:w.write(text.encode())
 return add(f,dest,None,cat,True)
def js(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2)+"\n"
generate(canonical+"/README_ZH.md",c["readme"],"70_readout")
generate("tools/hcsn/direct_stem_20261227/compatibility_qualification_v1/README_ZH.md",c["canonical_readme"],"11_qualification_docs")
generate(canonical+"/PUBLIC_MEMBER_MAP_V1.json",js({"schema":"hepta.direct-stem-public-member-map.v1","passed":True,"original_public_count":64,"members":public_map,"scientific_sources":20,"single_canonical_copies":12,"unchanged_existing_dependencies":list(deps.values()),"private_payloads_copied":0}),"99_metadata")
generate(canonical+"/HISTORY_AND_ALIAS_MAP_V1.json",js({"schema":"hepta.direct-stem-history-representation.v1","history":history,"exact_duplicate_aliases":aliases,"scope":"Original historical directories stay immutable on ROG. Exact duplicate sources and metadata are represented once. Current-source and prior Git references are immutable identities, not mutable main assumptions."}),"99_metadata")
generate(canonical+"/publication_preparation/BUILD_SNAPSHOT_V2.py",c["source"],"80_publication_preparation")
for item in c["builder_history"]:generate(canonical+"/publication_preparation/history/"+item["name"],item["text"],"81_publication_history")
generate(canonical+"/PUBLICATION_SCOPE_V1.json",js(c["scope"]),"99_metadata")
for x in [c["inventory"],c["extra_inventory"],c["application"]]:read(x["path"],x)
bins={}
for r in rows:bins.setdefault(r["category"],[]).append(r)
groups=[]
for name,items in sorted(bins.items()):
 items.sort(key=lambda x:x["relative_path"]);part=1;current=[];count=0
 def close(items,count,part):
  group=name+"_"+str(part).zfill(2)
  for item in items:item["group"]=group
  groups.append({"name":group,"message":"Fix B01 "+name.split("_",1)[1].replace("_"," ")+(" part "+str(part) if part>1 else ""),"file_count":len(items),"handwritten_lines":count})
 for item in items:
  n=item["counted_handwritten_lines"]
  if current and count+n>=500:close(current,count,part);current=[];count=0;part+=1
  current.append(item);count+=n
 close(current,count,part)
assert len({x["relative_path"] for x in rows})==len(rows)
for row in rows:
 rel=row["relative_path"];b=read(row["source_path"],row);validate(b,rel)
 if rel not in expected:assert rel not in tree and not (R/rel).exists(),rel
 f=snapshot/rel;f.parent.mkdir(parents=True,exist_ok=True)
 with f.open("xb") as w:w.write(b)
 assert f.read_bytes()==b
 row["source_path"]=str(f)
for member in public_map:
 dest=member["repository_path"]
 b=(snapshot/dest).read_bytes() if (snapshot/dest).is_file() else subprocess.check_output(["git","show",base+":"+dest],cwd=R)
 assert ident(b)["sha256"]==member["sha256"] and len(b)==member["bytes"]
for row in rows:read(row["original_path"],row)
manifest_name=canonical+"/PUBLICATION_MANIFEST_V2.json"
manifest={"schema":"hepta.publication-manifest.v1","status":"FROZEN_PUBLICATION_SNAPSHOT","source_directory":str(snapshot),"destination_directory":"","approved_base":base,"manifest_self_group":"99_metadata_01","files":rows,"groups":groups,"expected_existing_git_blobs":expected,"required_dependency_sha256":{p:r["sha256"] for p,r in deps.items()},"public_member_count":64,"scientific_source_count":20,"public_member_map":public_map,"unchanged_dependencies":list(deps.values()),"source_aliases":aliases,"historical_representation":history,"scope":c["scope"],"file_count_excluding_manifest":len(rows),"total_bytes_excluding_manifest":sum(r["bytes"] for r in rows),"private_payload_count":0}
mp=snapshot/manifest_name;mb=js(manifest).encode()
with mp.open("xb") as w:w.write(mb)
assert sum(f.is_file() for f in snapshot.rglob("*"))==len(rows)+1
def save(name,o):
 b=js(o).encode();p=root/name
 with p.open("xb") as w:w.write(b)
 return {"path":str(p),**ident(b)}
config={"name":c["publication_name"],"source_directory":str(snapshot),"approved_base":base,"manifest_sha256":ident(mb)["sha256"],"manifest_name":manifest_name,"destination_directory":"","groups":[{"group":g["name"],"message":g["message"]} for g in groups],"file_count":len(rows)+1,"allow_existing_directory":True,"expected_existing_git_blobs":expected,"required_dependency_sha256":{p:r["sha256"] for p,r in deps.items()}}
cp=save("PUBLISHER_CONFIG_V1.json",config)
receipt=save("PREPARE_RECEIPT_V1.json",{"schema":"hepta.direct-stem-publication-preparation.v1","passed":True,"manifest":{"path":str(mp),**ident(mb)},"publisher_config":cp,"files_including_manifest":len(rows)+1,"payload_bytes":manifest["total_bytes_excluding_manifest"],"public_members_mapped":64,"canonical_changed_sources":4,"canonical_new_qualification_sources":8,"unchanged_dependencies":8,"groups":groups,"originals_unchanged":True,"private_payloads_read_or_copied":0,"science_execution_count":0,"source_inventories":[c["inventory"],c["extra_inventory"]],"application_map":c["application"]})
print(json.dumps({"passed":True,"manifest":{"path":str(mp),**ident(mb)},"publisher_config":cp,"prepare_receipt":receipt,"files":len(rows)+1,"payload_bytes":manifest["total_bytes_excluding_manifest"],"groups":groups}))
