import ast,difflib,hashlib,json,os,pathlib,stat,sys
data=json.loads(sys.stdin.buffer.read())
root=pathlib.Path(data["root"]);os.umask(0o077)
if str(root)!="/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/finite_census_interval_source_v2":raise ValueError("fixed new source root")
def pin(p):
 p=pathlib.Path(p);s=p.lstat()
 if not stat.S_ISREG(s.st_mode) or p.is_symlink() or s.st_nlink!=1 or s.st_size>131072:raise ValueError("bounded unique regular source")
 b=p.read_bytes()
 return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def verify():
 rows=[]
 for row in data["pins"]:
  got=pin(row["path"])
  if got!=row:raise ValueError("basis identity changed")
  rows.append(got)
 return rows
def save(name,value):
 relative=pathlib.PurePosixPath(name)
 if relative.is_absolute() or ".." in relative.parts:raise ValueError("relative source path")
 p=root/relative;p.parent.mkdir(parents=True,exist_ok=True)
 b=(value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
 if len(b)>131072:raise ValueError("source size cap")
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(p)
before=verify()
for name,value in data["files"].items():
 if name.endswith(".py"):ast.parse(value,filename=name)
tree=ast.parse(pathlib.Path(data["profile_source"]).read_text())
words=[ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="PROFILE_WORDS" for t in n.targets)]
if words!=[tuple(data["profile_words"])]:raise ValueError("original parameter word identity")
root.mkdir(exist_ok=False)
rows=[dict(save(name,value),relative_path=name) for name,value in data["files"].items()]
changes=[];patch=""
for old,new in data["revision_pairs"]:
 oldpath=pathlib.Path(old)
 patch+="".join(difflib.unified_diff(oldpath.read_text().splitlines(True),data["files"][new].splitlines(True),fromfile="v1/"+oldpath.name,tofile="v2/"+pathlib.Path(new).name))
 changes.append({"old":pin(oldpath),"new":pin(root/new)})
revision={"schema":"hepta.finite-census-interval-source-revision.v2","state":"SOURCE_ONLY","parent_freeze":data["parent_freeze"],"independent_review_v1":data["peer_review"],"corrections":data["corrections"],"changed_sources":changes,"V1_sources_modified":False,"cases_unchanged":48,"rejections_unchanged":10,"candidate_imports":0,"numerical_executions":0}
rows.append(dict(save("REVISION_V2.patch",patch),relative_path="REVISION_V2.patch"))
rows.append(dict(save("SOURCE_REVISION_V2.json",revision),relative_path="SOURCE_REVISION_V2.json"))
after=verify()
if before!=after:raise ValueError("basis changed during source write")
group_rows=[]
for name,members in data["groups"].items():
 lines=sum(len(data["files"][member].splitlines()) for member in members if isinstance(data["files"][member],str))
 if lines>=500:raise ValueError("ordinary handwritten source group exceeds cap")
 group_rows.append({"name":name,"files":members,"handwritten_source_lines":lines})
receipt=save("SOURCE_READBACK_V2.json",{"schema":"hepta.finite-census-interval-source-readback.v2","before":before,"after":after,"files":rows,"groups":group_rows,"python_AST_files":sum(n.endswith(".py") for n in data["files"]),"original_profile_AST":True,"candidate_imports":0,"numeric_evaluations":0,"scientific_runs":0})
rows.append(dict(receipt,relative_path="SOURCE_READBACK_V2.json"))
freeze=save("SOURCE_FREEZE_V2.json",{"schema":"hepta.finite-census-interval-source-freeze.v1","source_version":"V2","state":"SOURCE_ONLY","files":rows,"groups":group_rows,"scientific_execution_authorized":False})
locations=save("SOURCE_LOCATIONS_V2.json",{"root":str(root),"files":rows,"freeze":freeze})
candidate=save("SOURCE_CANDIDATE_V2.json",{"schema":"hepta.finite-census-interval-candidate.v2","state":"SOURCE_ONLY_READY_FOR_INDEPENDENT_REVIEW","root":str(root),"freeze":freeze,"locations":locations,"parent_freeze":data["parent_freeze"],"records_proposed":48,"rejections_proposed":10,"scientific_execution_authorized":False,"candidate_imports":0,"numeric_evaluations":0,"basis_files":len(before),"source_import_package":"finite_census_interval_v2"})
print(json.dumps({"freeze":freeze,"candidate":candidate,"locations":locations,"files":rows,"groups":group_rows,"basis_files":len(before),"scientific_runs":0},sort_keys=True))
