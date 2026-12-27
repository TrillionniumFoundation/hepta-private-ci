import hashlib,json,os,resource,stat,sys
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(15,15))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
os.umask(0o077)
raw=sys.stdin.buffer.read(1048577)
def need(ok,code):
 if not ok: raise ValueError(code)
def pin(x): return {"bytes":len(x),"sha256":hashlib.sha256(x).hexdigest()}
def meta(s): return [str(s.st_dev),str(s.st_ino),str(s.st_mode),str(s.st_size),str(s.st_mtime_ns),str(s.st_ctime_ns)]
need(len(raw)<=1048576 and hashlib.sha256(raw).hexdigest()=="4414c193e02acf24e945c2c2fcd7db2d5e30d9426012941728aec1c6380a360b","fixed_prepare_payload")
b=json.loads(raw)
need(b["schema"]=="hepta.FIT240.native-margin-input-prepare.v1" and len(b["files"])==15 and set(b["copy_inputs"])=={"CAPTURE.json","WEIGHTS.json"},"fixed_members")
dst=Path(b["destination"]);src=Path(b["source_input_root"])
need(src.resolve(strict=True)==src and dst.parent.resolve(strict=True)==dst.parent and not dst.exists() and not dst.is_symlink(),"canonical_fresh_namespace")
def read(path,expected=None,limit=4194304,single=True):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and 0<before.st_size<=limit and (not single or before.st_nlink==1),"bounded_regular_input")
  chunks=[];size=0
  while True:
   piece=os.read(fd,65536);size+=len(piece);need(size<=limit,"read_bound")
   if not piece: break
   chunks.append(piece)
  after=os.fstat(fd);named=os.stat(path,follow_symlinks=False)
  need(meta(before)==meta(after)==meta(named) and size==before.st_size,"stable_named_input")
  data=b"".join(chunks)
  if expected is not None: need(pin(data)==expected,"fixed_input_pin")
  return data,meta(after)
 finally: os.close(fd)
data={};expected={}
for item in b["files"]:
 name=item["name"];need(Path(name).name==name and name not in data and (name.endswith(".py") or name=="SOURCE_FREEZE.json"),"source_name")
 body=item["content"].encode("utf-8");need(pin(body)==item["pin"],"source_payload_pin")
 data[name]=body;expected[name]=item["pin"]
freeze=json.loads(data["SOURCE_FREEZE.json"])
need(pin(data["SOURCE_FREEZE.json"])==b["source_freeze_pin"] and freeze["schema"]=="hepta.FIT240.grid-safe-source-freeze.v2" and len(freeze["files"])==14,"new_fixed_freeze")
need(set(freeze["files"])==set(data)-{"SOURCE_FREEZE.json"} and all(expected[n]==p for n,p in freeze["files"].items()),"all14_source_pins")
for name in sorted(freeze["files"]): compile(data[name],name,"exec",dont_inherit=True,optimize=0)
observed={}
for name,expected_pin in sorted(b["copy_inputs"].items()):
 data[name],observed[name]=read(src/name,expected_pin);expected[name]=expected_pin
need(len(data)==17 and sum(map(len,data.values()))==6006051,"fixed17_total_bytes")
python_path=Path(sys.executable).resolve(strict=True);python_raw,python_meta=read(python_path,limit=16777216,single=False)
dst.mkdir(mode=0o700);inputs=dst/"inputs";inputs.mkdir(mode=0o700);written={}
for name,body in sorted(data.items()):
 path=inputs/name;fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  position=0
  while position<len(body):
   count=os.write(fd,body[position:position+65536]);need(count>0,"positive_write");position+=count
  os.fsync(fd)
 finally: os.close(fd)
 full,identity=read(path,expected[name]);need(full==body,"complete_member_readback");written[name]={"pin":pin(full),"metadata":identity}
for name,expected_pin in sorted(b["copy_inputs"].items()):
 full,identity=read(src/name,expected_pin);need(full==data[name] and identity==observed[name],"original_inputs_unchanged")
python_after,python_meta_after=read(python_path,limit=16777216,single=False)
need(python_raw==python_after and python_meta==python_meta_after,"python_image_stable")
need(set(p.name for p in inputs.iterdir())==set(data),"complete17_input_namespace")
for directory in (inputs,dst,dst.parent):
 fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try: os.fsync(fd)
 finally: os.close(fd)
print(json.dumps({"schema":"hepta.FIT240.native-margin-prepare-result.v1","complete":True,"destination":str(inputs),"files":written,"original_input_metadata":observed,"python":{"path":str(python_path),"pin":pin(python_raw),"metadata":python_meta,"version":sys.version},"syntax_compiled":14,"imports_of_scientific_sources":0,"gradient_calls":0,"candidates":0,"new_data":0},sort_keys=True,separators=(",",":")),flush=True)
