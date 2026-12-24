import ast,base64,hashlib,io,json,os,stat,sys,tarfile,time
from pathlib import Path
p=json.load(sys.stdin)
root=Path(p["root"])
started=time.monotonic_ns()
def need(ok,label):
 if not ok: raise ValueError(label)
def ident(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path,cap=16777216):
 path=Path(path)
 need(path.resolve(strict=True)==path,"canonical file")
 before=path.lstat()
 need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=cap,"ordinary bounded file")
 raw=path.read_bytes()
 after=path.lstat()
 snap=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
 need(snap(before)==snap(after) and len(raw)==before.st_size,"stable full bytes")
 return raw
raw=read(root/"payload_v1/colab_full_checkpoint.py",262144)
specraw=read(root/"payload_v1/INPUTS.json")
buildraw=read(root/"payload_v1/BUILD_RESULT.json")
template=read(root/"execution/bootstrap_template.py")
for name,data in (("payload",raw),("spec",specraw),("build",buildraw),("template",template)):
 need(ident(data)==p[name],"fixed "+name)
spec=json.loads(specraw)
frozenraw=read(root/"stage_v1/source/SOURCE_FREEZE.json")
frozen=json.loads(frozenraw)
receipt=read(root/"transport_v1/PUBLICATION_RECEIPT.json")
expected={"source/"+n:v for n,v in frozen["sources"].items()}
expected.update({"inputs/"+n:v for n,v in frozen["inputs"].items()})
expected["source/SOURCE_FREEZE.json"]=ident(frozenraw)
expected["publication/RECEIPT.json"]=ident(receipt)
need(spec["files"]==expected and len(expected)==55,"complete expected roles")
need(spec["source_publication"]==p["publication"] and spec["source_freeze_sha256"]==p["freeze_sha256"],"bound publication")
need(spec["publication_receipt_sha256"]==ident(receipt)["sha256"],"receipt")
module=ast.parse(raw.decode())
values={}
for node in module.body:
 if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
  name=node.targets[0].id
  if name in ("SPEC","CAPSULE_SHA256","CAPSULE_B64"):
   need(name not in values,"unique payload constant")
   values[name]=ast.literal_eval(node.value.args[0]) if name=="SPEC" else ast.literal_eval(node.value)
need(set(values)=={"SPEC","CAPSULE_SHA256","CAPSULE_B64"} and json.loads(values["SPEC"])==spec,"literal spec")
rebuilt=template.decode().replace("__SPEC_JSON__",values["SPEC"]).replace("__CAPSULE_SHA256__",values["CAPSULE_SHA256"]).replace("__CAPSULE_B64__",values["CAPSULE_B64"])
need(rebuilt.encode()==raw,"entire payload equals reviewed template plus literals")
packed=base64.b64decode(values["CAPSULE_B64"],validate=True)
need(ident(packed)==json.loads(buildraw)["capsule"] and ident(packed)["sha256"]==values["CAPSULE_SHA256"],"whole capsule")
main="https://huggingface.co/lijiang/Omni-Diffusion/resolve/2233ee1ae2aa2b63e00466197afdeea0ca9e0901/"
audio="https://huggingface.co/FunAudioLLM/SenseVoiceSmall/resolve/b89267fa807589e4cdafce084da4ed022326d062/"
fetch={}
for name,pin in expected.items():
 if name.startswith("inputs/assets/audio/") or (name.startswith("inputs/assets/text/") and not name.endswith("generation_config.json")):
  fetch[name]={**pin,"url":(audio if "/audio/" in name else main)+Path(name).name}
need(spec["fetch"]==fetch and len(fetch)==8,"fixed eight URLs and full bytes")
before={}
for name,pin in expected.items():
 data=receipt if name=="publication/RECEIPT.json" else read(root/"stage_v1"/name)
 need(ident(data)==pin,"all source input identities")
 before[name]=ident(data)
members={}
expanded=0
with tarfile.open(fileobj=io.BytesIO(packed),mode="r:xz") as archive:
 for member in archive:
  name=member.name
  need(member.isfile() and name in expected and name not in fetch and name not in members,"exact regular unique member")
  need(member.size==expected[name]["bytes"],"member extent")
  expanded+=member.size
  need(expanded<=2097152,"expanded source cap")
  data=archive.extractfile(member).read(member.size+1)
  local=receipt if name=="publication/RECEIPT.json" else read(root/"stage_v1"/name)
  need(data==local and ident(data)==expected[name],"full member byte equality")
  members[name]=ident(data)
need(set(members)==set(expected)-set(fetch) and len(members)==47,"all 47 capsule members")
after={name:ident(read(root/"transport_v1/PUBLICATION_RECEIPT.json") if name=="publication/RECEIPT.json" else read(root/"stage_v1"/name)) for name in expected}
need(after==before,"all 55 inputs stable")
for name,data in (("payload",raw),("spec",specraw),("build",buildraw),("template",template)):
 rel={"payload":"payload_v1/colab_full_checkpoint.py","spec":"payload_v1/INPUTS.json","build":"payload_v1/BUILD_RESULT.json","template":"execution/bootstrap_template.py"}[name]
 need(read(root/rel)==data,"construction input unchanged")
result={"schema":"hepta.omni.fulltext.independent-byte-review.v1","passed":True,"payload":ident(raw),"capsule":ident(packed),"roles":55,"members":47,"fixed_public_assets":8,"all_member_bytes_equal":True,"all_inputs_before_after_equal":True,"full_payload_template_equal":True,"new_model_calls":0,"new_candidate_imports":0,"network_calls":0,"expanded_bytes":expanded,"wall_before_result_ns":time.monotonic_ns()-started}
out=root/"payload_independent_review_v1"
out.mkdir(exist_ok=False)
blob=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
with (out/"RESULT.json").open("xb") as f:
 f.write(blob);f.flush();os.fsync(f.fileno())
need((out/"RESULT.json").read_bytes()==blob,"result full readback")
print(json.dumps({"passed":True,"result":ident(blob),"roles":55,"members":47,"assets":8},sort_keys=True))
