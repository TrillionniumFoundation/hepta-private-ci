import ast,hashlib,io,json,os,sys,tarfile
from pathlib import Path
p=json.load(sys.stdin)
b=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v1")
b.mkdir(exist_ok=False)
files=p["files"]
checks=[]
for name,text in files.items():
 path=Path(name)
 assert not path.is_absolute() and ".." not in path.parts
 if name.endswith(".py"):
  tree=ast.parse(text,filename=name)
  assert not any(isinstance(x,ast.ImportFrom) and x.module=="__future__" for x in ast.walk(tree))
  checks.append({"path":name,"ast_parse":True,"module_imported":False,"module_executed":False})
 if name.endswith(".json"): json.loads(text)
records=[]
def write(name,data):
 if isinstance(data,str): data=data.encode()
 path=b/name; path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
 records.append({"path":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"lines":data.count(b"\n")})
for name,text in files.items(): write(name,text)
review={"schema":"hepta.native-offline-admission.static-review.v1","checks":checks,"phase":"SOURCE_ONLY","Landlock_runtime_calls":0,"Cargo_calls":0,"cache_copy_calls":0,"Rust_tests":0,"Native_runs":0,"ast_only":True}
write("STATIC_REVIEW.json",json.dumps(review,sort_keys=True,separators=(",",":"))+"\n")
groups=[["source/isolate.py","source/bounded_process.py","source/owned_copy.py"],["source/supervisor.py","CONFIG.json","REQUESTS.json"],["SOURCE_BINDINGS.json","PROTOCOL_ZH.md","FREEZE_WRITER.py","STATIC_REVIEW.json","SOURCE_MANIFEST.json"]]
manifest={"schema":"hepta.native-offline-admission.source-manifest.v1","phase":"SOURCE_ONLY_NOT_EXECUTED","files":records.copy(),"publication_groups":groups}
write("SOURCE_MANIFEST.json",json.dumps(manifest,sort_keys=True,indent=2)+"\n")
actual={r["path"]:len((b/r["path"]).read_text().splitlines()) for r in records}
totals=[sum(actual[name] for name in group) for group in groups]
assert all(n<500 for n in totals)
archive=b/"FULL_SOURCE.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for r in records:
  content=(b/r["path"]).read_bytes(); info=tarfile.TarInfo(r["path"]);info.size=len(content);info.mtime=0;info.mode=0o644;tar.addfile(info,io.BytesIO(content))
with tarfile.open(archive,"r:xz") as tar:
 members=tar.getmembers()
 assert len(members)==len(records)
 for member,r in zip(members,records): assert member.name==r["path"] and tar.extractfile(member).read()==(b/r["path"]).read_bytes()
def ident(path):
 d=path.read_bytes();return {"path":str(path),"bytes":len(d),"sha256":hashlib.sha256(d).hexdigest()}
result={"manifest":ident(b/"SOURCE_MANIFEST.json"),"archive":ident(archive),"files":len(records),"publication_group_lines":totals,"AST_only":True,"Cargo_calls":0}
with (b/"DELIVERY.json").open("x") as h: json.dump(result,h,sort_keys=True);h.write("\n");h.flush();os.fsync(h.fileno())
print(json.dumps(result,sort_keys=True))
