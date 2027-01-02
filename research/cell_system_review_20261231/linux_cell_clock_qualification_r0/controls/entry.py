"""Authenticated clock-only entry. The unbound draft refuses before tools."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback

def strict(raw):
    def pairs(values):
        result={}
        for k,v in values:
            if k in result:raise ValueError("duplicate key")
            result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))

def bounded_read(path,cap):
    st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size>cap:raise ValueError("ordinary bounded control")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,"rb") as f:
        sig=lambda x:(x.st_dev,x.st_ino,x.st_mode,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
        if sig(os.fstat(f.fileno()))!=sig(st):raise ValueError("same held control")
        raw=f.read(cap+1)
        if len(raw)!=st.st_size or sig(os.fstat(f.fileno()))!=sig(st):raise ValueError("complete control EOF")
    if sig(path.lstat())!=sig(st):raise ValueError("same named control")
    return raw

def main():
    started=time.monotonic()
    if len(sys.argv)<4:raise ValueError("mode, capsule and exact manifest SHA required")
    mode=sys.argv[1];root=Path(sys.argv[2]).resolve(strict=True);sha=sys.argv[3]
    raw=bounded_read(root/"CAPSULE_MANIFEST.json",2<<20)
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("exact declared manifest")
    manifest=strict(raw)
    if type(manifest["files"]) is not dict:raise ValueError("explicit unique input map")
    for name,pin in manifest["files"].items():
        parts=Path(name).parts
        if not parts or Path(name).is_absolute() or ".." in parts or "." in parts:raise ValueError("relative input")
        if not(name.startswith("controls/") or name in ("BINDING.json","PROTOCOL.json")):continue
        parent=root
        for part in parts[:-1]:
            parent/=part
            if not stat.S_ISDIR(parent.lstat().st_mode):raise ValueError("ordinary control ancestry")
        data=bounded_read(root/name,32<<20)
        if {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}!=pin:raise ValueError("frozen control bytes")
    binding=strict(bounded_read(root/"BINDING.json",2<<20))
    if binding["execution_enabled"] is not True or binding["status"]!="root-reviewed-bound":
        raise ValueError("UNBOUND_CLOCK: no setup, compiler, test, service or dispatch permitted")
    os.umask(0o077);sys.path.insert(0,str(root/"controls"))
    import custody as C
    import clock_common as K
    _,_,binding,protocol=K.load_capsule(root,sha)
    limits={"admit":((10,12),30,512<<20,4<<20),"preflight":((300,360),600,2<<30,64<<20),
        "environment":((120,140),180,1<<30,16<<20),"collect":((180,190),240,512<<20,(3<<30)+(16<<20))}
    if mode in limits:
        cpu,wall,memory,file_cap=limits[mode]
        resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,cpu)
        resource.setrlimit(resource.RLIMIT_AS,(memory,memory));resource.setrlimit(resource.RLIMIT_FSIZE,(file_cap,file_cap))
        signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
        signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU});signal.alarm(wall)
        C.need(not ({signal.SIGALRM,signal.SIGXCPU}&signal.pthread_sigmask(signal.SIG_BLOCK,set())),"unmasked control limits")
    if mode in ("admit","preflight","environment"):
        import prepare
        getattr(prepare,mode)(root,sha)
    elif mode=="launch":
        import launch;launch.main(root,sha)
    elif mode=="worker":
        C.need(protocol["operation_mode"]=="clock4-qualification","clock-only worker")
        import worker;worker.main(root,sha)
    elif mode=="read_saved":
        import read_saved;read_saved.main(root,sha,sys.argv[4])
    elif mode=="collect":
        import collect;collect.main(root,sha)
    else:raise ValueError("no other control selector")
    if mode in limits:
        C.need(time.monotonic()-started<limits[mode][1],"complete entry wall including final output")
        signal.alarm(0)

if __name__=="__main__":
    try:main()
    except BaseException:
        traceback.print_exc();raise SystemExit(1)
