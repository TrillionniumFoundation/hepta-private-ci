from pathlib import Path
import base64,hashlib,json,subprocess,sys,time,zipfile
root=Path("/tmp/hepta-kernel-router-native-d965");out=root/"controls-evidence-v2";out.mkdir(exist_ok=False)
payload=json.loads(sys.stdin.read());started=time.perf_counter();entries={}
def add(name,raw):
 if name in entries or name.startswith("/") or ".." in Path(name).parts:raise ValueError("duplicate/unsafe path")
 if len(raw)>131072:raise ValueError("unexpected file size")
 entries[name]=raw
for dirname in ["stage1-verification","stage1-corrected-verification","stage2-verification","stage2-protocol-controls"]:
 paths=[str(path) for path in (root/dirname).rglob("*") if path.is_file() or path.is_symlink()]
 for name in sorted(paths):
  p=Path(name)
  if p.is_symlink() or not p.is_file():raise ValueError("file type")
  add(str(p.relative_to(root)),p.read_bytes())
add("PREPARATION_RESULT.json",(root/"PREPARATION_RESULT.json").read_bytes())
for name,text in payload["sources"].items():add(name,text.encode())
for name in ["codex-rs/hepta-neuron/examples/digits_kernel_router.rs","codex-rs/hepta-neuron/examples/digits_kernel_router/encoder.rs","codex-rs/hepta-neuron/examples/digits_kernel_router/encoder_tests.rs"]:
 add("published-source/"+name,(root/"subject"/name).read_bytes())
add("PROVENANCE.json",(json.dumps(payload["provenance"],indent=2)+"\n").encode())
if len(entries)>100 or sum(map(len,entries.values()))>2_000_000:raise ValueError("evidence bound")
manifest={"schema":"hepta.digits-cauchy-control-archive.v1","files":{name:{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()} for name,raw in sorted(entries.items())}}
add("MANIFEST.json",(json.dumps(manifest,indent=2)+"\n").encode())
archive=out/"native-controls.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as bundle:
 for name,raw in sorted(entries.items()):
  info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;bundle.writestr(info,raw)
with zipfile.ZipFile(archive) as bundle:
 if sorted(bundle.namelist())!=sorted(entries):raise ValueError("member identity")
 for name,pin in manifest["files"].items():
  raw=bundle.read(name)
  if len(raw)!=pin["bytes"] or hashlib.sha256(raw).hexdigest()!=pin["sha256"]:raise ValueError("archive readback")
raw=archive.read_bytes();encoded=base64.b64encode(raw).decode();parts=[]
for index,start in enumerate(range(0,len(encoded),60000)):
 name=f"native-controls.zip.b64.part{index:02d}";part=encoded[start:start+60000];(out/name).write_text(part);parts.append({"name":name,"bytes":len(part),"sha256":hashlib.sha256(part.encode()).hexdigest()})
result={"schema":"hepta.digits-cauchy-control-archive-result.v1","archive":{"name":archive.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"members":len(entries),"manifest_entries":len(manifest["files"]),"uncompressed_bytes":sum(map(len,entries.values()))},"parts":parts,"wall_seconds":time.perf_counter()-started,"archive_verified":True,"model_execution":False}
(out/"ARCHIVE.json").write_text(json.dumps(result,indent=2)+"\n");(out/"MANIFEST.json").write_text(json.dumps(manifest,indent=2)+"\n");print(json.dumps(result),flush=True)
