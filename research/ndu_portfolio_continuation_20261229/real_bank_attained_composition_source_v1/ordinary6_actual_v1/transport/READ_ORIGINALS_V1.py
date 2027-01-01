import base64,hashlib,json,os,resource,stat,zipfile
from pathlib import Path,PurePosixPath
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(30,30))
resource.setrlimit(resource.RLIMIT_FSIZE,(48<<20,48<<20))
os.umask(0o077)
ROOT=Path("/tmp/ndu-bank425-originals-received-ca8ebade3ce1-v1")
def identify(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def bounded(p,limit):
    fd=None;first=None;b=bytearray()
    try:
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW);s=os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_size>limit:raise ValueError("FILE_BOUND")
        while len(b)<=limit:
            x=os.read(fd,min(65536,limit+1-len(b)))
            if not x:break
            b.extend(x)
        if len(b)>limit or len(b)!=s.st_size:raise ValueError("FILE_SIZE")
    except BaseException as e:first=(e,e.__traceback__)
    finally:
        if fd is not None:
            try:os.close(fd)
            except BaseException as e:
                if first is None:first=(e,e.__traceback__)
    if first:raise first[0].with_traceback(first[1])
    return bytes(b)
def put(p,b):
    fd=None;first=None
    try:
        fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        v=memoryview(b)
        while v:
            n=os.write(fd,v)
            if n<=0:raise OSError("SHORT_WRITE")
            v=v[n:]
        os.fsync(fd)
    except BaseException as e:first=(e,e.__traceback__)
    finally:
        if fd is not None:
            try:os.close(fd)
            except BaseException as e:
                if first is None:first=(e,e.__traceback__)
    if first:raise first[0].with_traceback(first[1])
def raw(x):return (json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(",",":"))+"\n").encode()
pbytes=bounded(ROOT/"ZIP_BYTE_CARRIER_V1.json",48<<20)
if identify(pbytes)["git_blob"]!="86b6fdb4c9c4ffaf9ac1cb9a9b8183d0ed87f67d":raise ValueError("GIT_CARRIER_PIN")
packet=json.loads(pbytes);data=bytearray()
for row in packet["chunks"]:
    b=base64.b64decode(row["data_base64"],validate=True)
    if row["offset"]!=len(data) or len(b)!=row["bytes"] or hashlib.sha256(b).hexdigest()!=row["sha256"]:raise ValueError("CHUNK")
    data.extend(b)
    if len(data)>32<<20:raise ValueError("ZIP_CAP")
data=bytes(data)
if len(data)!=packet["bytes"] or hashlib.sha256(data).hexdigest()!=packet["sha256"]:raise ValueError("ZIP_PIN")
archive=ROOT/"BANK6_ORDINARY_ORIGINALS_V1.zip";put(archive,data)
z=None;first=None;members={}
try:
    z=zipfile.ZipFile(archive,"r");infos=z.infolist()
    if len(infos)>440 or len({i.filename for i in infos})!=len(infos):raise ValueError("MEMBER_COUNT_OR_DUPLICATES")
    if sum(i.file_size for i in infos)>32<<20:raise ValueError("EXPANDED_CAP")
    for info in infos:
        q=PurePosixPath(info.filename)
        if q.is_absolute() or ".." in q.parts or "\\" in info.filename or any(x in ("",".","..") for x in info.filename.split("/")) or len(info.filename.encode())>384:raise ValueError("MEMBER_PATH")
        if info.is_dir() or stat.S_IFMT(info.external_attr>>16) not in (0,stat.S_IFREG) or info.file_size>2<<20:raise ValueError("MEMBER_TYPE_OR_CAP")
        f=None;error=None;b=bytearray()
        try:
            f=z.open(info)
            while len(b)<=info.file_size:
                x=f.read(min(65536,info.file_size+1-len(b)))
                if not x:break
                b.extend(x)
            if len(b)!=info.file_size:raise ValueError("MEMBER_SIZE")
        except BaseException as e:error=(e,e.__traceback__)
        finally:
            if f is not None:
                try:f.close()
                except BaseException as e:
                    if error is None:error=(e,e.__traceback__)
        if error:raise error[0].with_traceback(error[1])
        members[info.filename]=bytes(b)
