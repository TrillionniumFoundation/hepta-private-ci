import ast,hashlib,json,os,sys
from pathlib import Path
raw=sys.stdin.buffer.read((1<<20)+1)
if len(raw)>1<<20 or hashlib.sha256(raw).hexdigest()!='8120df001505faaaa7107e889fd48663c0cbb6692f8b57597d10d0bfe4a44364':raise ValueError("Exact frozen pure5 packet")
p=json.loads(raw);root=Path(p["root"])
if root!=Path("/home/qian-qi/work/ndu-t-readback-memory-29c21622-20261226-v1"):raise ValueError("Owned unique root")
os.umask(0o077);root.mkdir(exist_ok=False)
def write(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=data:raise OSError("Original source write differs")
write(root/"SOURCE_PACKET.original.json",raw)
for name,text in p["files"].items():
 rel=Path(name)
 if rel.is_absolute() or ".." in rel.parts or rel.as_posix()!=name:raise ValueError("Relative source")
 write(root/rel,text.encode())
mf=(root/"source/SOURCE_MANIFEST.json").read_bytes()
if hashlib.sha256(mf).hexdigest()!=p["source_manifest"]["sha256"]:raise ValueError("MF")
files=json.loads(mf)["files"];compiled=0
if {f.name for f in (root/"source").iterdir()}!=set(files)|{"SOURCE_MANIFEST.json"}:raise ValueError("Exact members")
for name,pin in files.items():
 b=(root/"source"/name).read_bytes()
 if {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}!=pin:raise ValueError("Source words")
 if name.endswith(".py"):compile(ast.parse(b),name,"exec");compiled+=1
write(root/"PREPARATION.json",(json.dumps({"source":p["source_manifest"],"AST_compile_only":compiled,"then_execute_only_M01_to_M05":True,"new_science_authorized":False},sort_keys=True)+"\n").encode())
os.execv("/usr/bin/python3.14",["/usr/bin/python3.14","-I","-B",str(root/"source/qualify_memory.py")])
