import ast,hashlib,io,json,os,sys,tarfile
from pathlib import Path
p=json.load(sys.stdin)
b=Path("/home/qian-qi/.cache/ndu-nonstrict-admission-saved-values-282018167c22-v1")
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
assert hashlib.sha256(files["source/admission.py"].encode()).hexdigest()=="66ee81f8244e9f08bee31931cdc592db7a0bbdff31f2f303ef70d93f7a8b8807"
pins=json.loads(files["INPUT_PINS.json"]); producer=Path(pins["producer_dir"])
assert hashlib.sha256((producer/"SOURCE_MANIFEST.json").read_bytes()).hexdigest()==pins["producer_source_sha256"]
root=(producer/"run_v1/RESULT.json").read_bytes()
assert len(root)==pins["producer_result_bytes"] and hashlib.sha256(root).hexdigest()==pins["producer_result_sha256"]
readback=[]
for pin in pins["artifacts"]:
 data=(producer/"run_v1"/pin["path"]).read_bytes()
 assert len(data)==pin["bytes"] and hashlib.sha256(data).hexdigest()==pin["sha256"]
 readback.append(dict(pin,full_byte_readback=True))
records=[]
def write(name,data):
 if isinstance(data,str): data=data.encode()
 path=b/name; path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as h: h.write(data);h.flush();os.fsync(h.fileno())
 records.append({"path":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"lines":data.count(b"\n")})
for name,text in files.items(): write(name,text)
write("AUTHOR_INPUT_READBACK.json",json.dumps({"files":readback,"integer_admission_calls":0,"exp_log_calls":0,"Bellman_backups":0},sort_keys=True,separators=(",",":"))+"\n")
write("STATIC_REVIEW.json",json.dumps({"checks":checks,"phase":"SOURCE_ONLY","integer_admission_calls":0,"model_calls":0,"Native_runs":0,"ast_only":True},sort_keys=True,separators=(",",":"))+"\n")
groups=[["source/admission.py","source/menu_contract.py","source/saved_values.py"],["source/run_saved.py","THEORY_ZH.md","PROTOCOL_ZH.md","PLAN.json"],["INPUT_PINS.json","SOURCE_BINDINGS.json","REQUEST.json","FREEZE_WRITER.py","AUTHOR_INPUT_READBACK.json","STATIC_REVIEW.json","SOURCE_MANIFEST.json"]]
manifest={"schema":"hepta.nonstrict.saved-values.source-manifest.v1","phase":"SOURCE_ONLY_NOT_EXECUTED","files":records.copy(),"publication_groups":groups}
write("SOURCE_MANIFEST.json",json.dumps(manifest,sort_keys=True,indent=2)+"\n")
actual={r["path"]:len((b/r["path"]).read_text().splitlines()) for r in records}
totals=[sum(actual[n] for n in group) for group in groups]
assert all(n<500 for n in totals)
archive=b/"FULL_SOURCE.tar.xz"
with tarfile.open(archive,"x:xz",preset=6) as tar:
 for r in records:
  content=(b/r["path"]).read_bytes();info=tarfile.TarInfo(r["path"]);info.size=len(content);info.mtime=0;info.mode=0o644;tar.addfile(info,io.BytesIO(content))
with tarfile.open(archive,"r:xz") as tar:
 members=tar.getmembers();assert len(members)==len(records)
 for member,r in zip(members,records): assert member.name==r["path"] and tar.extractfile(member).read()==(b/r["path"]).read_bytes()
def ident(path):
 data=path.read_bytes();return {"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
result={"manifest":ident(b/"SOURCE_MANIFEST.json"),"archive":ident(archive),"files":len(records),"publication_group_lines":totals,"AST_only":True,"integer_admission_calls":0}
with (b/"DELIVERY.json").open("x") as h:json.dump(result,h,sort_keys=True);h.write("\n");h.flush();os.fsync(h.fileno())
print(json.dumps(result,sort_keys=True))
