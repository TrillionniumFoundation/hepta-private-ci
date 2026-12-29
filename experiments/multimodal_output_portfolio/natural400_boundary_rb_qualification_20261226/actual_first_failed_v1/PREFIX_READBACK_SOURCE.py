import collections,hashlib,json,os,sys,time,zipfile
from pathlib import Path
root=Path(sys.argv[1]);archive=Path(str(root)+".original.zip");out=Path(sys.argv[2]);started=time.monotonic()
raw=archive.read_bytes()
if len(raw)!=117434 or hashlib.sha256(raw).hexdigest()!="f8f6eb06f45749c765527f7d2e3acea318ef738b86155723e126f81df8aeb202": raise ValueError("original archive identity")
mraw=(root/"FILE_MANIFEST.json").read_bytes()
if hashlib.sha256(mraw).hexdigest()!="81a261ab451f24b202b2c2f2a0feaf602926d129b22345fe5300b2506c186b1a": raise ValueError("manifest identity")
mf=json.loads(mraw);members=mf["files"]
with zipfile.ZipFile(archive) as z:
    if set(z.namelist())!=set(members)|{"FILE_MANIFEST.json"} or z.testzip() is not None: raise ValueError("archive closure/CRC")
    for name,expected in members.items():
        body=z.read(name)
        if {"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}!=expected or body!=(root/name).read_bytes(): raise ValueError("original member differs")
journal=(root/"science/journal.jsonl").read_bytes();events=[];tail=b""
for line in journal.splitlines(keepends=True):
    if not line.endswith(b"\n"):tail+=line;break
    item=json.loads(line)
    if item["index"]!=len(events):raise ValueError("journal sequence")
    events.append(item)
kinds=collections.Counter(x["kind"] for x in events)
math=collections.Counter((x["kind"],x["case"]) for x in events if x["kind"].startswith("math_"))
passed=[x["case"] for x in events if x["kind"]=="CHECK_BEFORE_ASSERT" and x.get("record",{}).get("passed") and x["case"] in [f"P{i:02d}" for i in range(1,11)]+[f"R{i:02d}" for i in range(1,9)]+["G01","G02","G03"]]
call_rows=[]
for name in sorted(members):
    if name.startswith("science/calls/") and name.endswith("_REQUEST.json"):
        q=json.loads((root/name).read_bytes());base=name[:-13]
        call_rows.append({"request":name,"label":q["label"],"kind":q["kind"],"return_present":base+"_RETURN.json" in members,"error_present":base+"_ERROR.json" in members})
result={"schema":"hepta.rb21.failed-prefix.readback.v1","original_archive":{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},"manifest":{"bytes":len(mraw),"sha256":hashlib.sha256(mraw).hexdigest()},"archive_members":len(members)+1,"all_member_bytes_sha_crc_and_original_files_match":True,"journal_events":len(events),"journal_complete_lines":not bool(tail),"partial_tail_bytes":len(tail),"event_kind_counts":dict(kinds),"named_math_counts":[{"kind":k[0],"name":k[1],"count":v} for k,v in sorted(math.items())],"completed_case_checks":passed,"last_events":[{k:x[k] for k in ("index","kind","case","mode","phase") if k in x} for x in events[-12:]],"calls":call_rows,"science_result_present":"science/RESULT.json" in members,"science_process_present":"science/PROCESS.json" in members,"new_candidate_imports":0,"new_math_science_calls":0,"new_models":0,"readback_wall_seconds":time.monotonic()-started}
out.mkdir(exist_ok=False);data=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode();fd=os.open(out/"RESULT.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
try:
    at=0
    while at<len(data):
        n=os.write(fd,data[at:])
        if n<=0:raise OSError("short result write")
        at+=n
    os.fsync(fd)
finally:os.close(fd)
print(json.dumps(result,sort_keys=True),flush=True)
