from pathlib import Path
import os,sys,json,gzip,hashlib,subprocess
from collections import defaultdict
sys.path.insert(0,str(Path('research/audit').resolve()))
from refresh import git,read_objects,MARKER,digest
repo=Path('research/audit/delta.git')
main="67303c23bf170fc0d9193865455efd0d262e9e1b"
files=defaultdict(list)
for rec in git(repo,"ls-tree","-rz",main).rstrip(b"\0").split(b"\0"):
    entry,p=rec.split(b"\t",1);files[entry.split()[2]].append(os.fsdecode(p))
report=dict(main=main,paths=sum(len(v) for v in files.values()),distinct_blobs=len(files),bytes=0,marker_paths=[])
previous={}
with gzip.open("/workspace/scratch/38f92fe9083c/audit/latest/tips.tsv.gz","rb") as f:
    for row in f:
        oid=row[:40]
        if oid in files:previous[oid]=row.split(b"\t")[2].decode()
hashes={}
def visit(oid,kind,raw):
    sha=hashlib.sha256(raw).hexdigest()
    assert kind==b"blob" and previous[oid]==sha
    hashes[oid]=oid+b"\t"+str(len(raw)).encode()+b"\t"+sha.encode()+b"\n"
    report['bytes']+=len(raw)
    if b"\0" not in raw and MARKER.search(raw):report['marker_paths']+=files[oid]
read_objects(repo,files,visit);report['sorted_oid_size_sha256_ledger_sha256']=digest(hashes,files);report['marker_paths'].sort()
Path("research/audit/main_reread.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report),flush=True)
