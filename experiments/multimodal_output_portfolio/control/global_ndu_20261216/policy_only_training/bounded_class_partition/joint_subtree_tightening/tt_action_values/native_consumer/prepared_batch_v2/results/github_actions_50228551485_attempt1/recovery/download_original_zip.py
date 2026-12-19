import hashlib,io,json,os,resource,signal,stat,sys,time,urllib.request,urllib.parse,zipfile
from pathlib import Path
started=time.monotonic()
signal.signal(signal.SIGALRM,lambda *unused: (_ for _ in ()).throw(TimeoutError("archive retrieval deadline")))
signal.alarm(40)
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
url=sys.stdin.read(8192).strip()
u=urllib.parse.urlsplit(url)
if u.scheme!="https" or u.hostname!="sdmntpreastus3.oaiusercontent.com": raise ValueError("download host")
root=Path("/Users/qianqi/HeptaRuntimeTasks/ndu-tt2304-prepared-ci-original-20261218-v1")
if root.exists(): raise FileExistsError(str(root))
root.mkdir(mode=0o700)
with urllib.request.urlopen(url,timeout=15) as response:
    raw=response.read(1386553)
if len(raw)!=1386552 or hashlib.sha256(raw).hexdigest()!="5409fc92d03ecb72eb81579f8637843613dcbf8854ad8851ee262b2e1adbaf24": raise ValueError("original ZIP identity")
archive=root/"TT2304_Prepared_CI_50228551485.zip"
with archive.open("xb") as f: f.write(raw)
def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
inventory={}
selected={}
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    infos=z.infolist()
    if not 1 <= len(infos) <= 256 or sum(i.file_size for i in infos)>8<<20: raise ValueError("original archive envelope")
    for i in infos:
        p=Path(i.filename)
        if i.is_dir() or p.is_absolute() or any(v in (".","..") for v in p.parts) or i.filename in inventory: raise ValueError("archive path")
        data=z.read(i)
        if len(data)!=i.file_size: raise ValueError("entry length")
        inventory[i.filename]=ident(data)
        if p.name in ("outer_receipt.json","native_receipt.json","artifact_inventory.json","artifact_manifest.json","runner_receipt.json","format_receipt.json","preflight_receipt.json","verification.json"):
            selected[i.filename]=json.loads(data)
            dest=root/("selected_"+str(len(selected))+".json")
            with dest.open("xb") as f: f.write(data)
    if z.testzip() is not None: raise ValueError("archive CRC")
report={"schema":"hepta.tt2304.prepared-original-ci-zip-recovery.v1","run_id":50228551485,"artifact_id":17198943305,"zip":ident(raw),"files":inventory,"file_count":len(inventory),"uncompressed_bytes":sum(i["bytes"] for i in inventory.values()),"selected_paths":list(selected),"elapsed_seconds":time.monotonic()-started,"numerical_execution":False}
with (root/"archive_inventory.json").open("x") as f: json.dump(report,f,sort_keys=True,indent=2);f.write("\n")
with (root/"selected_records.json").open("x") as f: json.dump(selected,f,sort_keys=True,indent=2);f.write("\n")
print(json.dumps({"root":str(root),"zip":report["zip"],"file_count":report["file_count"],"uncompressed_bytes":report["uncompressed_bytes"],"selected_paths":report["selected_paths"],"elapsed_seconds":report["elapsed_seconds"]}),flush=True)
