import ast,hashlib,io,json,os,sys,tarfile
from pathlib import Path
p=json.load(sys.stdin)
b=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v3")
b.mkdir(exist_ok=False)
files=p["files"]
receipt=json.loads(files["INPUT_PIN_RECEIPT.json"])
assert set(receipt)=={"schema","operation","job_id","request_digest","terminal","source_result"}
def no_private_fields(value):
 if isinstance(value,dict):
  assert not any(any(tag in key.lower() for tag in ("nonce","session","account","ssh_target")) for key in value)
  for child in value.values():no_private_fields(child)
 elif isinstance(value,list):
  for child in value:no_private_fields(child)
no_private_fields(receipt)
checks=[]
assert files["source/isolate.py"]==Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v2/source/isolate.py").read_text()
assert files["source/owned_copy.py"]==Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v2/source/owned_copy.py").read_text()
assert files["source/supervisor.py"]==Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v2/source/supervisor.py").read_text()
old_process=Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v2/source/bounded_process.py").read_text()
needle='        process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,\n            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)'
replacement='        with open("/dev/null", "rb", buffering=0) as null_input:\n            process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=null_input,\n                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)'
assert old_process.count(needle)==1 and files["source/bounded_process.py"]==old_process.replace(needle,replacement)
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
 records.append({"path":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"lines":0 if name.endswith(".xz") else data.count(b"\n")})
for name,text in files.items(): write(name,text)
cache=Path("/home/qian-qi/.cache/ndu-native-offline-cache-inputs-282018167c22-v2/PINNED_CACHE_INPUTS.json.xz").read_bytes()
assert len(cache)==117664 and hashlib.sha256(cache).hexdigest()=="f0df5d8fab26e7f874511c89e939e6dcc51e557d182893e2a2c780a8392f7589"
write("inputs/PINNED_CACHE_INPUTS.json.xz",cache)
review={"schema":"hepta.native-offline-admission.static-review.v1","checks":checks,"phase":"SOURCE_ONLY","Landlock_runtime_calls":0,"Cargo_calls":0,"cache_copy_calls":0,"Rust_tests":0,"Native_runs":0,"ast_only":True}
write("STATIC_REVIEW.json",json.dumps(review,sort_keys=True,separators=(",",":"))+"\n")
groups=[["source/isolate.py","source/bounded_process.py","source/owned_copy.py"],["source/supervisor.py","CONFIG.json","REQUESTS.json"],["SOURCE_BINDINGS.json","PROTOCOL_ZH.md","V2_CHANGE_ZH.md","V3_CHANGE_ZH.md","INPUT_PIN_RECEIPT.json","FREEZE_WRITER.py","STATIC_REVIEW.json","SOURCE_MANIFEST.json","inputs/PINNED_CACHE_INPUTS.json.xz"]]
manifest={"schema":"hepta.native-offline-admission.source-manifest.v3","phase":"SOURCE_ONLY_NOT_EXECUTED","files":records.copy(),"publication_groups":groups}
write("SOURCE_MANIFEST.json",json.dumps(manifest,sort_keys=True,separators=(",",":"))+"\n")
actual={r["path"]:0 if r["path"].endswith(".xz") else len((b/r["path"]).read_text().splitlines()) for r in records}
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
