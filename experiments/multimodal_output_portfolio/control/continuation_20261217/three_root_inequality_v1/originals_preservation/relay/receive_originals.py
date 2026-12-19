"""Data-only bounded relay of an existing archive tail and 33 diagnostic originals."""
import base64, hashlib, io, json, os, resource, signal, stat, sys, time, zipfile
from pathlib import Path
BASE=Path("/home/qian-qi/HeptaRuntimeTasks")
OUT=BASE/"ndu-output-reception-relay-20261218-v1/run_01"
START=time.monotonic()
OBS,SAVED={},{}
def need(ok,msg):
    if not ok: raise ValueError(msg)
def clock(final=False):
    if time.monotonic()>=START+(58 if final else 50): raise TimeoutError("relay deadline")
def sha(x): return hashlib.sha256(x).hexdigest()
def ver(s): return ":".join(str(x) for x in (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns))
def read(path,size,digest,version):
    clock();p=Path(path);s=p.lstat()
    need(p.resolve(strict=True)==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==size and size<=8388608,"fixed source shape")
    need(ver(s)==version,"source version")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        need(ver(os.fstat(f.fileno()))==version,"source open identity")
        data=f.read(size+1)
        need(ver(os.fstat(f.fileno()))==version==ver(p.lstat()),"stable source")
    need(len(data)==size and sha(data)==digest,"complete source SHA")
    OBS[str(p)]=(size,digest,version)
    return data
def write(name,data,final=False):
    clock(final)
    need("/" not in name and name not in SAVED and len(data)<=65536 and len(SAVED)<272,"flat bounded output")
    need(sum(SAVED.values())+len(data)<=20971520,"aggregate output cap")
    SAVED[name]=len(data)
    p=OUT/name;fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:
        need(f.write(data)==len(data),"whole write");f.flush();os.fsync(f.fileno())
    s=p.lstat();fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        got=f.read(len(data)+1);need(ver(s)==ver(os.fstat(f.fileno()))==ver(p.lstat()),"output readback identity")
    need(got==data,"complete output readback")
    return {"bytes":len(data),"sha256":sha(data),"version":ver(s)}
def relay(label,data,offset=0):
    result=[]
    for at in range(0,len(data),46080):
        clock();piece=data[at:at+46080];name=label+"_"+str(at//46080).zfill(3)+".txt"
        pin=write(name,base64.b64encode(piece))
        result.append([name,offset+at,len(piece),sha(piece),pin["sha256"]])
    return result
def alarm(*_): raise TimeoutError("relay alarm")
result={"schema":"hepta.ndu.data-reception-relay.v1","complete":False,"scientific_execution":False,"original_files_modified":False}
created=False
try:
    for kind,soft,hard in ((resource.RLIMIT_CPU,50,51),(resource.RLIMIT_FSIZE,65536,65536)):
        old=resource.getrlimit(kind);nh=hard if old[1]==resource.RLIM_INFINITY else min(hard,old[1]);ns=min(soft if old[0]==resource.RLIM_INFINITY else min(soft,old[0]),nh)
        resource.setrlimit(kind,(ns,nh))
    signal.signal(signal.SIGALRM,alarm);signal.alarm(55)
    raw=sys.stdin.buffer.read(65537);need(len(raw)<=65536 and sha(raw)==sys.argv[1],"frozen stdin")
    plan=json.loads(raw);need(set(plan)=={"archive","tail_offset","diagnostic_root","diagnostic_result"},"fixed source roles")
    need(plan["archive"]["path"]==str(BASE/"ndu-three-root-inequality-originals-490-20261218-v1/output_01/originals.zip") and plan["diagnostic_root"]==str(BASE/"ndu-three-root-linear-diagnostic-20261218-v1/run_01") and plan["tail_offset"]==4128705,"two fixed source paths")
    need(BASE.resolve(strict=True)==BASE and OUT.resolve()==OUT,"canonical fresh output")
    OUT.parent.mkdir(exist_ok=True);OUT.mkdir(exist_ok=False);created=True
    a=plan["archive"];data=read(a["path"],a["size"],a["sha256"],a["version"])
    result["archive"]=a;result["tail_offset"]=plan["tail_offset"];result["archive_tail"]=relay("archive_tail",data[plan["tail_offset"]:],plan["tail_offset"]);del data
    root=Path(plan["diagnostic_root"]);pin=plan["diagnostic_result"]
    original=read(root/"RESULT.json",pin["bytes"],pin["sha256"],pin["version"]);meta=json.loads(original)
    need(meta["complete"] is True and meta["complete_output_files_with_result"]==33 and len(meta["completed_files"])==32,"complete diagnostic set")
    payloads={"RESULT.json":original}
    for name,pin in sorted(meta["completed_files"].items()):
        need("/" not in name and name not in ("",".","..","RESULT.json"),"flat diagnostic name")
        s=pin["version"];v=":".join(str(x) for x in s[:5])
        payloads[name]=read(root/name,pin["bytes"],pin["sha256"],v)
    need(len(payloads)==33 and sum(map(len,payloads.values()))==7134994,"exact diagnostic total")
    output=io.BytesIO()
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in sorted(payloads.items()):
            clock();info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    data=output.getvalue();need(len(data)<=8388608,"diagnostic ZIP bound")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        need(z.namelist()==sorted(payloads) and z.testzip() is None,"ZIP set and CRC")
        for name in sorted(payloads): clock();need(z.read(name)==payloads[name],"ZIP full restore")
    result["diagnostic_zip"]={"bytes":len(data),"sha256":sha(data),"members":33,"expanded_bytes":7134994,"parts":relay("geometry_zip",data)}
    for path,pin in list(OBS.items()): read(path,*pin)
    result.update(complete=True,all_sources_postchecked=True,source_count=len(OBS),input_plan_sha256=sha(raw))
except BaseException as e:
    result["error"]={"type":type(e).__name__,"message":str(e)[:1000]}
finally:
    signal.setitimer(signal.ITIMER_REAL,max(.001,START+58-time.monotonic()))
    try:
        r=resource.getrusage(resource.RUSAGE_SELF)
        result["usage_before_publication"]={"wall_seconds":time.monotonic()-START,"cpu_seconds":r.ru_utime+r.ru_stime,"maxrss_bytes":r.ru_maxrss*1024}
        result["output_bytes_before_result"]=sum(SAVED.values());result["partial_files"]=SAVED if not result["complete"] else None
        pin=None
        if created: pin=write("RELAY_RESULT.json",(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode(),True)
        print(json.dumps({"complete":result["complete"],"output":str(OUT),"result":pin,"error":result.get("error")},separators=(",",":")),flush=True)
    finally: signal.setitimer(signal.ITIMER_REAL,0)
raise SystemExit(0 if result["complete"] else 2)
