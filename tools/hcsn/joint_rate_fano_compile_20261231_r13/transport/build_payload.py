"""Build visible-source provider payloads; only compress pinned JSON data."""
import os,sys,resource,time,signal
BEGIN=time.monotonic()
os.sched_setaffinity(0,{0})
resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,128*1024**2))
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.setitimer(signal.ITIMER_REAL,20.0,0.0)
import ast,base64,hashlib,json,zlib
from pathlib import Path
ROOT=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/r13-package-build-20261231-v1")
def check(ok,msg):
    if not ok: raise ValueError(msg)
raw=sys.stdin.buffer.read(1024**2+1)
check(len(raw)<=1024**2,"Bounded build request")
bundle=json.loads(raw)
check(not ROOT.exists(),"Build path already exists; recover original build")
space=os.statvfs(ROOT.parent)
check(space.f_bavail*space.f_frsize>=16*1024**2,"Preparation persistent capacity")
ROOT.mkdir()
sources=bundle["sources"]; template=bundle["runtime_template"]
manifest=json.loads(sources["SOURCE_MANIFEST.json"])
check(hashlib.sha256(sources["SOURCE_MANIFEST.json"].encode()).hexdigest()==
      "77e6cfff1b9dbd987ad147b043f65e0df6f87010802b1f7ad51ff618685e82bc","Fixed manifest")
check(set(sources)=={"compile_saved.py","run_isolated.py","SOURCE_MANIFEST.json"},"Three visible sources")
for name,text in sources.items():
    data=text.encode()
    if name!="SOURCE_MANIFEST.json":
        pin=manifest["source_files"][name]
        check(len(data)==pin["bytes"] and hashlib.sha256(data).hexdigest()==pin["sha256"],"Source pin")
        ast.parse(text,filename=name)
    (ROOT/name).write_bytes(data)
    check((ROOT/name).read_bytes()==data,"Source readback")
data_entries={}
for label,name in (("r11","R11_RESULTS.json"),("newton","PARENT_RESULTS.json")):
    data=bundle["inputs"][label].encode()
    pin=manifest["inputs"][label]
    check(len(data)==pin["bytes"] and hashlib.sha256(data).hexdigest()==pin["sha256"],"Input pin")
    (ROOT/name).write_bytes(data)
    check((ROOT/name).read_bytes()==data,"Input readback")
    data_entries[label]=dict(name=name,bytes=len(data),sha256=pin["sha256"],
        zlib_base64=base64.b64encode(zlib.compress(data,9)).decode())
for marker in ("__CONFIG__","__SOURCES__","__DATA__"):
    check(template.count(marker)==1,"Unique runtime template marker")
roots={k:v for k,v in manifest["resources"]["persistent_roots"].items() if k!="local"}
rows=[]
for provider,root in roots.items():
    config=dict(request_id=manifest["request_id"],provider=provider,persistent_root=root,
        source_commit="64287927072222f7170b9536b81f504ac6761b53",
        manifest_sha256="77e6cfff1b9dbd987ad147b043f65e0df6f87010802b1f7ad51ff618685e82bc")
    payload=template.replace("__CONFIG__",repr(config)).replace("__SOURCES__",repr(sources)).replace("__DATA__",repr(data_entries))
    ast.parse(payload,filename="payload_"+provider+".py")
    raw_payload=payload.encode()
    path=ROOT/("payload_"+provider+".py")
    path.write_bytes(raw_payload); check(path.read_bytes()==raw_payload,"Payload readback")
    rows.append(dict(provider=provider,path=str(path),bytes=len(raw_payload),
                    sha256=hashlib.sha256(raw_payload).hexdigest()))
for name,value in (("build_payload.py",bundle["builder_source"]),("payload_runtime.py.in",template)):
    (ROOT/name).write_text(value)
    check((ROOT/name).read_text()==value,"Builder/template readback")
receipt=dict(schema="hepta.hcsn.r13.payload-build.v1",source_commit="64287927072222f7170b9536b81f504ac6761b53",
    builder_sha256=hashlib.sha256(bundle["builder_source"].encode()).hexdigest(),
    template_sha256=hashlib.sha256(template.encode()).hexdigest(),
    manifest_sha256="77e6cfff1b9dbd987ad147b043f65e0df6f87010802b1f7ad51ff618685e82bc",
    input_bytes=len(raw),free_bytes_before=space.f_bavail*space.f_frsize,
    payloads=rows,seconds=time.monotonic()-BEGIN,compiler_imports=0,compiler_executions=0,
    new_ODE=0,affinity=sorted(os.sched_getaffinity(0)),
    rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
    artifacts=["R13_SAVED_COMPILE_V1.zip","R13_TRANSPORT_RECEIPT.json"])
out=(json.dumps(receipt,indent=2)+"\n").encode()
(ROOT/"PAYLOAD_BUILD.json").write_bytes(out)
check((ROOT/"PAYLOAD_BUILD.json").read_bytes()==out,"Build receipt readback")
print(out.decode(),end="")
