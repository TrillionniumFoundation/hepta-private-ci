import ast,hashlib,json,os,platform,sys,zipfile
from pathlib import Path
p=json.loads(sys.stdin.read())
packet=p["packet"]
root=Path("/home/qian-qi/work/ndu-query-free-ndu-assembly-29c21622-20261225-v1")
os.umask(0o077)
root.mkdir(parents=True,exist_ok=False)
records={}
def put(name,raw):
    target=root/name;target.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n is None or n<=0:raise OSError("No write progress")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if target.read_bytes()!=raw:raise OSError("Static write readback differs")
    records[name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def encoded(x):
    return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
put("SOURCE_PAYLOAD.json",p["packet_text"].encode())
if json.loads(p["packet_text"])!=packet:raise ValueError("Input text/object mismatch")
put("STATIC_PREPARER.py",p["preparer_source"].encode())
for name,text in packet["science_files"].items():put("source/"+name,text.encode())
for name,text in packet["executor_files"].items():put("source/execution/"+name,text.encode())
for group,mname,expected in ((packet["science_files"],"SOURCE_MANIFEST.json",packet["science_manifest"]),
                              (packet["executor_files"],"EXECUTOR_MANIFEST.json",packet["executor_manifest"])):
    if hashlib.sha256(group[mname].encode()).hexdigest()!=expected:raise ValueError("Manifest hash")
    m=json.loads(group[mname])
    if set(group)!=set(m["files"])|{mname}:raise ValueError("Complete source inventory")
    for name,want in m["files"].items():
        raw=group[name].encode()
        if {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}!=want:raise ValueError("Member hash")
parsed=[]
for name,row in list(records.items()):
    if name.startswith("source/") and name.endswith(".py"):
        text=(root/name).read_text()
        ast.parse(text,filename=name)
        compile(text,name,"exec",dont_inherit=True,optimize=0)
        parsed.append(name)
static={"passed":True,"scope":"create-only bytes, AST and compile only; no candidate import or scientific call",
        "python":platform.python_version(),"executable":sys.executable,
        "source_manifest":packet["science_manifest"],"executor_manifest":packet["executor_manifest"],
        "parsed_python":parsed,"members_before_receipt":dict(records),
        "new_model_calls":0,"new_coefficient_calls":0,"new_oracle_calls":0,"new_qualification_cases":0}
put("STATIC_CHECKS.json",encoded(static))
zip_path=root/"Source_Candidate_v1.zip"
with zipfile.ZipFile(zip_path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name in records:z.write(root/name,name)
with zipfile.ZipFile(zip_path) as z:
    if z.testzip() is not None or set(z.namelist())!=set(records):raise OSError("Archive CRC/members")
    for name,want in records.items():
        raw=z.read(name)
        if {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}!=want:raise OSError("Archive bytes")
raw=zip_path.read_bytes()
handoff={"status":"complete_source_candidate_static_only","root":str(root),
 "source_directory":str(root/"source"),"packet_path":str(root/"SOURCE_PAYLOAD.json"),
 "science_manifest":packet["science_manifest"],"executor_manifest":packet["executor_manifest"],
 "source_members":len(packet["science_files"]),"executor_members":len(packet["executor_files"]),
 "parsed_python_count":len(parsed),"files":records,
 "archive":{"path":str(zip_path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},
 "scientific_execution":0,"qualification_or_diagnostic_not_executed":True}
put("STATIC_HANDOFF.json",encoded(handoff))
print(json.dumps({"status":handoff["status"],"root":str(root),"archive":handoff["archive"],
 "source_manifest":packet["science_manifest"],"executor_manifest":packet["executor_manifest"],
 "parsed_python_count":len(parsed),"handoff":records["STATIC_HANDOFF.json"]},sort_keys=True))
