import argparse,csv,hashlib,json,math,os,pathlib,platform,resource,signal,struct,subprocess,sys,time
from pathlib import Path
ROOT=Path(sys.argv[1])
def sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""):h.update(b)
 return h.hexdigest()
def pin(p):
 p=Path(p).resolve();return {"path":str(p),"bytes":p.stat().st_size,"sha256":sha(p)}
def mappings():
 out={}
 for line in Path("/proc/self/maps").read_text().splitlines():
  fields=line.split(None,5)
  if len(fields)==6 and fields[5].startswith("/") and Path(fields[5]).is_file():
   p=Path(fields[5]).resolve()
   if ".so" in p.name or p==Path(sys.executable).resolve():out[str(p)]=pin(p)
 return list(out.values())
def modules():
 result=[]
 for name,m in sorted(sys.modules.items()):
  spec=getattr(m,"__spec__",None);origin=getattr(spec,"origin",None);p=getattr(m,"__file__",None)
  if p and origin not in ("built-in","frozen") and Path(p).is_file():result.append({"module":name,**pin(p)})
  elif name in ["sys","time","os","resource","math","struct","_struct","signal","_signal"]:
   result.append({"module":name,"origin":origin})
 return result
ns={"__name__":"metadata_only_full_cli_v2","__file__":str(ROOT/"run_once_v2.py")}
exec(compile((ROOT/"run_once_v2.py").read_bytes(),str(ROOT/"run_once_v2.py"),"exec"),ns)
before_maps=mappings();before_names=set(sys.modules)
parsed=ns["parse_cli"](["--execute-frozen-forward-once","--expected-freeze-sha256","e77160a41a1d01b05065f110006377e7ff9129adb4e13d786762f60ff5b1de58"])
assert parsed.execute_frozen_forward_once
assert not (ROOT/"execution-v2").exists()
after_maps=mappings()
old=json.loads((ROOT/"runtime/RUNTIME_PINNED_V1.json").read_bytes())
for p in [old["python"],old["native_loader"],old["ld_so_cache"]]+old["native_dynamic_dependencies"]:
 ns["check_file"](p)
runtime=dict(old)
runtime.update({"schema":"hepta.p15.native226.runtime-pins.v2",
 "kind":"actual_shared_cli_helper_metadata_only_no_main",
 "native_binary":pin(ROOT/"bin/native226"),
 "python_imported_modules":modules(),"python_native_mappings":after_maps,
 "qualification_shared_helper":"parse_cli(argv=None)",
 "qualification_actual_argv":vars(parsed),
 "prior_runtime_pin_sha256":sha(ROOT/"runtime/RUNTIME_PINNED_V1.json"),
 "launcher_sha256":sha(ROOT/"run_once_v2.py"),
 "original_loader_inspection":"retained V1 --list metadata; dependencies rehashed, loader not re-executed",
 "native_model_calls":0})
data=(json.dumps(runtime,sort_keys=True,indent=2)+"\n").encode()
with (ROOT/"runtime/RUNTIME_PINNED_V2.json").open("xb") as f:f.write(data)
qualified=ns["verify_runtime"](runtime,ROOT/"bin/native226")
after_qualification=mappings()
assert {x["path"] for x in after_qualification}<={x["path"] for x in after_maps}
snippets=[]
for name in ["argparse","shutil"]:
 p=Path(sys.modules[name].__file__);lines=p.read_text().splitlines()
 hits=[i for i,l in enumerate(lines) if any(s in l for s in
  ("import shutil","get_terminal_size","import bz2","import lzma","compression import zstd","_get_formatter()"))]
 keep=set()
 for i in hits:keep.update(range(max(0,i-4),min(len(lines),i+7)))
 snippets.append({"module":name,**pin(p),"lines":[{"line":i+1,"text":lines[i]} for i in sorted(keep)]})
summary={"scope":"same parse_cli helper called with explicit frozen-shaped argv; no launcher main, native, solver or CE",
 "native_model_calls":0,"shared_helper":"parse_cli",
 "added_maps_after_cli":sorted({p["path"] for p in after_maps}-{p["path"] for p in before_maps}),
 "added_modules_after_cli":sorted(set(sys.modules)-before_names),
 "runtime_pin_sha256":hashlib.sha256(data).hexdigest(),"runtime_pin_bytes":len(data),
 "qualified":qualified,"source_windows":snippets,"execution_directory_absent":True}
with (ROOT/"runtime/FULL_CLI_METADATA_QUALIFICATION.json").open("x") as f:json.dump(summary,f,sort_keys=True,indent=2);f.write("\n")
print(json.dumps({k:v for k,v in summary.items() if k!="source_windows"},sort_keys=True))
