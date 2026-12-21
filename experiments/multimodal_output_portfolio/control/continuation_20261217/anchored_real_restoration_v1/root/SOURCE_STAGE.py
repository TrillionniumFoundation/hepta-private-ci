"""ROOT inert, exclusive copy of frozen inputs; no module/scientific execution."""
import hashlib, json, os, resource, signal, stat, sys, time, traceback
from pathlib import Path
START_WALL, START_CPU = time.monotonic(), time.process_time()
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-anchored-feedback-v1")
ENVELOPE_SHA = "7a6de9272d5539503a90a6e870af3154ff0bc62205af62f886f2a7bcb851a32e"
created, directories, root_created = [], set(), False
def need(ok, label):
    if not ok:
        raise ValueError(label)
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()}
def clock():
    need(time.monotonic()-START_WALL < 30 and time.process_time()-START_CPU < 20, "bounded inert stage")
def alarm(signum, frame):
    raise TimeoutError("bounded inert stage alarm")
def regular_read(path, expected):
    clock()
    need(path.is_absolute() and path.resolve(strict=True)==path, "canonical existing input")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as stream:
        before=os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1, "ordinary singly linked input")
        need(before.st_size==expected["bytes"] and before.st_size <= 8*1024*1024,"frozen input length")
        raw=stream.read(expected["bytes"]+1)
        after=os.fstat(stream.fileno())
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"unchanged input during read")
    got=pin(raw)
    need(all(got[k]==v for k,v in expected.items()),"complete bytes match supplied pin")
    return raw,got
def write_new(path,raw):
    clock()
    need(path.parent.is_dir() and path.parent.resolve()==path.parent, "canonical new parent")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    back,got=regular_read(path,pin(raw))
    need(back==raw,"complete exact postimage")
    return got
def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
try:
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(20,21))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
    signal.signal(signal.SIGALRM,alarm);signal.alarm(30)
    raw=sys.stdin.buffer.read(1048577)
    need(len(raw)<=1048576 and hashlib.sha256(raw).hexdigest()==ENVELOPE_SHA,"complete frozen stage envelope")
    data=json.loads(raw)
    need(data["schema"]=="ROOT-anchored-real-inert-stage.v1" and data["root"]==str(TASK),"fixed unique task")
    need(data["module_execution"] is False and data["science_execution"] is False,"inert copy only")
    need(data["file_count"]==len(data["files"])==43 and data["total_bytes"]==20388055,
         "complete frozen file cohort")
    need(sum(row["pin"]["bytes"] for row in data["files"])==data["total_bytes"],"complete byte budget")
    names=set()
    for row in data["files"]:
        clock()
        rel=Path(row["name"])
        need(not rel.is_absolute() and ".." not in rel.parts and "." not in rel.parts
             and str(rel)==row["name"] and row["name"] not in names,"unique relative path")
        need(rel.parts[0] in ("source","inputs") or row["name"] in ("INPUT.json","PROCESS.json"),"fixed input location")
        names.add(row["name"])
        if row["kind"]=="copy":
            origin=Path(row["origin_path"])
            need(str(origin).startswith("/home/qian-qi/HeptaRuntimeTasks/") and not str(origin).startswith(str(TASK)+"/"),
                 "retained independent source path")
            regular_read(origin,row["pin"])
        else:
            need(row["kind"]=="text","fixed text or copy mode")
            body=row["text"].encode("utf-8")
            got=pin(body)
            need(got["bytes"]<=131072 and all(got[k]==v for k,v in row["pin"].items()),"full supplied text")
    need(TASK.parent.is_dir() and TASK.parent.resolve()==TASK.parent,"existing canonical task parent")
    TASK.mkdir(mode=0o700,exist_ok=False);root_created=True;directories.add(TASK)
    for row in data["files"]:
        path=TASK/row["name"]
        missing=[];parent=path.parent
        while parent!=TASK and not parent.exists():
            missing.append(parent);parent=parent.parent
        for directory in reversed(missing):
            directory.mkdir(mode=0o700,exist_ok=False);directories.add(directory)
        if row["kind"]=="copy":
            body,_=regular_read(Path(row["origin_path"]),row["pin"])
        else:
            body=row["text"].encode("utf-8")
        got=write_new(path,body)
        created.append({"name":row["name"],"path":str(path),"kind":row["kind"],**got,
                        "complete_readback":True,"nlink":path.stat().st_nlink})
    for directory in sorted(directories,key=lambda p:len(p.parts),reverse=True):
        sync_dir(directory)
    report={"schema":"ROOT-anchored-real-inert-stage-result.v1","normal":True,"root":str(TASK),
            "envelope":pin(raw),"files":created,"staged_files":len(created),
            "staged_bytes":sum(row["bytes"] for row in created),"module_imports":0,"scientific_calls":0,
            "cpu_seconds":time.process_time()-START_CPU,"wall_seconds":time.monotonic()-START_WALL}
    out=(json.dumps(report,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
    result=write_new(TASK/"SOURCE_STAGE_RESULT.json",out);sync_dir(TASK)
    signal.alarm(0)
    print(json.dumps({"normal":True,"record":result,"files":len(created),"bytes":report["staged_bytes"]},sort_keys=True),flush=True)
except Exception as exc:
    signal.alarm(0)
    failure={"schema":"ROOT-anchored-real-inert-stage-failure.v1","normal":False,"error_type":type(exc).__name__,
             "reason":str(exc),"created_files":created,"module_imports":0,"scientific_calls":0,
             "traceback":traceback.format_exc(limit=8),"no_automatic_replay":True}
    if root_created:
        try:
            payload=(json.dumps(failure,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
            fd=os.open(TASK/"SOURCE_STAGE_FAILURE.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"wb") as stream:stream.write(payload);stream.flush();os.fsync(stream.fileno())
            sync_dir(TASK)
        except Exception as other:failure["publication_error"]=str(other)
    print(json.dumps(failure,sort_keys=True,separators=(",",":")),file=sys.stderr,flush=True)
    raise SystemExit(1)
