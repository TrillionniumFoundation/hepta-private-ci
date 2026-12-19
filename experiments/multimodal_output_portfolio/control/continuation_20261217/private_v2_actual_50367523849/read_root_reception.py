import binascii,hashlib,io,json,pathlib,zipfile
root=pathlib.Path("/tmp/hepta-ndu-root-20261218-recovered")
d=json.loads((root/"private_v2_packet.json").read_text()); delivery=json.loads(d["delivery_original"]); checks=[]
def ck(label,ok):
    checks.append({"label":label,"passed":bool(ok)})
    if not ok: raise ValueError(label)
def git(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
files={f["path"]:f["content"].encode() for f in d["files"]}
for f in d["files"]:
    b=files[f["path"]]
    ck(f["path"]+" bytes",len(b)==f["bytes"])
    ck(f["path"]+" sha256",hashlib.sha256(b).hexdigest()==f["sha256"])
    ck(f["path"]+" git",git(b)==f["git_blob"])
b=(pathlib.Path(delivery["local_directory"])/"original_artifact.zip").read_bytes()
f=next(x for x in delivery["files"] if x["path"]=="original_artifact.zip")
ck("whole original zip bytes",len(b)==f["bytes"]==880)
ck("whole original zip sha256",hashlib.sha256(b).hexdigest()==f["sha256"]=="fff07eda2dcb9f03980ceab149482be5cbe4c88045f5ad25affaf322b89be19d")
ck("whole original zip git",git(b)==f["git_blob"]=="162536d943c1968b8f60964f502ac2bdc892ddce")
z=zipfile.ZipFile(io.BytesIO(b));ck("exact three members",set(z.namelist())=={"workflow_context.json","workflow_steps.json","workflow_metadata.sha256"} and len(z.namelist())==3)
for i in z.infolist():
    raw=z.read(i)
    ck(i.filename+" exact supplied original",raw==files["originals/"+i.filename])
    ck(i.filename+" CRC",binascii.crc32(raw)==i.CRC)
for line in files["originals/workflow_metadata.sha256"].decode().splitlines():
    sha,path=line.split(maxsplit=1);name=pathlib.PurePosixPath(path).name
    ck("manifest "+name,hashlib.sha256(files["originals/"+name]).hexdigest()==sha)
context=json.loads(files["originals/workflow_context.json"]);steps=json.loads(files["originals/workflow_steps.json"])
ck("original attempt1 context",context["sha"]=="b8ed08e6391c7ab893523d3fba9639a4af8be088" and context["run_id"]=="50367523849" and context["run_attempt"]=="1")
ck("engineering checkout failed",steps["engineering"]["outcome"]=="failure")
for name in ("source","python","tools","rust","gate"):
    ck(name+" skipped",steps[name]["outcome"]=="skipped")
log=files["workflow_job.log"].decode()
ck("three original action connect failures",log.count("Failed to connect to github.com port 443")==3)
ck("original helper hard attempt1",b'env.get("GITHUB_RUN_ATTEMPT") == "1"' in files["frozen_workflow/run_terminal_table_update_ci.py"])
out={"schema":"hepta.private-v2.root-failure-reception.v1","check_count":len(checks),"checks":checks,"normal_attempt":1,"run_id":50367523849,"job_id":155385454837,"candidate_execution":False,"engineering_tests_executed":False,"whole_original_zip_bytes":880,"same_event_rerun_compatible":False}
(root/"private_v2_ROOT_RECEPTION.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps({"passed":True,"checks":len(checks),"original_zip_bytes":880,"attempt":1,"engineering_tests_executed":False}))
