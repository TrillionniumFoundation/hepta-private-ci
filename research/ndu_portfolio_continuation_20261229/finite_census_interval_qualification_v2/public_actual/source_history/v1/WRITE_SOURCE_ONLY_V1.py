import ast,hashlib,json,pathlib,stat,sys
data=json.loads(sys.stdin.buffer.read())
root=pathlib.Path(data["root"])
if str(root)!="/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/finite_census_interval_source_v1":raise ValueError("fixed new source root")
def pin(p):
 p=pathlib.Path(p);s=p.lstat()
 if not stat.S_ISREG(s.st_mode) or p.is_symlink() or s.st_size>131072:raise ValueError("bounded regular source")
 b=p.read_bytes()
 return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def verify():
 rows=[]
 for row in data["pins"]:
  got=pin(row["path"])
  if got["bytes"]!=row["bytes"] or got["sha256"]!=row["sha256"]:raise ValueError("basis identity changed")
  rows.append(got)
 return rows
def save(name,value):
 relative=pathlib.PurePosixPath(name)
 if relative.is_absolute() or ".." in relative.parts:raise ValueError("relative source path")
 p=root/relative;p.parent.mkdir(parents=True,exist_ok=True)
 b=(value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
 if len(b)>131072:raise ValueError("source size cap")
 with p.open("xb") as f:f.write(b)
 p.chmod(0o600)
 return pin(p)
before=verify()
for name,value in data["files"].items():
 if name.endswith(".py"):ast.parse(value,filename=name)
root.mkdir(exist_ok=False);root.chmod(0o700)
rows=[dict(save(name,value),relative_path=name) for name,value in data["files"].items()]
after=verify()
if before!=after:raise ValueError("basis changed during write")
group_rows=[]
for name,members in data["groups"].items():
 lines=sum(len(data["files"][member].splitlines()) for member in members if isinstance(data["files"][member],str))
 if lines>=500:raise ValueError("ordinary commit group exceeds declared source cap")
 group_rows.append({"name":name,"files":members,"source_lines":lines})
receipt=save("SOURCE_READBACK_V1.json",{"schema":"hepta.finite-census-interval-source-readback.v1","before":before,"after":after,"files":rows,"groups":group_rows,"python_AST_files":sum(n.endswith(".py") for n in data["files"]),"candidate_imports":0,"numeric_evaluations":0,"scientific_runs":0})
rows.append(dict(receipt,relative_path="SOURCE_READBACK_V1.json"))
freeze=save("SOURCE_FREEZE_V1.json",{"schema":"hepta.finite-census-interval-source-freeze.v1","state":"SOURCE_ONLY","files":rows,"groups":group_rows,"scientific_execution_authorized":False})
locations=save("SOURCE_LOCATIONS_V1.json",{"root":str(root),"files":rows,"freeze":freeze})
candidate=save("SOURCE_CANDIDATE_V1.json",{"schema":"hepta.finite-census-interval-candidate.v1","state":"SOURCE_ONLY_READY_FOR_INDEPENDENT_REVIEW","root":str(root),"freeze":freeze,"locations":locations,"records_proposed":48,"rejections_proposed":10,"scientific_execution_authorized":False,"candidate_imports":0,"numeric_evaluations":0,"basis_files":len(before)})
print(json.dumps({"freeze":freeze,"candidate":candidate,"locations":locations,"files":rows,"groups":group_rows,"scientific_runs":0},sort_keys=True))
