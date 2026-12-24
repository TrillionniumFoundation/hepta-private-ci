import ast,hashlib,io,json,os,stat,sys,tarfile,time
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/.cache/ndu-fixed-policy-critic-reference-282018167c22-v1")
BASE=ROOT/"regression_source_v1"
def need(ok,code):
    if not ok:raise ValueError(code)
def check():need(time.monotonic()-START<45,"SOURCE_FREEZE_WALL")
def encode(value):return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def read(path):
    check();path=Path(path);st=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISREG(st.st_mode) and st.st_nlink==1
         and st.st_size<=1048576,"ORDINARY_BOUNDED_FILE")
    with path.open("rb") as stream:raw=stream.read(1048577)
    need(len(raw)==st.st_size and len(raw)<=1048576,"COMPLETE_BOUNDED_FILE")
    return raw
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def put(name,raw):
    check();need(Path(name).name==name and name not in (".",".."),"FLAT_SOURCE_NAME")
    with (BASE/name).open("xb") as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    need(read(BASE/name)==raw,"WRITTEN_BYTE_READBACK")
payload=json.loads(sys.stdin.buffer.read(1048577))
need(payload["schema"]=="hepta.fixed-policy.regression-freeze-input.v1","FREEZE_SCHEMA")
source=payload["files"];source["FREEZE_WRITER.py"]=payload["writer"]
raws={name:text.encode() for name,text in source.items()}
need(sum(map(len,raws.values()))<1048576,"SMALL_SOURCE_BUNDLE")
parsed=[];jsons=[]
for name,text in source.items():
    if name.endswith(".py"):
        tree=ast.parse(text,filename=name)
        need(not any(isinstance(n,ast.ImportFrom) and n.module=="__future__" for n in ast.walk(tree)),"NO_FUTURE_IMPORT")
        parsed.append(name)
    if name.endswith(".json"):json.loads(text);jsons.append(name)
tree=ast.parse(source["regression_cases.py"])
literal={}
for n in tree.body:
    if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
        name=n.targets[0].id
        if name in ("CASE_NAMES","NEGATIVE_CONTROLS"):literal[name]=list(ast.literal_eval(n.value))
        if name=="CASE_FUNCTIONS":literal[name]=[v.id for v in n.value.elts]
plan=json.loads(source["PLAN.json"])
need(literal["CASE_NAMES"]==plan["case_names"] and len(literal["CASE_FUNCTIONS"])==len(plan["case_names"])==16
     and literal["NEGATIVE_CONTROLS"]==plan["negative_controls"] and len(plan["negative_controls"])==7,
     "COMPLETE_LITERAL_REGRESSION_PLAN")
bindings=json.loads(source["SOURCE_BINDINGS.json"])["files"]
need({path:pin(read(path)) for path in bindings}==bindings,"ALL_ORIGINAL_SOURCE_PINS")
raws["STATIC_REVIEW.json"]=encode(dict(schema="hepta.fixed-policy.regression-static-review.v1",
    phase="SOURCE_ONLY",AST_parsed=sorted(parsed),JSON_parsed=sorted(jsons),
    literal_cases=16,literal_negative_controls=7,imports_of_new_source=0,
    finite_regressions_executed=0,old_11_examples_executed=0,Native_tests=0,model_calls=0))
groups=payload["groups"];all_names=set(raws)|{"GROUPS.json","SOURCE_MANIFEST.json"}
flat=[name for group in groups for name in group]
need(len(flat)==len(set(flat)) and set(flat)==all_names,"COMPLETE_PUBLICATION_GROUPS")
lines=[]
for group in groups:
    count=sum(1 if name in ("GROUPS.json","SOURCE_MANIFEST.json") else len(raws[name].decode().splitlines()) for name in group)
    need(count<500,"LESS_THAN_500_LINES_PER_GROUP");lines.append(count)
raws["GROUPS.json"]=encode(dict(groups=groups,lines=lines,all_new_files=True))
BASE.mkdir(exist_ok=False)
for name,raw in raws.items():put(name,raw)
manifest=dict(schema="hepta.fixed-policy.regression-source-manifest.v1",phase="SOURCE_ONLY",
    files={name:pin(raw) for name,raw in sorted(raws.items())},publication_groups=groups,
    finite_regressions_executed=0,core_manifest_sha256="0ab0484754a1fc8ea128b12cda31e0bb58ddcf5a9fbf0621c551f4b5e7ff53e8")
raws["SOURCE_MANIFEST.json"]=encode(manifest);put("SOURCE_MANIFEST.json",raws["SOURCE_MANIFEST.json"])
archive=ROOT/"REGRESSION_SOURCE_FULL.tar.xz"
with tarfile.open(archive,"w:xz",format=tarfile.PAX_FORMAT) as stream:
    for name,raw in sorted(raws.items()):
        info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o644;info.mtime=0
        info.uid=info.gid=0;info.uname=info.gname="";stream.addfile(info,io.BytesIO(raw))
with archive.open("rb") as stream:os.fsync(stream.fileno())
with tarfile.open(archive,"r:xz") as stream:
    members=stream.getmembers()
    need(len(members)==len(raws) and {m.name for m in members}==set(raws),"COMPLETE_ARCHIVE_MEMBERS")
    for member in members:need(member.isfile() and stream.extractfile(member).read()==raws[member.name],"FULL_ARCHIVE_READBACK")
need({p.name for p in BASE.iterdir()}==set(raws) and all(read(BASE/name)==raw for name,raw in raws.items())
     and {path:pin(read(path)) for path in bindings}==bindings,"FINAL_SOURCE_READBACK")
for folder in (BASE,ROOT):
    fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
check()
print(json.dumps(dict(path=str(BASE),files=len(raws),group_lines=lines,source_manifest=pin(raws["SOURCE_MANIFEST.json"]),
    archive=dict(path=str(archive),**pin(read(archive))),AST_only=True,regressions_executed=0,passed=True,
    wall_through_checks_seconds=time.monotonic()-START),sort_keys=True),flush=True)
check()
