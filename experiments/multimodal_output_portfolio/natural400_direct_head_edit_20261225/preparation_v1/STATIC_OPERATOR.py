import ast,hashlib,json,os,sys,time,traceback,zipfile
from pathlib import Path
raw=sys.stdin.buffer.read()
packet=json.loads(raw)
root=Path(packet["work_root"])
if root.exists():raise SystemExit("Fresh static materialization root required")
root.mkdir(mode=0o700)
source=root/"source";source.mkdir()
entered=time.monotonic()
errors=[]
def sha(data):return hashlib.sha256(data).hexdigest()
def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        at=0
        while at<len(data):
            n=os.write(fd,memoryview(data)[at:])
            if type(n)is not int or not 0<n<=len(data)-at:raise OSError("short write")
            at+=n
        os.fsync(fd)
    finally:os.close(fd)
    if path.read_bytes()!=data:raise OSError("write readback differs")
def save(path,value):write(path,(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode())
write(root/"SOURCE_PACKET.json",raw)
all_files=dict(packet["science_files"])
all_files.update({"execution/"+n:s for n,s in packet["executor_files"].items()})
for name,text in sorted(all_files.items()):
    rel=Path(name)
    if rel.is_absolute() or ".." in rel.parts or rel.as_posix()!=name:raise ValueError("unsafe name")
    write(source/rel,text.encode("utf-8"))
for base,key,expected in ((source,"SOURCE_MANIFEST.json",packet["source_manifest_sha256"]),
                         (source/"execution","EXECUTOR_MANIFEST.json",packet["executor_manifest_sha256"])):
    actual=(base/key).read_bytes()
    if sha(actual)!=expected:raise ValueError("manifest identity")
    for name,item in json.loads(actual)["files"].items():
        data=(base/name).read_bytes()
        if len(data)!=item["bytes"] or sha(data)!=item["sha256"]:raise ValueError("member identity")
syntax=[]
for name,text in sorted(all_files.items()):
    if name.endswith(".py"):
        row={"path":name,"bytes":len(text.encode()),"sha256":sha(text.encode()),
             "lines":len(text.splitlines()),"ast":False,"compile_without_execution":False}
        try:
            parsed=ast.parse(text,filename=name)
            row["ast"]=True
            compile(parsed,name,"exec")
            row["compile_without_execution"]=True
        except BaseException as error:
            row["error"]=repr(error);errors.append({"path":name,"error":repr(error),"traceback":traceback.format_exc()})
        syntax.append(row)
    elif name.endswith(".json"):
        json.loads(text)
receipt={"schema":"hepta.direct-head.static-preparation.v1","source_only":True,
 "candidate_imports":0,"qualification":0,"solver":0,"head":0,"codec":0,"data_reads":0,
 "source_manifest_sha256":packet["source_manifest_sha256"],
 "executor_manifest_sha256":packet["executor_manifest_sha256"],
 "source_packet":{"bytes":len(raw),"sha256":sha(raw)},"source_members":len(all_files),
 "python_ast_compile":syntax,"errors":errors,"status":"STATIC_PASSED" if not errors else "STATIC_FAILED",
 "python":sys.version,"executable":sys.executable,"runtime_job":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
 "wall_seconds":time.monotonic()-entered}
save(root/"STATIC_PREPARATION.json",receipt)
archive=root/"direct_head_source_static.original.zip"
with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED) as z:
    for path in sorted(source.rglob("*")):
        if path.is_file():z.write(path,"source/"+path.relative_to(source).as_posix())
    z.write(root/"SOURCE_PACKET.json","SOURCE_PACKET.json")
    z.write(root/"STATIC_PREPARATION.json","STATIC_PREPARATION.json")
with archive.open("rb") as inp:os.fsync(inp.fileno())
with zipfile.ZipFile(archive) as z:
    if z.testzip() is not None:raise ValueError("source archive CRC")
summary={"status":receipt["status"],"source_root":str(source),"python_files":len(syntax),
 "source_members":len(all_files),"source_manifest_sha256":packet["source_manifest_sha256"],
 "executor_manifest_sha256":packet["executor_manifest_sha256"],"errors":errors,
 "receipt":{"path":str(root/"STATIC_PREPARATION.json"),"bytes":(root/"STATIC_PREPARATION.json").stat().st_size,
 "sha256":sha((root/"STATIC_PREPARATION.json").read_bytes())},
 "archive":{"path":str(archive),"bytes":archive.stat().st_size,"sha256":sha(archive.read_bytes())}}
save(root/"STATIC_HANDOFF.json",summary)
print(json.dumps(summary,sort_keys=True))
raise SystemExit(1 if errors else 0)
