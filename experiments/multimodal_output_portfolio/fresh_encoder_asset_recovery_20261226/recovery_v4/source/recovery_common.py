"""Normal, separately authorized asset work; no model or science imports."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import stat
import sys
import time
import traceback
import zipfile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

def raw_json(x):
    return (json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
def parse(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d:raise ValueError("duplicate JSON key")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(path):
    p=Path(path)
    if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)):raise ValueError("canonical nonsymlink path")
    return p
def stable(path,cap):
    p=canonical(path)
    with p.open("rb") as r:
        a=os.fstat(r.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError("bounded regular original")
        data=r.read(cap+1);b=os.fstat(r.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if key(a)!=key(b) or len(data)!=a.st_size:raise ValueError("original changed")
    return data
def full_identity(path,cap):
    p=canonical(path);h=hashlib.sha256();n=0
    with p.open("rb") as r:
        a=os.fstat(r.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size>cap:raise ValueError("bounded regular asset")
        while True:
            b=r.read(1048576)
            if not b:break
            n+=len(b);h.update(b)
        z=os.fstat(r.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if key(a)!=key(z) or n!=a.st_size:raise ValueError("asset changed")
    return {"bytes":n,"sha256":h.hexdigest()}
def write_all(fd,data):
    at=0
    while at<len(data):
        n=os.write(fd,data[at:])
        if n<=0:raise OSError("write made no progress")
        at+=n
def exclusive(path,data):
    p=canonical(path);p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:write_all(fd,data);os.fsync(fd)
    finally:os.close(fd)
    if stable(p,len(data))!=data:raise OSError("complete byte readback failed")
    return {"path":str(p),"bytes":len(data),"sha256":sha(data)}
SAFE_ERROR_MESSAGES=frozenset(["actual Python bytes","actual network bytes only","actual prior HEAD and three response headers","actual root publication/role authority required","actual terminal transient model prefix","aggregate declared wheel expansion exceeds four GiB","all fixed distribution versions","all retained wheels match fixed resolver","approved exact HTTPS endpoint","asset changed","asset complete readback","asset length overflow","bounded HEAD attempts exhausted","bounded event","bounded regular asset","bounded regular original","bounded unique wheel members","bounded window attempts exhausted","canonical nonsymlink path","complete admitted window extent","complete byte readback failed","complete declared lock differs","complete fixed asset identity","complete fixed inherited wheel partition","complete fixed ranged asset identity","complete metadata readback","complete metadata response","complete old package set","complete original control closure","complete original failed controls","complete original failed journal","complete original resolver success","complete original wheel bytes","complete prior controls identity","complete retained wheel copy","complete same-source resolver success","completed role output exceeds fixed capacity","contiguous original retained ranges","control archive CRC","control record cap","copied prefix exact identity","copied venv interpreter identity","create-only asset","declared asset length","dependency command failed","duplicate JSON key","exact actual prior partial bytes","exact bound Content-Range and ETag","exact complete fifteen assets","exact fixed CPU wheel absent","exact fixed PyPI wheel absent","exact root-bound public origin","exact thirteen completed prior metadata returns","exact wheel URL selected from official index","existing wheel differs; no replacement","final model identity","fixed 24+14+pip membership","fixed HEAD attempt cap","fixed Linux glibc metadata profile","fixed actual desktop Python","fixed asset acquisition partition","fixed distribution version","fixed four new and thirteen reused metadata returns","fixed free-space admission","fixed index link bound","fixed metadata byte cap","fixed previous original","fixed public origin only","fixed public range origin","fixed range attempt cap","fixed range request attempt cap","fixed total identity HEAD","fixed transformer implementation","fixed wheel extent/name/hash","fixed work deadline","flat source member","frozen public model identity","full identity response only","full original failure archive membership","incomplete range without EOF","installed full tree capacity","job identity changed","known existing project parent","legacy immutable model prefix","new original asset requires fresh binding; do not duplicate","normal process termination","official fixed metadata origin","old wheel partial changed","one complete fixed resolver lock","one exact original partial wheel","one fresh fixed role output","one fresh range target","one frozen prior source publication","one matching completed original metadata request","one original failed role root","one original normal response","one original resolver output","one prior model partial","one strong bounded ETag","only declared prior failed roles","original changed","original complete metadata length","original complete metadata response","original failed normal terminal","original failure archive bytes","original failure archive identity","original failure archive receipt","original model API","original partial and full fixed model binding","original partial changed during new work","original partial identity changed","partial wheel matches exact resolver member","per-wheel byte admission","pinned exact original","positive fixed full extent","prefix write made no progress","prior actual ETag source","prior binding schema","prior exact descriptor","prior normal terminal identity","prior normal tool error","prior original identity","range made no progress","range returned extent overflow","range write made no progress","ranged asset complete readback","retained complete wheel differs","retained prefix strong ETag changed","retained small asset changed","reused metadata cap","root must independently verify original resolver terminal","safe original archive member","safe prior member","source changed during role","source manifest identity","source member identity","strict original prefix extent","three actual prior range prefixes","timed out","total wheel byte admission","total-wheel capacity","transformer file shape","twenty-one whole wheels and one actual partial","two complete prior ranges","unapproved normal redirect","unchanged root-approved resolver pins","unique complete original metadata","unique complete original wheel","wheel copy made no progress","wheel symlink","wheel traversal","write made no progress"])
SAFE_ERROR_MESSAGES=SAFE_ERROR_MESSAGES|frozenset(["only frozen environment V4 role","thirty-three whole wheels and one actual torch partial","fixed original torch HEAD location","fixed original torch HEAD identity","complete actual retained torch prefix"])
def error_record(exc):
    raw=str(exc)
    known=raw in SAFE_ERROR_MESSAGES
    frames=[]
    for frame in traceback.extract_tb(exc.__traceback__,limit=16):
        frames.append({"file":Path(frame.filename).name,"line":frame.lineno,
                       "function":frame.name})
    code=getattr(exc,"code",None);number=getattr(exc,"errno",None)
    return {"type":type(exc).__module__+"."+type(exc).__qualname__,
        "errno":number if type(number) is int else None,
        "http_status":code if type(code) is int else None,
        "message":raw if known else "[redacted external exception message]",
        "message_redacted":not known,"message_chars":len(raw),
        "message_sha256":sha(raw.encode("utf8","replace")),
        "traceback_locations":frames}
class Guard:
    def __init__(self,args):
        self.args=args;self.root=None;self.journal_fd=None;self.errors=[];self.started=time.monotonic()
        self.job=os.environ.get("HEPTA_RUNTIME_JOB_ID");self.sequence=0
    def setup(self):
        source=canonical(self.args.source);mf=stable(source/"SOURCE_MANIFEST.json",1048576)
        if sha(mf)!=self.args.source_manifest:raise ValueError("source manifest identity")
        originals={"SOURCE_MANIFEST.json":mf}
        for row in parse(mf)["members"]:
            name=row["path"]
            if "/" in name or name in originals or name in ("",".",".."):raise ValueError("flat source member")
            raw=stable(source/name,1048576)
            if len(raw)!=row["bytes"] or sha(raw)!=row["sha256"]:raise ValueError("source member identity")
            originals[name]=raw
        self.source=source;self.plan=parse(originals["PLAN_FIXED.json"]);self.role=self.args.role
        self.limits=self.plan["roles"][self.role];self.deadline=self.started+self.limits["work_seconds"]
        auth_raw=stable(self.args.authorization,65536);self.auth=parse(auth_raw)
        if (self.auth.get("schema")!="hepta.encoder-recovery.authorization.v4"
            or self.auth.get("role")!=self.role or self.auth.get("host")!="desktop"
            or self.auth.get("source_manifest_sha256")!=self.args.source_manifest
            or self.auth.get("execution_authorized") is not True
            or type(self.auth.get("actual_source_commit")) is not str
            or len(self.auth["actual_source_commit"])!=40
            or any(c not in "0123456789abcdef" for c in self.auth["actual_source_commit"])):
            raise ValueError("actual root publication/role authority required")
        base=canonical(self.plan["base_python"])
        if Path(sys.executable).resolve()!=base or platform.python_version()!=self.plan["python"]:
            raise ValueError("fixed actual desktop Python")
        if full_identity(base,67108864)["sha256"]!=self.plan["base_python_sha256"]:
            raise ValueError("actual Python bytes")
        work=canonical(self.plan["workspace"])
        if not work.parent.is_dir():raise ValueError("known existing project parent")
        work.mkdir(mode=0o700,exist_ok=True)
        target=work/(self.role+"_v4")
        if self.auth.get("output")!=str(target) or target.exists():raise ValueError("one fresh fixed role output")
        if shutil.disk_usage(work).free<self.limits["free_bytes"]:raise ValueError("fixed free-space admission")
        target.mkdir(mode=0o700);self.root=target
        for name,raw in originals.items():exclusive(self.root/"source"/name,raw)
        exclusive(self.root/"AUTHORIZATION.original.json",auth_raw)
        self.journal_fd=os.open(self.root/"JOURNAL.jsonl",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        requested={resource.RLIMIT_CPU:(self.limits["cpu_seconds"],self.limits["cpu_seconds"]+30),
                   resource.RLIMIT_AS:(self.limits["memory_bytes"],self.limits["memory_bytes"]),
                   resource.RLIMIT_FSIZE:(self.limits["file_size_bytes"],self.limits["file_size_bytes"])}
        for k,v in requested.items():resource.setrlimit(k,v)
        self.put("ADMISSION.json",{"role":self.role,"job_identity":self.job,
             "python":full_identity(base,67108864),"version":platform.python_version(),
             "requested_rlimits":{str(k):list(v) for k,v in requested.items()},
             "actual_rlimits":{str(k):list(resource.getrlimit(k)) for k in requested},
             "affinity":sorted(os.sched_getaffinity(0)),"plan":self.limits,
             "model_imports":0,"science_calls":0})
        def stop(signum,frame):
            self.termination_requested=True
            raise TimeoutError("normal process termination")
        signal.signal(signal.SIGTERM,stop)
        self.event("role_admitted",{"role":self.role})
    def gate(self):
        if time.monotonic()>=self.deadline:raise TimeoutError("fixed work deadline")
        if os.environ.get("HEPTA_RUNTIME_JOB_ID")!=self.job:raise RuntimeError("job identity changed")
    def event(self,name,data):
        if self.journal_fd is None:return
        self.sequence+=1
        raw=json.dumps({"sequence":self.sequence,"name":name,"elapsed":time.monotonic()-self.started,
                        "data":data},sort_keys=True,allow_nan=False).encode()+b"\n"
        if len(raw)>1048576:raise ValueError("bounded event")
        write_all(self.journal_fd,raw);os.fsync(self.journal_fd)
    def put(self,name,obj):
        raw=obj if type(obj) is bytes else raw_json(obj)
        if len(raw)>16777216:raise ValueError("control record cap")
        return exclusive(self.root/name,raw)
    def finish(self,passed,error):
        if self.root is None:
            print(json.dumps({"status":"FAILED","admission_error":error,"model_imports":0,"science_calls":0}))
            return False
        def attempt(label,fn):
            try:return fn()
            except BaseException as exc:self.errors.append({"phase":label,"error":error_record(exc)});return None
        attempt("terminal_event",lambda:self.event("role_finished",{"passed":passed,"error":error,"finalization_errors":self.errors}))
        if self.journal_fd is not None:
            attempt("journal_fsync",lambda:os.fsync(self.journal_fd))
            attempt("journal_close",lambda:os.close(self.journal_fd));self.journal_fd=None
        body={"schema":"hepta.encoder-recovery.process.v1","role":getattr(self,"role",None),
              "status":"PASSED" if passed and not self.errors else "FAILED","error":error,
              "finalization_errors":self.errors,"wall_seconds":time.monotonic()-self.started,
              "job_before":self.job,"job_after":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
              "model_imports":0,"science_calls":0}
        attempt("process",lambda:self.put("PROCESS.json",body))
        # Large model/wheel/venv payloads stay in this one host directory.
        # Their complete hashes belong in role result; controls are separately listed.
        members={}
        for path in sorted(self.root.rglob("*")):
            if path.is_file() and not path.is_symlink() and not any(x in path.parts for x in ("assets","wheelhouse","venv")):
                attempt("control_identity:"+str(path.relative_to(self.root)),
                        lambda p=path:members.update({str(p.relative_to(self.root)):full_identity(p,16777216)}))
        attempt("control_manifest",lambda:self.put("CONTROL_MANIFEST.json",{"members":members,"finalization_errors":self.errors}))
        def archive_controls():
            target=self.root/"CONTROL_ARCHIVE.original.zip"
            with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_STORED) as z:
                for path in sorted(self.root.rglob("*")):
                    if path==target or path.is_symlink() or not path.is_file():continue
                    if any(x in path.parts for x in ("assets","wheelhouse","venv")):continue
                    z.write(path,path.relative_to(self.root).as_posix())
            fd=os.open(target,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
            with zipfile.ZipFile(target) as z:
                if z.testzip() is not None:raise ValueError("control archive CRC")
            return full_identity(target,268435456)
        archive=attempt("control_archive",archive_controls)
        ok=passed and not self.errors and body["status"]=="PASSED"
        receipt={"schema":"hepta.encoder-recovery.receipt.v1","status":"PASSED" if ok else "FAILED",
            "role":getattr(self,"role",None),"archive":archive,"error":error,
            "finalization_errors":self.errors,"model_imports":0,"science_calls":0,
            "large_assets_remain_in_single_original_host_directory":True}
        attempt("receipt",lambda:self.put("RECEIPT.json",receipt))
        ok=ok and not self.errors
        print(json.dumps({"status":"PASSED" if ok else "FAILED","role":getattr(self,"role",None),
             "output":str(self.root),"error":error,"finalization_errors":self.errors,
             "model_imports":0,"science_calls":0},sort_keys=True))
        return ok
def public_location(url):
    s=urlsplit(url)
    return {"scheme":s.scheme,"host":s.hostname,"path":s.path,"signed_query_present":bool(s.query)}
class Redirects(HTTPRedirectHandler):
    def __init__(self,g):self.g=g;self.count=0
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        s=urlsplit(newurl);self.count+=1
        if (self.count>self.g.plan["network"]["max_redirects"] or s.scheme!="https"
            or s.port not in (None,443) or s.username is not None or s.password is not None
            or s.hostname not in self.g.plan["network"]["normal_redirect_hosts"]):
            raise ValueError("unapproved normal redirect")
        self.g.event("normal_redirect",public_location(newurl))
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def download(g,url,path,expected_bytes,expected_sha256=None,expected_git=None):
    s=urlsplit(url)
    if s.scheme!="https" or s.hostname not in g.plan["network"]["initial_hosts"] or s.port not in (None,443) or s.query or s.fragment or s.username or s.password:
        raise ValueError("fixed public origin only")
    g.gate();g.event("request_intent",{"origin":public_location(url),"expected_bytes":expected_bytes,"destination":str(path)})
    part=Path(str(path)+".partial");canonical(part);part.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(part,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);count=0;h=hashlib.sha256()
    gh=hashlib.sha1(b"blob "+str(expected_bytes).encode()+b"\0")
    complete=False
    try:
        client=build_opener(ProxyHandler({}),Redirects(g))
        req=Request(url,headers={"Accept-Encoding":"identity","User-Agent":"hepta-fixed-assets/1"})
        with client.open(req,timeout=max(.001,min(30,g.deadline-time.monotonic()))) as response:
            g.event("response_headers",{"status":response.status,"location":public_location(response.url),
                "content_length":response.headers.get("Content-Length"),"content_encoding":response.headers.get("Content-Encoding")})
            if response.status!=200 or response.headers.get("Content-Encoding") not in (None,"identity"):
                raise ValueError("full identity response only")
            length=response.headers.get("Content-Length")
            if length is not None and int(length)!=expected_bytes:raise ValueError("declared asset length")
            while True:
                g.gate();chunk=response.read(1048576)
                if not chunk:break
                # Retain bytes already returned before any next deadline/extent check.
                write_all(fd,chunk);count+=len(chunk);h.update(chunk);gh.update(chunk)
                if count>expected_bytes:raise ValueError("asset length overflow")
        os.fsync(fd)
        if count!=expected_bytes or (expected_sha256 is not None and h.hexdigest()!=expected_sha256) or (expected_git is not None and gh.hexdigest()!=expected_git):
            raise ValueError("complete fixed asset identity")
        os.close(fd);fd=None
        if full_identity(part,expected_bytes)!={"bytes":count,"sha256":h.hexdigest()}:raise ValueError("asset complete readback")
        if path.exists():raise ValueError("create-only asset")
        os.rename(part,path)
        directory=os.open(path.parent,os.O_RDONLY)
        try:os.fsync(directory)
        finally:os.close(directory)
        complete=True
        g.event("asset_return_retained",{"path":str(path),"bytes":count,"sha256":h.hexdigest(),"git_blob_sha1":gh.hexdigest()})
        return {"path":str(path),"bytes":count,"sha256":h.hexdigest(),"git_blob_sha1":gh.hexdigest()}
    finally:
        if fd is not None:
            try:os.fsync(fd)
            finally:os.close(fd)
        if not complete:g.event("asset_failure_prefix",{"partial":str(part),"returned_bytes":count,"sha256":h.hexdigest(),"complete":False})
