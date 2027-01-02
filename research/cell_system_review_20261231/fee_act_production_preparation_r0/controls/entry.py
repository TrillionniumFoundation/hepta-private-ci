"""Small authenticated control entry. An unbound draft refuses before any tool call."""
import hashlib
import json
import os
from pathlib import Path
import signal
import resource
import stat
import sys
import traceback

def strict(raw):
    def pairs(values):
        out={}
        for k,v in values:
            if k in out:raise ValueError("duplicate key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))

def main():
    if len(sys.argv)<4:raise ValueError("mode, capsule, exact manifest SHA")
    mode=sys.argv[1];root=Path(sys.argv[2]).resolve(strict=True);sha=sys.argv[3]
    manifest_path=root/"CAPSULE_MANIFEST.json"
    if not stat.S_ISREG(manifest_path.lstat().st_mode):raise ValueError("ordinary manifest")
    raw=manifest_path.read_bytes()
    if len(raw)>2<<20 or hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("reviewed manifest")
    manifest=strict(raw)
    for name,pin in manifest["files"].items():
        if not (name.startswith("controls/") or name in ("BINDING.json","PROTOCOL.json")):continue
        path=root/name
        if not stat.S_ISREG(path.lstat().st_mode):raise ValueError("ordinary control")
        data=path.read_bytes()
        if len(data)!=pin["bytes"] or hashlib.sha256(data).hexdigest()!=pin["sha256"]:raise ValueError("control pin")
    binding=strict((root/"BINDING.json").read_bytes())
    if binding["status"]!="root-reviewed-bound" or binding["execution_enabled"] is not True:
        raise ValueError("UNBOUND_PRODUCTION_PARENT: no compiler, setup or native dispatch allowed")
    sys.path.insert(0,str(root/"controls"));os.umask(0o077)
    import custody as C
    import qualification_common as Q
    _,_,binding,protocol=Q.load_capsule(root,sha)
    if mode in ("admit","preflight","environment","collect"):
        cpu,wall,memory,file_cap={"admit":((10,12),30,512<<20,4<<20),
            "preflight":((300,360),600,2<<30,32<<20),"environment":((120,140),180,1<<30,16<<20),
            "collect":((180,190),240,2<<30,600<<20)}[mode]
        resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,cpu)
        resource.setrlimit(resource.RLIMIT_AS,(memory,memory));resource.setrlimit(resource.RLIMIT_FSIZE,(file_cap,file_cap))
        signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
        signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU});signal.alarm(wall)
    if mode=="admit":
        _,_,binding,_=Q.load_capsule(root,sha);Q.actions(binding)
        with open(os.environ["GITHUB_OUTPUT"],"a",encoding="ascii") as out:
            out.write("production_parent_commit="+binding["production_parent_commit"]+"\n")
            out.flush();os.fsync(out.fileno())
    elif mode=="preflight":
        signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(600)
        import prepare;prepare.preflight(root,sha)
    elif mode=="environment":
        signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(180)
        import prepare;prepare.environment(root,sha)
    elif mode=="worker":
        C.need(protocol["operation_mode"]=="qualification","qualified panel selector")
        import worker;worker.main(root,sha)
    elif mode=="preparation_worker":
        C.need(protocol["operation_mode"]=="preparation-only","preparation-only selector")
        import preparation_worker;preparation_worker.main(root,sha)
    elif mode=="read_preparation":
        C.need(protocol["operation_mode"]=="preparation-only","saved preparation selector")
        import read_preparation;read_preparation.main(root,sha,sys.argv[4])
    elif mode=="launch":
        import launch;launch.main(root,sha)
    elif mode=="collect":
        signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(240)
        import collect;collect.main(root,sha)
    elif mode=="read_saved":
        import read_saved;read_saved.main(root,sha,sys.argv[4])
    else:raise ValueError("no other control selector")

if __name__=="__main__":
    try:main()
    except BaseException as error:
        # Original traceback also remains in its file-backed controller/Actions
        # streams. A failure before work exists does not invent a worker result.
        traceback.print_exc();raise SystemExit(1) from error
