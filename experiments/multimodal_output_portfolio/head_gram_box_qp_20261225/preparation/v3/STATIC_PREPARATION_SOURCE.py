import ast,difflib,hashlib,json,os,platform,re,sys,time,zipfile
from pathlib import Path
started=time.monotonic();p=json.loads(sys.stdin.read())
root=Path(p["root"]);root.mkdir(parents=True,exist_ok=False)
def record(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def js(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
def write(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(b)
        while view:
            n=os.write(fd,view)
            if type(n) is not int or n<=0:raise OSError("No static write progress")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if path.read_bytes()!=b:raise OSError("Static readback mismatch")
def apply_patch(original,patch):
    result=dict(original);lines=patch.splitlines(keepends=True);at=0;touched=[]
    while at<len(lines):
        if not lines[at].startswith("--- a/"):raise ValueError("Patch old header")
        name=lines[at][6:].rstrip("\n");at+=1
        if lines[at]!="+++ b/"+name+"\n":raise ValueError("Patch new header")
        at+=1;old=original[name].splitlines(keepends=True);cursor=0;new=[]
        while at<len(lines) and not lines[at].startswith("--- a/"):
            m=re.fullmatch(r"@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n",lines[at])
            if not m:raise ValueError("Patch hunk header")
            a,ac,b,bc=map(int,m.groups());at+=1;index=a-1 if ac else a
            if index<cursor:raise ValueError("Overlapping patch hunks")
            new.extend(old[cursor:index]);cursor=index;seen_old=seen_new=0
            while at<len(lines) and not lines[at].startswith(("@@ ","--- a/")):
                mark,line=lines[at][0],lines[at][1:];at+=1
                if mark in (" ","-"):
                    if cursor>=len(old) or old[cursor]!=line:raise ValueError("Patch context differs")
                    cursor+=1;seen_old+=1
                if mark in (" ","+"):new.append(line);seen_new+=1
                if mark not in (" ","-","+"):raise ValueError("Patch operation")
            if (seen_old,seen_new)!=(ac,bc):raise ValueError("Patch hunk count")
        new.extend(old[cursor:]);result[name]="".join(new);touched.append(name)
    return result,touched
write(root/"STATIC_PREPARATION_SOURCE.py",p["builder"].encode())
write(root/"V1_TO_V2.patch",p["patch_v1_v2"].encode())
write(root/"V2_TO_V3.patch",p["patch_v2_v3"].encode())
if record(p["patch_v1_v2"].encode())!=p["patch_v1_v2_record"]:raise ValueError("Original v2 patch differs")
old_root=Path(p["v1_root"])/"source"
for name,text in p["v1"].items():
    if (old_root/name).read_bytes()!=text.encode():raise ValueError("Actual original v1 differs: "+name)
v2,touched2=apply_patch(p["v1"],p["patch_v1_v2"])
if v2!=p["v2"]:raise ValueError("Exact original 28943-byte v2 patch target differs")
v3,touched3=apply_patch(p["v2"],p["patch_v2_v3"])
if v3!=p["v3"]:raise ValueError("Exact v3 patch target differs")
compiled=[]
for name,text in p["v3"].items():
    path=Path(name)
    if path.is_absolute() or ".." in path.parts:raise ValueError("Source path")
    if name.endswith(".py"):
        compile(ast.parse(text,filename=name),name,"exec");compiled.append(name)
    elif name.endswith(".json"):json.loads(text)
    write(root/"source"/path,text.encode())
for rel,expected in p["manifests"].items():
    mb=(root/"source"/rel).read_bytes()
    if record(mb)["sha256"]!=expected:raise ValueError("V3 manifest identity")
    mf=json.loads(mb)
    parent=(root/"source"/rel).parent
    for name,value in mf["files"].items():
        if record((parent/name).read_bytes())!=value:raise ValueError("V3 member identity")
with zipfile.ZipFile(root/"PRESERVED_V2_SOURCE.zip","x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,text in sorted(p["v2"].items()):z.writestr(name,text.encode())
with (root/"PRESERVED_V2_SOURCE.zip").open("rb") as durable:os.fsync(durable.fileno())
with zipfile.ZipFile(root/"PRESERVED_V2_SOURCE.zip") as z:
    if z.testzip() is not None or set(z.namelist())!=set(p["v2"]):raise ValueError("V2 archive")
    for name,text in p["v2"].items():
        if z.read(name)!=text.encode():raise ValueError("V2 archive exact bytes")
science_module_names={Path(name).stem for name in p["v3"] if name.endswith(".py")}
if science_module_names.intersection(sys.modules):raise ValueError("Unexpected science module import")
prep={"status":"STATIC_SOURCE_PREPARATION_ONLY","actual_host_declared":"rog",
      "python":platform.python_version(),"executable":str(Path(sys.executable).resolve()),
      "executable_sha256":record(Path(sys.executable).resolve().read_bytes())["sha256"],
      "ast_compile_without_import":compiled,"source_paths":len(p["v3"]),
      "actual_v1_paths_compared":len(p["v1"]),"v1_to_v2_patch_exact":True,
      "v2_to_v3_patch_exact":True,"v1_to_v2_changed_paths":touched2,"v2_to_v3_changed_paths":touched3,
      "manifests":p["manifests"],"source_execution":0,"solver_calls":0,"model_calls":0,
      "old_data_reads":0,"new_training_updates":0,"fixed_qualification_cases_planned":49,
      "successful_column_solves_planned":103,"reference_faces_planned":213,
      "elapsed_seconds":time.monotonic()-started}
write(root/"STATIC_PREPARATION.json",js(prep))
archive=root/"GRAM_QP_V3_SOURCE.original.zip"
members={str(x.relative_to(root)):record(x.read_bytes()) for x in sorted(root.rglob("*")) if x.is_file()}
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name in sorted(members):z.write(root/name,name)
    z.writestr("ARCHIVE_MANIFEST.json",js({"files":members}))
with archive.open("rb") as durable:os.fsync(durable.fileno())
with zipfile.ZipFile(archive) as z:
    if z.testzip() is not None:raise ValueError("V3 archive CRC")
    for name,r in members.items():
        if record(z.read(name))!=r:raise ValueError("V3 archive SHA")
items=[{"path":name,"mode":"100644","type":"blob","content":text} for name,text in sorted(p["v3"].items())]
base=p["repo_study"]+"/preparation/v3"
for name in ("STATIC_PREPARATION_SOURCE.py","STATIC_PREPARATION.json","V1_TO_V2.patch","V2_TO_V3.patch"):
    items.append({"path":base+"/"+name,"mode":"100644","type":"blob","content":(root/name).read_text()})
groups=[];current=[];amount=0
for item in items:
    size=len(item["content"].encode())
    if current and amount+size>180000:groups.append(current);current=[];amount=0
    current.append(item);amount+=size
if current:groups.append(current)
published=[]
for i,group in enumerate(groups,1):
    path=root/("PUBLICATION_GROUP_%02d.json"%i);write(path,js({"tree_elements":group}))
    published.append({"path":str(path),"items":len(group),**record(path.read_bytes())})
handoff={"root":str(root),"source_manifests":p["manifests"],"source_only":True,
         "science_executions":0,"archive":{"path":str(archive),**record(archive.read_bytes())},
         "preserved_v2":{"path":str(root/"PRESERVED_V2_SOURCE.zip"),**record((root/"PRESERVED_V2_SOURCE.zip").read_bytes())},
         "static_preparation":record((root/"STATIC_PREPARATION.json").read_bytes()),
         "groups":published,"v3_patch":record(p["patch_v2_v3"].encode()),
         "original_v2_patch":record(p["patch_v1_v2"].encode())}
write(root/"FINAL_HANDOFF.json",js(handoff))
print(json.dumps(handoff,sort_keys=True))