except BaseException as e:first=(e,e.__traceback__)
finally:
    if z is not None:
        try:z.close()
        except BaseException as e:
            if first is None:first=(e,e.__traceback__)
if first:raise first[0].with_traceback(first[1])
manifest=json.loads(members["ARCHIVE_MANIFEST.json"]);rows=manifest["originals"]
if len(rows)!=len(members)-1 or len({r["path"] for r in rows})!=len(rows) or {r["path"] for r in rows}!=set(members)-{"ARCHIVE_MANIFEST.json"}:raise ValueError("MANIFEST_SET")
for row in rows:
    v=identify(members[row["path"]])
    if any(v[k]!=row[k] for k in ("bytes","sha256")):raise ValueError("MANIFEST_PIN")
run=json.loads(members["actual/RUN_ORIGINAL.json"])
if identify(members["actual/RUN_ORIGINAL.json"])["git_blob"]!="37cf7baa96a99da75097b914dbec9d4ed8f2bb10":raise ValueError("RUN")
expected={"source/"+r["path"] for r in run["source_files"]}
if expected!={k for k in members if k.startswith("source/")} or len(expected)!=428:raise ValueError("SOURCE_SET")
for row in run["source_files"]:
    v=identify(members["source/"+row["path"]])
    if any(v[k]!=row[k] for k in ("bytes","sha256","git_blob")):raise ValueError("SOURCE_PIN")
before=json.loads(members["actual/SOURCE_BEFORE.json"]);after=json.loads(members["actual/SOURCE_AFTER.json"])
if before!=after or before!=[{k:r[k] for k in ("path","bytes","sha256")} for r in run["source_files"]]:raise ValueError("BEFORE_AFTER")
terminal=json.loads(members["actual/TERMINAL.json"]);supervision=json.loads(members["actual/SUPERVISION.json"])
stderr=members["actual/unittest.stderr.log"].decode()
seen=[x.split(" ",1)[0] for x in stderr.splitlines() if x.startswith("test_") and x.endswith(" ... ok")]
if seen!=run["test_methods"] or len(seen)!=6 or not supervision["passed"] or not supervision["complete_tree_quiescent"] or supervision["scientific_exit_code"]!=0 or not terminal["ordinary_tests_passed"]:raise ValueError("ORIGINAL_TEST_RESULTS")
environ=json.loads(members["actual/ENVIRONMENT_BEFORE.json"])
if environ["affinity"]!=[0] or environ["AS"]!=[17179869184,17179869184] or environ["own_cgroup"]["files"]["memory.max"]!="2147483648":raise ValueError("ACTUAL_RESOURCES")
actual=[{"path":k,**identify(b),"text":b.decode("utf-8")} for k,b in members.items() if k.startswith("actual/") or k=="ARCHIVE_MANIFEST.json"]
all_rows=[{"path":k,**identify(b)} for k,b in members.items()]
report={"schema":"hepta.bank425.readonly-original-archive-readback.v1","passed":True,"source_imports":0,"candidate_calls":0,"test_calls":0,"zip":identify(data),"member_count":len(members),"manifest_originals":len(rows),"source_count":len(expected),"actual_count":len(actual)-1,"expanded_bytes":sum(len(v) for v in members.values()),"all_members_crc_and_sha256":True,"source_before_after_exact":True,"original_methods":seen,"original_supervision":supervision,"actual_environment":environ,"files":all_rows,"actual_packet_path":str(ROOT/"BANK6_ACTUAL_TEXTS_V1.json")}
put(ROOT/"BANK6_ACTUAL_TEXTS_V1.json",raw({"schema":"hepta.bank425.original-actual-texts.v1","files":actual}))
put(ROOT/"BANK6_READBACK_V1.json",raw(report))
print(json.dumps({"passed":True,"archive":str(archive),"zip":identify(data),"members":len(members),"sources":len(expected),"actuals":len(actual)-1,"report":identify(raw(report)),"actual_texts":identify(raw({"schema":"hepta.bank425.original-actual-texts.v1","files":actual})),"scientific_seconds":supervision["scientific_seconds"]},sort_keys=True))
