"""One independently bound, environment-only stdlib observation. No compiler/candidate imports."""
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import sysconfig
import time
import traceback
import types
import zipfile

MiB=1<<20
CUSTODY_PIN={"bytes":8657,"sha256":"97eb5875e1907e355e16704f70b07aa7e0a67c623c452af13803b4e7e8425a46"}
COMMON_PIN={"bytes":23929,"sha256":"5c6e0f413da17e8c31a06b9d210d3d8d8287274c1af097a77369e2f4ae31007a"}
PREPARE_PIN={"bytes":17680,"sha256":"1c629051996c6cfa5c168354658b53c6335f87264d863200caac972fd9b122de"}

def need(ok,message):
    if not ok:raise ValueError(message)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def strict(raw):
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,"duplicate JSON key");out[key]=value
        return out
    def bad(value):raise ValueError("nonfinite JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def read(path,cap):
    path=Path(path);first=path.lstat()
    need(stat.S_ISREG(first.st_mode) and 0<=first.st_size<=cap,"ordinary complete capsule file")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    def signature(st):return(st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
    with os.fdopen(fd,"rb") as f:
        need(signature(os.fstat(f.fileno()))==signature(first),"capsule original open")
        raw=f.read(cap+1)
        need(len(raw)==first.st_size and signature(os.fstat(f.fileno()))==signature(first),"complete stable capsule read")
    need(signature(path.lstat())==signature(first),"capsule original named identity")
    return raw

def extracted(raw,names,environment,label):
    tree=ast.parse(raw);lines=raw.decode().splitlines(keepends=True)
    found={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    need(len(found)==sum(isinstance(n,ast.FunctionDef) for n in tree.body),"unique source function names")
    need(set(names)<=set(found),"exact diagnostic helper names")
    source="\n".join("".join(lines[found[n].lineno-1:found[n].end_lineno]) for n in names)
    exec(compile(source,label,"exec"),environment)
    return {name:environment[name] for name in names}

def load(capsule,manifest_sha):
    capsule=Path(capsule).resolve(strict=True)
    raw=read(capsule/"CAPSULE_MANIFEST.json",MiB)
    need(pin(raw)["sha256"]==manifest_sha,"exact externally bound capsule manifest")
    m=strict(raw);rows=m["files"];names=[r["path"] for r in rows]
    need(len(names)==len(set(names)) and names==sorted(names),"unique ordered capsule paths")
    observed=set()
    for here,ds,fs in os.walk(capsule,followlinks=False):
        for name in ds:need(stat.S_ISDIR((Path(here)/name).lstat().st_mode),"ordinary capsule directory")
        for name in fs:
            path=Path(here)/name;need(stat.S_ISREG(path.lstat().st_mode),"ordinary capsule member")
            observed.add(path.relative_to(capsule).as_posix())
    need(observed==set(names)|{"CAPSULE_MANIFEST.json"},"complete exact capsule namespace")
    contents={}
    for row in rows:
        name=row["path"];relative=Path(name)
        need(not relative.is_absolute() and relative.as_posix()==name and ".." not in relative.parts,
             "canonical relative source")
        content=read(capsule/relative,MiB)
        need(pin(content)=={k:row[k] for k in ("bytes","sha256")},"complete frozen input "+name)
        contents[name]=content
    binding=strict(contents["BINDING.json"]);protocol=strict(contents["PROTOCOL.json"])
    need(binding["execution_enabled"] is True and binding["status"]=="bound-environment-only",
         "unbound environment-only draft cannot execute")
    need(protocol["execution_enabled"] is True and protocol["status"]=="bound-pending-root-publication",
         "exact separately activated observation protocol")
    need(binding["protocol"]==pin(contents["PROTOCOL.json"]),"complete bound protocol")
    need(pin(contents["controls/custody.py"])==CUSTODY_PIN and
         pin(contents["controls/qualification_common.py"])==COMMON_PIN and
         pin(contents["controls/prepare.py"])==PREPARE_PIN,"original reviewed control helpers")
    need(Path(__file__).resolve()==capsule/"controls/environment_probe.py","exact executing control source")
    C=types.ModuleType("custody");C.__file__=str(capsule/"controls/custody.py")
    exec(compile(contents["controls/custody.py"],C.__file__,"exec"),C.__dict__)
    qenv={"Path":Path,"os":os,"stat":stat,"hashlib":hashlib,"C":C}
    Q=types.SimpleNamespace(**extracted(contents["controls/qualification_common.py"],
       ("source_object_identity","stream_pin"),qenv,"exact-qualified-diagnostic-common"))
    penv={"Path":Path,"os":os,"stat":stat,"C":C,"Q":Q}
    P=types.SimpleNamespace(**extracted(contents["controls/prepare.py"],
       ("stdlib_failure","stdlib_lstat_record","stdlib_inventory"),penv,"exact-qualified-diagnostic-prepare"))
    return capsule,m,binding,protocol,contents,C,Q,P

def authority(binding):
    a={k:os.environ[k] for k in ("GITHUB_REPOSITORY","GITHUB_REF","GITHUB_EVENT_NAME",
       "GITHUB_SHA","GITHUB_RUN_ID","GITHUB_RUN_ATTEMPT")}
    need(a["GITHUB_REPOSITORY"]==binding["repository"] and a["GITHUB_REF"]=="refs/heads/main"
       and a["GITHUB_EVENT_NAME"]=="push" and a["GITHUB_RUN_ATTEMPT"]=="1","sole original main push attempt")
    need(a["GITHUB_RUN_ID"].isdigit() and len(a["GITHUB_SHA"])==40,"complete original Actions identity")
    return a

def root_for(binding,a):
    runner=Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    need(stat.S_ISDIR(runner.lstat().st_mode),"ordinary actual runner temporary directory")
    return runner/(binding["work_prefix"]+"-"+a["GITHUB_RUN_ID"]+"-1")

def original_header(binding,a,protocol):
    return {"schema":"hepta.act.stdlib-environment-probe.observation.r0","actions":a,
        "operation_key":binding["operation_key"],"old_R1_environment_not_reconstructed":True,
        "old_python_binary_pin_unavailable":True,"new_environment_only":True,
        "requested_runner":protocol["runner_label"],
        "actual_runner_environment":{k:os.environ.get(k) for k in
           ("RUNNER_OS","RUNNER_ARCH","ImageOS","ImageVersion")},
        "old_saved_image":protocol["old_saved_image"],
        "python_version":sys.version,"python_implementation":sys.implementation.name,
        "python_selected":sys.executable,"python_resolved":str(Path(sys.executable).resolve(strict=True)),
        "platform":dict(zip(("sysname","nodename","release","version","machine"),os.uname())),
        "machine":os.uname().machine,"byteorder":sys.byteorder,
        "cwd":str(Path.cwd()),"candidate_calls":0,"official_functions":0,"Rust":0,"native":0,
        "V8_and_Cargo_preparation":0,"new_installs":0,"original_run_retries":0}

def admit(capsule,msha,start):
    capsule,m,b,p,contents,C,Q,P=load(capsule,msha);a=authority(b)
    root=root_for(b,a);root.mkdir(mode=0o700)
    (root/"evidence").mkdir(mode=0o700)
    before=original_header(b,a,p)
    C.save(root/"evidence/ADMISSION_BEFORE.private.json",before)
    C.need(sys.platform=="linux" and sys.byteorder=="little" and platform.machine()=="x86_64",
           "bound Linux x86_64 little-endian observer")
    C.need(str(Path(sys.executable).resolve(strict=True))==p["python_resolved_selection"] and
           sys.version_info[:2]==(3,12),"same explicit Python selection; no fallback interpreter")
    repo=Path(os.environ["GITHUB_WORKSPACE"])/"control"
    env={k:os.environ[k] for k in ("HOME","PATH")}
    env.update(GIT_OPTIONAL_LOCKS="0",LANG="C.UTF-8",LC_ALL="C.UTF-8")
    commands=[("parent",["git","-C",str(repo),"rev-parse","HEAD^"]),
              ("head",["git","-C",str(repo),"rev-parse","HEAD"]),
              ("message",["git","-C",str(repo),"show","-s","--format=%B","HEAD"]),
              ("changed",["git","-C",str(repo),"diff","--name-only","-z","HEAD^","HEAD"])]
    values={}
    for name,argv in commands:
        result,out,err=C.run_control(argv,root/"evidence/control",name,5,env=env,cap=65536)
        C.need(result["exit_code"]==0,"original admission command success")
        values[name]=out
    C.need(values["parent"].decode().strip()==b["trigger_parent_commit"] and
           values["head"].decode().strip()==a["GITHUB_SHA"],"exact reviewed trigger parent")
    C.need(values["message"].decode().count(b["sole_marker"])==1,"sole new observation marker")
    C.need(sorted(x.decode() for x in values["changed"].split(b"\0") if x)==b["trigger_changed_paths"],
           "complete reviewed trigger paths")
    C.save(root/"evidence/ADMISSION.json",{"accepted":True,"actions":a,"manifest_sha256":msha,
        "binding":pin(contents["BINDING.json"]),"new_environment_only":True,
        "elapsed_seconds":time.monotonic()-start})
    C.fsync_dir(root/"evidence")
    C.need(time.monotonic()-start<30,"admission wall after durable result")

def observe(capsule,msha,start):
    capsule,m,b,p,contents,C,Q,P=load(capsule,msha);a=authority(b);root=root_for(b,a)
    e=root/"evidence";admission=C.strict(C.read(e/"ADMISSION.json",MiB))
    C.need(admission["accepted"] is True and admission["actions"]==a and admission["manifest_sha256"]==msha,
           "same admitted original operation")
    C.need(os.statvfs(root).f_bavail*os.statvfs(root).f_frsize>=1<<30,"one GiB actual free space")
    before=original_header(b,a,p)
    before["python_binary"]=Q.stream_pin(Path(sys.executable).resolve(strict=True),64*MiB)
    before["resource_limits"]={name:list(resource.getrlimit(getattr(resource,name)))
        for name in ("RLIMIT_CPU","RLIMIT_AS","RLIMIT_FSIZE","RLIMIT_CORE")}
    before["unblocked_signals"]=[signal.SIGALRM not in signal.pthread_sigmask(signal.SIG_BLOCK,set()),
                                 signal.SIGXCPU not in signal.pthread_sigmask(signal.SIG_BLOCK,set())]
    roots=sorted({str(Path(sysconfig.get_path("stdlib")).resolve()),
                  str(Path(sysconfig.get_path("platstdlib")).resolve())})
    before["stdlib_roots"]=roots;before["inputs"]=[{"path":r["path"],"bytes":r["bytes"],"sha256":r["sha256"]} for r in m["files"]]
    C.save(e/"ENVIRONMENT_BEFORE.private.json",before,MiB)
    failure=None;rows=None
    try:
        C.need(before["python_resolved"]==p["python_resolved_selection"] and
               sys.version_info[:2]==(3,12),"same explicit Python selection after admission")
        rows=P.stdlib_inventory(roots,e,"environment_only_new_observation")
        C.save(e/"COMPLETE_STDLIB_OBSERVATION.private.json",rows,4*MiB)
    except Exception as error:
        failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    source_after=load(capsule,msha)[1]
    C.need(source_after==m,"original capsule after observation")
    status={"schema":"hepta.act.stdlib-environment-probe.result.r0","guard_accepted":failure is None,
        "failure":failure,"new_environment_observation":True,"old_run_cause_proved":False,
        "candidate_calls":0,"official_functions":0,"Rust":0,"native":0,"owner":0,
        "rows":None if rows is None else len(rows),
        "bytes":None if rows is None else sum(row["bytes"] for row in rows),
        "source_after_equal":True,"elapsed_seconds":time.monotonic()-start}
    C.save(e/"PROBE_RESULT.json",status,MiB);C.fsync_dir(e)
    C.need(time.monotonic()-start<45,"probe wall after original result fsync")
    print(json.dumps({"guard_accepted":failure is None,"rows":status["rows"],"new_observation":True},sort_keys=True))
    if failure:raise SystemExit(1)

def collect(capsule,msha,start):
    capsule,m,b,p,contents,C,Q,P=load(capsule,msha);a=authority(b);root=root_for(b,a);e=root/"evidence"
    result_path=e/"PROBE_RESULT.json"
    result=C.strict(C.read(result_path,MiB)) if result_path.exists() else None
    exit_path=root/"PROBE_EXIT_CODE.txt"
    exit_raw=C.read(exit_path,32) if exit_path.exists() else None
    code=int(exit_raw.decode().strip()) if exit_raw is not None and exit_raw.strip().isdigit() else None
    for name in ("probe.stdout","probe.stderr"):
        path=root/name
        if path.exists():Q.stream_pin(path,2*MiB,fsync=True)
    inputs=e/"original_inputs";inputs.mkdir(mode=0o700)
    for name,raw in contents.items():C.write_new(inputs/name,raw,MiB)
    C.write_new(inputs/"CAPSULE_MANIFEST.json",C.read(capsule/"CAPSULE_MANIFEST.json",MiB),MiB)
    capture=e/"original_streams";capture.mkdir(mode=0o700)
    for name in ("probe.stdout","probe.stderr","PROBE_EXIT_CODE.txt"):
        path=root/name
        if path.exists():C.write_new(capture/name,C.read(path,2*MiB),2*MiB)
    if result is not None and result.get("guard_accepted") is False:
        C.need(code not in (None,0),"guard rejection is not a successful process")
    accepted=bool(result is not None and result.get("guard_accepted") is True and code==0)
    complete_records=bool(result is not None and code is not None and
        all((root/name).is_file() for name in ("probe.stdout","probe.stderr","PROBE_EXIT_CODE.txt")))
    C.save(e/"COLLECTION_STATE.json",{"captured_namespace_complete":True,
        "required_observation_records_present":complete_records,"new_guard_accepted":accepted,
        "original_probe_exit_code":code,"new_environment_only":True,"official_calls":0,"native":0,
        "old_run_retried":False,"old_cause_inferred":False},MiB)
    files,dirs=C.namespace(e)
    rows=[];raw_total=0
    for name in sorted(files):
        path=e/name;value=Q.stream_pin(path,8*MiB,fsync=True)
        raw_total+=value["bytes"];rows.append({"path":name,**value})
    manifest=C.encode({"schema":"hepta.act.stdlib-environment-probe.archive.r0","files":rows})
    C.need(raw_total+len(manifest)<=16*MiB,"complete evidence raw plus manifest cap")
    archive=root/"STDLIB_PROBE_RAW.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for row in rows:
            raw=C.read(e/row["path"],8*MiB)
            C.need(C.pin(raw)=={k:row[k] for k in ("bytes","sha256")},"stable original evidence")
            z.writestr(row["path"],raw)
        z.writestr("MANIFEST.json",manifest)
    raw=C.read(archive,16*MiB)
    import io
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        C.need(z.testzip() is None and set(z.namelist())==set(files)|{"MANIFEST.json"},
               "complete original archive CRC and namespace")
        for row in rows:C.need(C.pin(z.read(row["path"]))=={k:row[k] for k in ("bytes","sha256")},"full payload readback")
    Q.stream_pin(archive,16*MiB,fsync=True)
    C.save(root/"STDLIB_PROBE_CLOSED.json",{"archive":C.pin(raw),"members":len(rows)+1,
        "payloads":len(rows),"raw_bytes":raw_total,"new_guard_accepted":accepted,
        "probe_exit_code":code,"elapsed_seconds":time.monotonic()-start,
        "official_calls":0,"native":0},MiB)
    for name in sorted(dirs,key=lambda x:len(Path(x).parts),reverse=True):C.fsync_dir(e/name)
    C.fsync_dir(e);C.fsync_dir(root)
    C.need(time.monotonic()-start<45,"collector wall after final archive and directory fsync")
    print(json.dumps({"captured_namespace_complete":True,"required_observation_records_present":complete_records,
        "new_guard_accepted":accepted,"archive":C.pin(raw)},sort_keys=True))

def main():
    start=time.monotonic()
    need(len(sys.argv)==4,"mode capsule manifest_sha")
    mode=sys.argv[1];need(mode in ("admit","observe","collect"),"one explicit operation")
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    signal.alarm(30 if mode=="admit" else 45)
    resource.setrlimit(resource.RLIMIT_CPU,(30,35))
    resource.setrlimit(resource.RLIMIT_AS,(512*MiB,512*MiB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16*MiB,16*MiB))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    globals()[mode](sys.argv[2],sys.argv[3],start)

if __name__=="__main__":main()
