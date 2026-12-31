import hashlib,io,json,os,stat,zipfile
from pathlib import Path
root=Path("/home/qian-qi/ndu-r383-strict-h-v2-282018-v1")
names=["ROOT_RUN.py","SOURCE_PACKET.json"]+["source/"+n for n in ["dyadic_interval.py","strict_h.py","saved_law_adapter.py","fraction_reference.py","QUALIFY_STRICT_H.py","QUALIFY_V2.py","V2_SOURCE_FREEZE.json","SOURCE_FREEZE.json"]]+["output/"+n for n in ["REQUEST.json","BEFORE.json","AFTER.json","RESULT.json","STDOUT.original.json","STDERR.original.txt"]]
def read(name):
    p=root/name
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        s=os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or not 0<=s.st_size<=4*1024*1024: raise ValueError("bounded regular original required")
        b=f.read(4*1024*1024+1)
        t=os.fstat(f.fileno())
        fields=lambda v:(v.st_dev,v.st_ino,v.st_size,v.st_mtime_ns,v.st_ctime_ns)
        if fields(s)!=fields(t) or len(b)!=s.st_size: raise ValueError("original changed")
    return b
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
data={n:read(n) for n in names}
if pin(data["ROOT_RUN.py"])!={"bytes":8272,"sha256":"23277a5d4d45fa69c118ecf17bdf14ad1c9408019e8652add01c613daf2317ec"}:raise ValueError("owner pin")
if pin(data["SOURCE_PACKET.json"])!={"bytes":51459,"sha256":"1374420e0ba4f895a005bfa90b0d035e6cf6fe2efff0e42c4419fa5793e546bb"}:raise ValueError("packet pin")
if pin(data["output/STDOUT.original.json"])!={"bytes":1359954,"sha256":"55604365706eb76ab3a061438034fc1487a098738f0a59fa709f5d3bb4325e02"}:raise ValueError("actual report pin")
before=json.loads(data["output/BEFORE.json"]);after=json.loads(data["output/AFTER.json"])
if before!=after:raise ValueError("source before after mismatch")
for n,p in before.items():
    if pin(data["source/"+n])!=p:raise ValueError("complete actual source mismatch")
result=json.loads(data["output/RESULT.json"])
if result["status"]!="PASS" or result["cases_completed"]!=60 or result["returncode"]!=0 or result["timed_out"]:raise ValueError("actual terminal result")
if result["stdout"]!=pin(data["output/STDOUT.original.json"]) or result["stderr"]!=pin(data["output/STDERR.original.txt"]):raise ValueError("exact dual stream binding")
manifest={"schema":"strict-h-v2-complete-actual-originals-v1","files":{n:pin(b) for n,b in data.items()},"scientific_runs_in_packer":0}
data["PACK_MANIFEST.json"]=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
buf=io.BytesIO()
with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for n,b in data.items():
        info=zipfile.ZipInfo(n,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16;z.writestr(info,b)
archive=buf.getvalue()
if len(archive)>4*1024*1024:raise ValueError("archive cap")
for n in names:
    if read(n)!=data[n]:raise ValueError("source changed after packaging")
out=root/"COMPLETE_ACTUAL.zip"
with open(out,"xb") as f:f.write(archive);f.flush();os.fsync(f.fileno())
if read("COMPLETE_ACTUAL.zip")!=archive:raise ValueError("archive full readback")
print(json.dumps({"schema":"strict-h-v2-pack-result-v1","path":str(out),"archive":pin(archive),"members":len(data),"source_and_outputs_unchanged":True,"scientific_runs":0},sort_keys=True))
