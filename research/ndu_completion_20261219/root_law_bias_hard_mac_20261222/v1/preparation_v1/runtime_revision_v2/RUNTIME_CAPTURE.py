import argparse,ast,codecs,hashlib,importlib,json,os,stat,sys,time
from pathlib import Path
p=json.load(sys.stdin);started=time.monotonic();cpu=time.process_time()
root=Path(p["root"]);root.mkdir(parents=False,exist_ok=False,mode=0o700)
cache=Path(sys.pycache_prefix);assert cache==root/"pycache" and not cache.exists();cache.mkdir()
assert sys.flags.isolated==1 and sys.flags.no_site==1 and sys.flags.dont_write_bytecode==1 and sys.flags.optimize==0
assert not any(os.environ.get(k) for k in ("LD_PRELOAD","LD_AUDIT","LD_LIBRARY_PATH"))
def check():
    assert time.monotonic()-started<75,"metadata_deadline"
def identity(path,cap=1<<30):
    check();path=Path(path);assert path.is_absolute() and path.resolve(strict=True)==path
    a=path.lstat();assert stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap
    h=hashlib.sha256();count=0
    with path.open("rb") as f:
        while True:
            block=f.read(1048576)
            if not block:break
            count+=len(block);h.update(block);check()
    b=path.lstat();fields=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
    assert all(getattr(a,k)==getattr(b,k) for k in fields) and count==b.st_size
    return {"bytes":count,"sha256":h.hexdigest()}
def raw_json(path,sha):
    ident=identity(path,1<<24);assert ident["sha256"]==sha
    raw=Path(path).read_bytes();assert hashlib.sha256(raw).hexdigest()==sha
    return json.loads(raw),ident
def put(name,value,raw=False):
    data=value.encode() if raw else (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    with (root/name).open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    assert (root/name).read_bytes()==data
    return identity(root/name)
put("RUNTIME_CAPTURE.py",p["writer_source"],True)
manifest,manifest_pin=raw_json(p["source_manifest"],p["source_manifest_sha256"])
source=Path(p["source_manifest"]).parent
local={Path(n).stem for n in manifest["files"] if n.endswith(".py")}
imports=set();source_seen={};ast_files=0
for name,pin in manifest["files"].items():
    file=source/name;seen=identity(file,1<<24)
    assert seen=={k:pin[k] for k in ("bytes","sha256")};source_seen[name]=seen
    if name.endswith(".py"):
        tree=ast.parse(file.read_text(),filename=name);ast_files+=1
        assert not any(isinstance(n,ast.ImportFrom) and n.module=="__future__" for n in ast.walk(tree))
        for node in ast.walk(tree):
            names=[n.name for n in node.names] if isinstance(node,ast.Import) else ([node.module] if isinstance(node,ast.ImportFrom) and node.level==0 and node.module else [])
            for module in names:
                first=module.split(".")[0]
                if first in local:continue
                assert first in sys.stdlib_module_names,"unexpected_external_import:"+module
                imports.add(module)
imports.add("ctypes._layout")
for module in sorted(imports):importlib.import_module(module)
for encoding in ("ascii","utf-8","latin-1","cp437"):codecs.lookup(encoding)
parser=argparse.ArgumentParser(add_help=False);parser.add_argument("--metadata-only")
module_paths={}
for name,module in sorted(sys.modules.items()):
    path=getattr(module,"__file__",None)
    if path:
        resolved=str(Path(path).resolve(strict=True))
        assert resolved.startswith("/usr/lib/python3.14/"),"nonstdlib_module:"+name
        module_paths[name]=resolved
mapping_paths=set()
for line in Path("/proc/self/maps").read_text().splitlines():
    fields=line.split(None,5)
    if len(fields)==6 and fields[5].startswith("/"):
        assert not fields[5].endswith(" (deleted)"),"unexpected_deleted_metadata_mapping"
        mapping_paths.add(str(Path(fields[5]).resolve(strict=True)))
all_paths=set(p["baseline_runtime"])|set(module_paths.values())|mapping_paths|{str(Path(sys.executable).resolve(strict=True))}
runtime={path:identity(path,1<<27) for path in sorted(all_paths)}
assert all(runtime[path]==pin for path,pin in p["baseline_runtime"].items()) and len(p["baseline_runtime"])==149
binding=dict(schema="hepta.hard-mac.stdlib-runtime.v1",interpreter=str(Path(sys.executable).resolve(strict=True)),python_version=list(sys.version_info[:3]),files=runtime,captured_imports=sorted(imports),module_files=module_paths,file_backed_runtime_mapping_files=sorted(mapping_paths),baseline_149_equal=True,source_imports=0)
runtime_pin=put("RUNTIME_BINDINGS.json",binding)
config,config_pin=raw_json(p["cost_config"],p["cost_config_sha256"])
pins,pins_pin=raw_json(p["input_bindings"],p["input_bindings_sha256"])
take=lambda item:{key:item[key] for key in ("bytes","sha256")}
expected={config["data_path"]:take(pins["data"])}
expected.update({str(Path(config["baseline_root"])/name):pin for name,pin in pins["baseline_files"].items()})
for seed in (7103,8207,9301):
    label=str(seed)
    expected[str(Path(config["old_frozen_root"])/"fixed_directions"/("CERTIFICATE_"+label+".json"))]=pins["fixed_gradient_certificates"][label]
    for role in ("actor","generator","checkpoint"):expected[config["models"][label][role]]=take(pins["original_models"][label][role])
assert len(expected)==67 and sum(v["bytes"] for v in expected.values())<1<<30
observed={path:identity(path) for path in sorted(expected)};assert observed==expected
precheck_pin=put("INPUT_PRECHECK.private.json",dict(files=observed,source_manifest=manifest_pin,cost_config=config_pin,input_bindings=pins_pin,original_model_imports=0,new_cost_vectors=0,new_LPs=0,qualification_runs=0))
assert {name:identity(source/name,1<<24) for name in source_seen}==source_seen
check()
result=dict(schema="hepta.hard-mac.runtime-metadata-result.v1",passed=True,runtime_files=len(runtime),baseline_runtime_unchanged=149,ast_files=ast_files,source_files=len(source_seen),input_files=len(observed),input_bytes=sum(v["bytes"] for v in observed.values()),runtime_binding=runtime_pin,input_precheck=precheck_pin,source_imports=0,new_cost_vectors=0,new_LPs=0,new_models=0,new_qualifications=0,wall_before_result_seconds=time.monotonic()-started,cpu_before_result_seconds=time.process_time()-cpu)
result_pin=put("RESULT.json",result)
print(json.dumps(dict(result=result_pin,runtime_binding=runtime_pin,runtime_files=len(runtime),input_files=len(observed),passed=True,source_imports=0),sort_keys=True))
