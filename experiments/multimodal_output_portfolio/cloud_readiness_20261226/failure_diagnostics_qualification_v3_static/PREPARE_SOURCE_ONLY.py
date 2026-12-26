import ast, hashlib, json, os, pathlib, stat, sys, time, traceback, zipfile
ROOT = pathlib.Path("/home/qian-qi/work/ndu-cloud-readiness-offline26-29c21622-20261226-v3")
EXPECTED = "03c0e44789470d493c7fe302f9bb62d76337087ca7139f9ef7a747dfb2062786"
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
started = time.monotonic()
def digest(raw): return hashlib.sha256(raw).hexdigest()
def encode(value): return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
def put(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
def saved(path, value): put(path, encode(value))
raw_input = sys.stdin.buffer.read(1048577)
if len(raw_input) > 1048576: raise ValueError("Static input cap exceeded")
packet = json.loads(raw_input)
files = dict(packet["new_files"])
if packet.get("schema") != "cloud-readiness-offline26.static-delivery.v3" or packet.get("source_manifest_sha256") != EXPECTED:
    raise ValueError("Exact source packet required")
OLD=pathlib.Path("/home/qian-qi/work/ndu-cloud-readiness-offline26-29c21622-20261226-v2/source")
OLD_EXPECTED="bc0ae266899e4fc0620577a4d0a5bc9e9b651a2a409eb36218e94393f96f9f27"
if packet.get("retained_source_root")!=str(OLD) or packet.get("retained_source_manifest_sha256")!=OLD_EXPECTED:
    raise ValueError("Exact immutable predecessor root required")
retained=packet["retained_files"]
if type(retained) is not list or len(retained)!=54: raise ValueError("All54 retained source members required")
seen=set()
for row in retained:
    name=row["path"]; rel=pathlib.PurePosixPath(name)
    if name in seen or str(rel)!=name or rel.is_absolute() or any(p in ("",".","..") for p in rel.parts):
        raise ValueError("Retained relative source identity")
    seen.add(name); path=OLD/name; before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_uid!=os.geteuid() or path.resolve()!=path:
        raise ValueError("Owned regular retained source required")
    data=path.read_bytes(); after=path.lstat()
    identity=lambda i:(i.st_dev,i.st_ino,i.st_size,i.st_mtime_ns,i.st_ctime_ns)
    if identity(before)!=identity(after) or len(data)!=row["bytes"] or digest(data)!=row["sha256"]:
        raise ValueError("Predecessor source changed or mismatched")
    if name=="SOURCE_MANIFEST.json" and digest(data)!=OLD_EXPECTED: raise ValueError("Old manifest pin")
    target="prior_v2/"+name
    if target in files: raise ValueError("Duplicate retained source destination")
    files[target]=data.decode("utf-8")
present={p.relative_to(OLD).as_posix() for p in OLD.rglob("*") if p.is_file()}
if present!=seen or any(p.is_symlink() for p in OLD.rglob("*")): raise ValueError("Exact old source directory")
if len(files)>128 or sum(len(t.encode()) for t in files.values())>2097152:
    raise ValueError("Original source caps unchanged")
if digest(files["SOURCE_MANIFEST.json"].encode()) != EXPECTED: raise ValueError("Source manifest digest")
manifest = json.loads(files["SOURCE_MANIFEST.json"])
if manifest.get("schema") != "cloud-readiness-offline26.source.v3": raise ValueError("Source schema")
expected = {row["path"]: row for row in manifest["files"]}
if len(expected) != len(manifest["files"]) or set(files) != set(expected)|{"SOURCE_MANIFEST.json"}:
    raise ValueError("Exact source members required")
for name, text in files.items():
    path = pathlib.PurePosixPath(name)
    if str(path) != name or path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise ValueError("Source path refused")
    if type(text) is not str: raise ValueError("Source text required")
    if name in expected:
        row = expected[name]; data = text.encode()
        if len(data) != row["bytes"] or digest(data) != row["sha256"]: raise ValueError("Source byte mismatch")
if ROOT.exists(): raise FileExistsError("Owned static root already exists")
if ROOT.parent.resolve() != ROOT.parent: raise ValueError("Owned parent cannot be a symlink")
ROOT.mkdir(mode=0o700, parents=False)
put(ROOT/"PACKET.original.json",raw_input)
result={"schema":"cloud-readiness-offline26.static-preparation.v3","passed":False,"source_manifest_sha256":EXPECTED,
        "retained_predecessor_manifest_sha256":OLD_EXPECTED,"retained_predecessor_members":54,
        "ast":[],"new_qualification_cases":0,"provider_calls":0,"credential_reads":0,
        "candidate_modules_imported":0,"production_edits":0,"network_calls":0}
try:
    executable=pathlib.Path(sys.executable).resolve()
    executable_sha=digest(executable.read_bytes())
    if executable_sha!=PYTHON_SHA or sys.version_info[:3]!=(3,14,4): raise ValueError("Python identity mismatch")
    if not(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode): raise ValueError("Isolated stdlib flags")
    result["environment"]={"executable":str(executable),"executable_sha256":executable_sha,"version":sys.version,
                          "isolation":True,"no_site":True,"dont_write_bytecode":True}
    for name,text in files.items(): put(ROOT/"source"/name,text.encode())
    for name,text in files.items():
        if name.endswith(".py"):
            tree=ast.parse(text,filename=name)
            compile(tree,name,"exec",dont_inherit=True)
            result["ast"].append({"path":name,"bytes":len(text.encode()),"sha256":digest(text.encode()),"ast":True,"compile_code_only":True})
    actual={p.relative_to(ROOT/"source").as_posix() for p in (ROOT/"source").rglob("*") if p.is_file()}
    if actual!=set(files): raise ValueError("Static materialized member mismatch")
    for name,text in files.items():
        if (ROOT/"source"/name).read_bytes()!=text.encode(): raise ValueError("Readback mismatch")
    result["source_members"]=len(files)
    result["source_payload_bytes"]=sum(len(text.encode()) for text in files.values())
    result["passed"]=True
except BaseException as exc:
    result["error"]={"type":type(exc).__name__,"traceback":traceback.format_exc()}
    saved(ROOT/"STATIC_ERROR.original.json",result["error"])
    traceback.print_exc()
result["wall_seconds_before_archive"]=time.monotonic()-started
saved(ROOT/"STATIC_RESULT.json",result)
rows=[]
for path in sorted(ROOT.rglob("*")):
    if path.is_symlink(): raise ValueError("Static symlink forbidden")
    if path.is_file():
        data=path.read_bytes()
        rows.append({"path":path.relative_to(ROOT).as_posix(),"bytes":len(data),"sha256":digest(data)})
static_manifest=encode({"schema":"cloud-readiness-offline26.static-original-files.v3","files":rows})
put(ROOT/"STATIC_FILE_MANIFEST.json",static_manifest)
zip_path=ROOT.parent/(ROOT.name+".static.original.zip")
paths=sorted(path for path in ROOT.rglob("*") if path.is_file())
with zipfile.ZipFile(zip_path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as out:
    for path in paths: out.write(path,path.relative_to(ROOT).as_posix())
with zipfile.ZipFile(zip_path) as archive:
    if archive.namelist()!=[path.relative_to(ROOT).as_posix() for path in paths] or archive.testzip() is not None:
        raise ValueError("Static archive identity/CRC mismatch")
    for path in paths:
        raw=archive.read(path.relative_to(ROOT).as_posix())
        if raw!=path.read_bytes(): raise ValueError("Static archive bytes mismatch")
zip_raw=zip_path.read_bytes()
receipt={"schema":"cloud-readiness-offline26.static-receipt.v3","passed":result["passed"],
         "source_manifest_sha256":EXPECTED,"static_result":{"path":str(ROOT/"STATIC_RESULT.json"),
         "bytes":(ROOT/"STATIC_RESULT.json").stat().st_size,"sha256":digest((ROOT/"STATIC_RESULT.json").read_bytes())},
         "archive":{"path":str(zip_path),"bytes":len(zip_raw),"sha256":digest(zip_raw),"members":len(paths),
         "crc_all":True,"bytes_all":True},"static_file_manifest_sha256":digest(static_manifest),
         "wall_seconds":time.monotonic()-started,"qualification_cases_executed":0,"cloud_calls":0}
saved(ROOT/"STATIC_RECEIPT.json",receipt)
print(json.dumps(receipt,sort_keys=True))
raise SystemExit(0 if result["passed"] else 1)
