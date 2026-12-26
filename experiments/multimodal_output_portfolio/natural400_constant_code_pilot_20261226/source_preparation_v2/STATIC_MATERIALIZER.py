"""Create-only source bytes and AST/compile metadata; imports no task module."""
import ast,hashlib,json,os,platform,resource,sys,time,traceback
from pathlib import Path
ENTERED=time.monotonic()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def put(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n<=0:raise OSError("non-progressing static source write")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if path.read_bytes()!=raw:raise OSError("Static source readback differs")
def enc(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
def main():
    incoming=sys.stdin.buffer.read(1048577)
    if len(incoming)>1048576:raise ValueError("Static payload exceeds 1 MiB")
    payload=json.loads(incoming)
    root=Path(payload["root"])
    if (not root.is_absolute() or str(root)!=payload["root"] or ".." in root.parts
            or not str(root).startswith("/home/qian-qi/work/ndu-natural400-")):
        raise ValueError("Explicit owned natural400 source root required")
    os.umask(0o077);root.mkdir(parents=True,exist_ok=False)
    put(root/"STATIC_INPUT.original.json",incoming)
    records={};asts=[];error=None
    try:
        allowed={"science_files","executor_files"}
        if set(payload["files"])!=allowed:raise ValueError("Exact two source maps required")
        for group,files in payload["files"].items():
            prefix=root/"frozen_source"
            if group=="executor_files":prefix=prefix/"execution"
            if not 1<=len(files)<=64:raise ValueError("Bounded source map")
            for name,text in files.items():
                if (not name or Path(name).name!=name or name in (".","..")
                        or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_." for c in name)
                        or type(text) is not str):
                    raise ValueError("Flat source name and exact UTF8 text")
                raw=text.encode()
                info={"bytes":len(raw),"sha256":digest(raw)}
                if info!=payload["expected"][group][name] or len(raw)>262144:
                    raise ValueError("Static source identity differs")
                put(prefix/name,raw);records[group+"/"+name]=info
                if name.endswith(".py"):
                    tree=ast.parse(text,filename=str(prefix/name))
                    compile(tree,str(prefix/name),"exec",dont_inherit=True)
                    asts.append(group+"/"+name)
        if any(k=="numpy" or k.startswith("numpy.") for k in sys.modules):
            raise ValueError("No NumPy/model import permitted in static preparation")
        report={"passed":True,"source_only":True,"raw_input_sha256":digest(incoming),
            "files":records,"AST_and_compile_only":asts,"AST_count":len(asts),
            "numerical_execution":False,"task_module_imports":0,"bank_reads":0,
            "python":{"executable":sys.executable,"version":platform.python_version(),
                      "sha256":digest(Path(sys.executable).resolve().read_bytes())},
            "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "wall_seconds":time.monotonic()-ENTERED,
            "CPU_user_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime,
            "CPU_system_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_stime}
        put(root/"STATIC_PREPARATION.json",enc(report))
    except BaseException as caught:
        error={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc(),
               "retained_files":records,"completed_AST":asts,"numerical_execution":False}
        put(root/"STATIC_FAILURE.json",enc(error))
    summary={"passed":error is None,"root":str(root),"retained_file_count":len(records),
             "AST_count":len(asts),"error":error,"task_module_imports":0,"bank_reads":0,
             "wall_seconds":time.monotonic()-ENTERED}
    sys.stdout.buffer.write(enc(summary));sys.stdout.buffer.flush()
    return 0 if error is None else 1
raise SystemExit(main())
