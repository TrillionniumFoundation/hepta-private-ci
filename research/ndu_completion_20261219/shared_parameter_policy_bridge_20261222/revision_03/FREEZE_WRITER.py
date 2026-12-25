import ast,difflib,hashlib,io,json,os,stat,sys,tarfile,time
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/.cache/ndu-shared-parameter-policy-bridge-282018167c22-v1")
OLD=ROOT/"revision_02"
BASE=ROOT/"revision_03"
PARENT_SHA="48d38f99bd028d2944de95f0aff2153794c4e46866a73824269425c1c4fdd304"
PARENT_ARCHIVE_SHA="6090da3db6c07ae81149f3f1e048c0fa16f9c07c517450e2d4f5156e42ff2506"
UNCHANGED=("SHARED_POLICY_THEOREM_ZH.md","CONTINUOUS_EVENT_LIFT_ZH.md","EXAMPLE_PLAN.json","SOURCE_BINDINGS.json","SOURCE_MAP.md","V1_TO_REVISION_02.patch")
def need(ok,code):
    if not ok:raise ValueError(code)
def check():need(time.monotonic()-START<45,"SOURCE_REVISION_WALL")
def encode(obj):return (json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def read(path):
    check();p=Path(path);st=p.lstat()
    need(p.resolve(strict=True)==p and stat.S_ISREG(st.st_mode) and st.st_nlink==1
         and st.st_size<=1048576,"ORDINARY_SOURCE_FILE")
    with p.open("rb") as stream:raw=stream.read(1048577)
    need(len(raw)==st.st_size and len(raw)<=1048576,"FULL_BOUNDED_FILE")
    return raw
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def put(name,raw):
    check();need(Path(name).name==name and name not in (".",".."),"FLAT_FILE_NAME")
    with (BASE/name).open("xb") as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    need(read(BASE/name)==raw,"FULL_WRITE_READBACK")
raw_input=sys.stdin.buffer.read(1048577);need(len(raw_input)<=1048576,"SOURCE_INPUT_CAP")
payload=json.loads(raw_input)
need(payload["schema"]=="hepta.shared-policy-bridge.tv-revision-input.v1","REVISION_INPUT_SCHEMA")
parent_raw=read(OLD/"SOURCE_MANIFEST.json");parent=json.loads(parent_raw)
need(pin(parent_raw)==dict(bytes=2321,sha256=PARENT_SHA),"ORIGINAL_MANIFEST_IDENTITY")
original={name:read(OLD/name) for name in parent["files"]}
need({name:pin(raw) for name,raw in original.items()}==parent["files"]
     and {p.name for p in OLD.iterdir()}==set(original)|{"SOURCE_MANIFEST.json"},"ALL_ORIGINAL_SOURCE_BYTES")
original["SOURCE_MANIFEST.json"]=parent_raw
parent_archive=read(ROOT/"REVISION_02_SOURCE_FULL.tar.xz")
need(pin(parent_archive)==dict(bytes=23676,sha256=PARENT_ARCHIVE_SHA),"ORIGINAL_ARCHIVE_IDENTITY")
source=payload["files"];source["FREEZE_WRITER.py"]=payload["writer"]
raws={name:content.encode() for name,content in source.items()}
need(sum(map(len,raws.values()))<1048576,"SOURCE_BUNDLE_CAP")
need(all(raws[name]==original[name] for name in UNCHANGED),"SCIENTIFIC_SOURCE_PLAN_AND_BUDGET_UNCHANGED")
old_doc=original["shared_policy_examples.py"].decode()
new_doc=source["shared_policy_examples.py"]
old_a=old_doc.index("def rare_general(q):");old_b=old_doc.index("\ndef two_lifts(q):",old_a)
new_a=new_doc.index("def rare_general(q):");new_b=new_doc.index("\ndef two_lifts(q):",new_a)
need(old_doc!=new_doc and old_doc[:old_a]==new_doc[:new_a] and old_doc[old_b:]==new_doc[new_b:]
     and 'original_law=vec(q,"1","0");changed_law=physical' in new_doc[new_a:new_b]
     and "if weight>0" in new_doc[new_a:new_b],"ONLY_SAME_PAYOFF_POSITIVE_SUPPORT_CASE_REVISION")
raws["R2_TO_REVISION_03.patch"]="".join(difflib.unified_diff(
    old_doc.splitlines(keepends=True),new_doc.splitlines(keepends=True),
    fromfile="revision_02/shared_policy_examples.py",tofile="revision_03/shared_policy_examples.py")).encode()
parsed=[];jsons=[]
for name,raw in raws.items():
    text=raw.decode()
    if name.endswith(".py"):
        tree=ast.parse(text,filename=name)
        need(not any(isinstance(n,ast.ImportFrom) and n.module=="__future__" for n in ast.walk(tree)),"NO_FUTURE_IMPORT")
        parsed.append(name)
    if name.endswith(".json"):json.loads(text);jsons.append(name)
bindings=json.loads(source["SOURCE_BINDINGS.json"])["files"]
need({path:pin(read(path)) for path in bindings}==bindings,"ALL_EXTERNAL_SOURCE_BINDINGS")
raws["STATIC_REVIEW.json"]=encode(dict(schema="hepta.shared-policy-bridge.static-review.v1",
    phase="SOURCE_ONLY",revision="revision_03",AST_parsed=sorted(parsed),JSON_parsed=sorted(jsons),
    unchanged_scientific_source_and_plan=list(UNCHANGED),changed_function_only="rare_general",original_public_files_verified=len(original),
    original_archive_verified=True,external_source_files_verified=len(bindings),
    imported_new_modules=0,executed_examples=0,model_calls=0,LP_solves=0,gradient_or_Hessian_calls=0))
groups=payload["groups"];flat=[name for group in groups for name in group]
need(len(flat)==len(set(flat)) and set(flat)==set(raws)|{"GROUPS.json","SOURCE_MANIFEST.json"},"ALL_PUBLICATION_GROUPS")
lines=[]
for group in groups:
    count=sum(1 if name in ("GROUPS.json","SOURCE_MANIFEST.json") else len(raws[name].decode().splitlines()) for name in group)
    need(count<500,"LESS_THAN_500_LINES");lines.append(count)
raws["GROUPS.json"]=encode(dict(groups=groups,lines=lines,create_only_revision=True))
BASE.mkdir(exist_ok=False)
for name,raw in raws.items():put(name,raw)
manifest=dict(schema="hepta.shared-policy-bridge.source-manifest.v1",phase="SOURCE_ONLY",revision="revision_03",
    files={name:pin(raw) for name,raw in sorted(raws.items())},publication_groups=groups,
    parent_source_manifest=dict(path=str(OLD/"SOURCE_MANIFEST.json"),**pin(parent_raw)),
    parent_source_archive=dict(path=str(ROOT/"REVISION_02_SOURCE_FULL.tar.xz"),**pin(parent_archive)),
    unchanged_scientific_source_and_plan=list(UNCHANGED),changed_function_only="rare_general",finite_examples_executed=0,original_sources_modified=False)
raws["SOURCE_MANIFEST.json"]=encode(manifest);put("SOURCE_MANIFEST.json",raws["SOURCE_MANIFEST.json"])
archive=ROOT/"REVISION_03_SOURCE_FULL.tar.xz"
with tarfile.open(archive,"x:xz",format=tarfile.PAX_FORMAT) as stream:
    for name,raw in sorted(raws.items()):
        info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o644;info.mtime=0
        info.uid=info.gid=0;info.uname=info.gname="";stream.addfile(info,io.BytesIO(raw))
with archive.open("rb") as stream:os.fsync(stream.fileno())
with tarfile.open(archive,"r:xz") as stream:
    members=stream.getmembers()
    need(len(members)==len(raws) and {m.name for m in members}==set(raws),"ALL_ARCHIVE_MEMBERS")
    for member in members:need(member.isfile() and stream.extractfile(member).read()==raws[member.name],"ARCHIVE_FULL_BYTE_READBACK")
need({p.name for p in BASE.iterdir()}==set(raws) and all(read(BASE/name)==raw for name,raw in raws.items())
     and all(read(OLD/name)==raw for name,raw in original.items()) and read(ROOT/"REVISION_02_SOURCE_FULL.tar.xz")==parent_archive
     and {path:pin(read(path)) for path in bindings}==bindings,"FINAL_NEW_AND_ORIGINAL_BYTE_IDENTITIES")
for folder in (BASE,ROOT):
    fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
check()
print(json.dumps(dict(path=str(BASE),files=len(raws),group_lines=lines,source_manifest=pin(raws["SOURCE_MANIFEST.json"]),
    archive=dict(path=str(archive),**pin(read(archive))),original_files_unchanged=len(original),
    original_archive_unchanged=True,other_scientific_source_plan_unchanged=True,changed_case_only="rare_general",AST_only=True,examples_executed=0,
    passed=True,wall_through_checks_seconds=time.monotonic()-START),sort_keys=True),flush=True)
check()
