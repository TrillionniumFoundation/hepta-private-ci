import ast, hashlib, json, os, sys, time
from pathlib import Path
start=time.monotonic()
request=json.load(sys.stdin)
root=Path(request["root"]); root.mkdir(parents=True,exist_ok=False)
source=root/"source"; source.mkdir()
def write(path,raw):
    with path.open("xb",buffering=0) as f:
        v=memoryview(raw)
        while v:
            n=f.write(v)
            if not n: raise OSError("Nonprogressing source write")
            v=v[n:]
        os.fsync(f.fileno())
    if path.read_bytes()!=raw: raise OSError("Source readback differs")
items={}; parsed=[]
for name,text in request["files"].items():
    if Path(name).name!=name: raise ValueError("Flat source required")
    raw=text.encode("utf-8")
    if name.endswith(".py"):
        ast.parse(text,filename=name); compile(text,name,"exec"); parsed.append(name)
    write(source/name,raw)
    items[name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
manifest=(json.dumps({"schema":"hepta.matching-static.source-manifest.v1","files":items},sort_keys=True,indent=2)+"\n").encode()
write(source/"SOURCE_MANIFEST.json",manifest)
items["SOURCE_MANIFEST.json"]={"bytes":len(manifest),"sha256":hashlib.sha256(manifest).hexdigest()}
result={"passed":True,"source":str(source),"source_manifest_sha256":hashlib.sha256(manifest).hexdigest(),"files":items,
"AST_compile_only":parsed,"model_calls":0,"scientific_module_imports":0,"numpy_imported":"numpy" in sys.modules,
"runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"wall_seconds":time.monotonic()-start}
raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
write(root/"STATIC_PREPARATION.json",raw)
print(json.dumps(result,sort_keys=True),flush=True)
