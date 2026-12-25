import ast,hashlib,io,json,os,stat,sys,tarfile,time
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/.cache/ndu-fixed-policy-critic-reference-282018167c22-v1")
BASE=ROOT/"core_source_v1"
def need(ok,code):
    if not ok:raise ValueError(code)
def check():need(time.monotonic()-START<45,"CORE_FREEZE_WALL")
def encode(value):return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def read(path):
    check();path=Path(path);st=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISREG(st.st_mode) and st.st_nlink==1
         and st.st_size<=1048576,"ORDINARY_BOUNDED_FILE")
    with path.open("rb") as stream:raw=stream.read(1048577)
    need(len(raw)==st.st_size and len(raw)<=1048576,"COMPLETE_FILE")
    return raw
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def put(name,raw):
    check();need(Path(name).name==name and name not in (".",".."),"FLAT_NAME")
    with (BASE/name).open("xb") as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    need(read(BASE/name)==raw,"FULL_WRITTEN_READBACK")
payload=json.loads(sys.stdin.buffer.read(1048577))
need(payload["schema"]=="hepta.fixed-policy.core-freeze-input.v1","FREEZE_INPUT_SCHEMA")
source=payload["files"];source["FREEZE_WRITER.py"]=payload["writer"]
raws={name:text.encode() for name,text in source.items()}
need(sum(map(len,raws.values()))<1048576,"SMALL_SOURCE_BUNDLE")
parsed=[];jsons=[]
for name,text in source.items():
    if name.endswith(".py"):
        tree=ast.parse(text,filename=name)
        need(not any(isinstance(n,ast.ImportFrom) and n.module=="__future__" for n in ast.walk(tree)),
             "NO_FUTURE_IMPORT")
        parsed.append(name)
    if name.endswith(".json"):json.loads(text);jsons.append(name)
bindings=json.loads(source["SOURCE_BINDINGS.json"])["files"]
old_bytes={path:read(path) for path in bindings}
need({path:pin(raw) for path,raw in old_bytes.items()}==bindings,"ORIGINAL_SOURCE_PINS")
calls=[]
for path,raw in old_bytes.items():
    tree=ast.parse(raw,filename=path)
    calls.extend(dict(path=path,line=node.lineno,function="evaluate")
        for node in ast.walk(tree) if isinstance(node,ast.Call)
        and isinstance(node.func,ast.Name) and node.func.id=="evaluate")
need(len(calls)==3,"THREE_ORIGINAL_EVALUATE_CALLS")
raws["CALLSITE_AUDIT.json"]=encode(dict(schema="hepta.fixed-policy.original-callsite-audit.v1",
    complete_frozen_python_files_scanned=len(old_bytes),calls=sorted(calls,key=lambda v:(v["path"],v["line"])),
    original_API_is_valid=True,original_API_changed=False,scope="V-star or T-star frozen backups; not fixed-policy critic"))
raws["STATIC_REVIEW.json"]=encode(dict(schema="hepta.fixed-policy.core-static-review.v1",phase="SOURCE_ONLY",
    AST_parsed=sorted(parsed),JSON_parsed=sorted(jsons),source_imports=0,numerical_evaluations=0,
    new_regressions_run=0,Native_tests_run=0,original_sources_unchanged=True))
lines=sum(len(raw.decode().splitlines()) for raw in raws.values())+1
need(lines<500,"CORE_PUBLICATION_LESS_THAN_500_LINES")
ROOT.mkdir(exist_ok=False);BASE.mkdir()
for name,raw in raws.items():put(name,raw)
manifest=dict(schema="hepta.fixed-policy.core-source-manifest.v1",phase="SOURCE_ONLY",
    files={name:pin(raw) for name,raw in sorted(raws.items())},
    publication_groups=[dict(name="fixed_policy_core_v1",files=sorted(raws)+["SOURCE_MANIFEST.json"],lines=lines)],
    numerical_evaluations=0,regression_sources_pending_separate_bundle=True)
raws["SOURCE_MANIFEST.json"]=encode(manifest);put("SOURCE_MANIFEST.json",raws["SOURCE_MANIFEST.json"])
archive=ROOT/"CORE_SOURCE_FULL.tar.xz"
with tarfile.open(archive,"w:xz",format=tarfile.PAX_FORMAT) as stream:
    for name,raw in sorted(raws.items()):
        info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o644;info.mtime=0
        info.uid=info.gid=0;info.uname=info.gname="";stream.addfile(info,io.BytesIO(raw))
with archive.open("rb") as stream:os.fsync(stream.fileno())
with tarfile.open(archive,"r:xz") as stream:
    members=stream.getmembers();need(len(members)==len(raws),"ARCHIVE_COUNT")
    need({m.name for m in members}==set(raws),"ARCHIVE_MEMBERS")
    for member in members:need(member.isfile() and stream.extractfile(member).read()==raws[member.name],"ARCHIVE_READBACK")
need(all(read(BASE/name)==raw for name,raw in raws.items())
     and {path:pin(read(path)) for path in bindings}==bindings,"FINAL_READBACK")
for folder in (BASE,ROOT):
    fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
check()
print(json.dumps(dict(path=str(BASE),files=len(raws),lines=lines,source_manifest=pin(raws["SOURCE_MANIFEST.json"]),
    archive=dict(path=str(archive),**pin(read(archive))),AST_only=True,numerical_evaluations=0,
    passed=True,wall_through_checks_seconds=time.monotonic()-START),sort_keys=True),flush=True)
check()
