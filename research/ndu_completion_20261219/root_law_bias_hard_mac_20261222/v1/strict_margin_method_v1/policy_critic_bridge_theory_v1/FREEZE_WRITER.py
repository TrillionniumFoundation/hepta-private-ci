import ast, hashlib, io, json, os, stat, sys, tarfile, time
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/.cache/ndu-policy-critic-global-bridge-theory-282018167c22-v1")
BASE=ROOT/"source_v1"

def need(ok,code):
    if not ok:raise ValueError(code)

def checkpoint():
    need(time.monotonic()-START<45,"source_freeze_deadline")

def pin(path):
    checkpoint();path=Path(path);st=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISREG(st.st_mode)
         and st.st_nlink==1 and st.st_size<=1048576,"bounded_ordinary_file")
    with path.open("rb") as stream:raw=stream.read(1048577)
    need(len(raw)==st.st_size and len(raw)<=1048576,"complete_bounded_file")
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()

def put(name,raw):
    checkpoint();need(Path(name).name==name and name not in ("",".",".."),"flat_safe_name")
    with (BASE/name).open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    need((BASE/name).read_bytes()==raw,"full_written_byte_readback")

payload=json.loads(sys.stdin.buffer.read(1048577))
need(payload["schema"]=="hepta.policy-critic-bridge.source-freeze-input.v1","known_freeze_payload")
source=payload["files"];source["FREEZE_WRITER.py"]=payload["writer"]
need(len(source)<30 and all(type(v) is str for v in source.values()),"small_text_bundle")
raws={name:value.encode("utf-8") for name,value in source.items()}
need(sum(map(len,raws.values()))<1048576,"source_byte_cap")
parsed=[];jsons=[]
for name,text in source.items():
    checkpoint()
    if name.endswith(".py"):
        tree=ast.parse(text,filename=name)
        need(not any(isinstance(node,ast.ImportFrom) and node.module=="__future__"
                     for node in ast.walk(tree)),"no_future_import")
        parsed.append(name)
    if name.endswith(".json"):json.loads(text);jsons.append(name)
tree=ast.parse(source["policy_bridge_examples.py"])
names=next(ast.literal_eval(node.value) for node in tree.body if isinstance(node,ast.Assign)
           and any(isinstance(t,ast.Name) and t.id=="CASE_NAMES" for t in node.targets))
plan=json.loads(source["ALGEBRA_PLAN.json"])
need(list(names)==plan["case_names"] and len(names)==plan["case_count"]==11,"literal_frozen_case_plan")
bindings=json.loads(source["SOURCE_BINDINGS.json"])["files"]
before={path:pin(path) for path in bindings}
need(before==bindings,"original_source_bindings_match")
ROOT.mkdir(exist_ok=False);BASE.mkdir()
for name,raw in raws.items():put(name,raw)
after={path:pin(path) for path in bindings}
need(after==before,"original_sources_unchanged")
review=dict(schema="hepta.policy-critic-bridge.static-review.v1",phase="SOURCE_ONLY",
    AST_parsed=sorted(parsed),JSON_parsed=sorted(jsons),case_names_literal_checked=len(names),
    external_source_identity_before=before,external_source_identity_after=after,
    imported_new_modules=0,math_cases_executed=0,new_models=0,new_gradients=0,
    new_Hessians=0,new_LPs=0,new_endpoints=0,Native_or_old_tests_run=0)
raws["STATIC_REVIEW.json"]=encoded(review);put("STATIC_REVIEW.json",raws["STATIC_REVIEW.json"])
groups=payload["groups"];all_names=set(raws)|{"GROUPS.json","SOURCE_MANIFEST.json"}
flat=[name for group in groups for name in group]
need(len(flat)==len(set(flat)) and set(flat)==all_names,"complete_publication_groups")
group_lines=[]
for group in groups:
    count=sum(1 if name in ("GROUPS.json","SOURCE_MANIFEST.json") else
              len(raws[name].decode("utf-8").splitlines()) for name in group)
    need(count<500,"less_than_500_changed_lines_per_group");group_lines.append(count)
raws["GROUPS.json"]=encoded(dict(schema="hepta.policy-critic-bridge.groups.v1",
    groups=groups,lines=group_lines,all_new_files=True))
put("GROUPS.json",raws["GROUPS.json"])
manifest=dict(schema="hepta.policy-critic-bridge.source-manifest.v1",
    phase="SOURCE_ONLY",files={name:pin(BASE/name) for name in sorted(raws)},
    groups=groups,new_math_runs=0,new_models=0)
raws["SOURCE_MANIFEST.json"]=encoded(manifest);put("SOURCE_MANIFEST.json",raws["SOURCE_MANIFEST.json"])
archive=ROOT/"SOURCE_FULL.tar.xz"
with tarfile.open(archive,"w:xz",format=tarfile.PAX_FORMAT) as stream:
    for name,raw in sorted(raws.items()):
        checkpoint();info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o644
        info.mtime=0;info.uid=info.gid=0;info.uname=info.gname=""
        stream.addfile(info,io.BytesIO(raw))
with archive.open("rb") as stream:os.fsync(stream.fileno())
with tarfile.open(archive,"r:xz") as stream:
    members=stream.getmembers()
    need(len(members)==len(raws) and {m.name for m in members}==set(raws),"complete_archive_members")
    for member in members:
        checkpoint();need(member.isfile() and stream.extractfile(member).read()==raws[member.name],
                          "archive_member_full_byte_readback")
need({p.name for p in BASE.iterdir()}==set(raws)
     and all((BASE/name).read_bytes()==raw for name,raw in raws.items())
     and {path:pin(path) for path in bindings}==before,"final_source_original_readback")
for directory in (BASE,ROOT):
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
checkpoint()
print(json.dumps(dict(schema="hepta.policy-critic-bridge.source-freeze-result.v1",
    passed=True,path=str(BASE),files=len(raws),total_source_bytes=sum(map(len,raws.values())),
    manifest=pin(BASE/"SOURCE_MANIFEST.json"),archive=dict(path=str(archive),**pin(archive)),
    group_lines=group_lines,AST_only=True,math_runs=0,models=0,
    wall_through_checks_seconds=time.monotonic()-START),sort_keys=True),flush=True)
checkpoint()
