"""One source-bound host interface qualification; no HIA/VM/native/model."""
from pathlib import Path
import ast,hashlib,importlib.util,json,os,resource,signal,stat,struct,sys,time

def wire(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def need(condition,message):
    if not condition:raise RuntimeError(message)

def fixed_file(path,identity):
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"fixed ordinary source")
    raw=path.read_bytes()
    need(pin(raw)==identity,"full source identity")
    after=path.lstat()
    need(all(getattr(before,k)==getattr(after,k) for k in
             ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode")),"stable source")
    return raw

def image_expression(raw):
    tree=ast.parse(raw)
    body=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="admit_preflight_code")
    rows=[n.value for n in body.body if isinstance(n,ast.Assign)
          and any(isinstance(t,ast.Name) and t.id=="image" for t in n.targets)]
    need(len(rows)==1,"one actual helper image assignment")
    return rows[0]

def save(path,raw):
    with path.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())

def main():
    started=time.monotonic();cpu=time.process_time()
    need(len(sys.argv)==3,"fixed manifest arguments")
    root=Path(__file__).resolve().parent;manifest_path=Path(sys.argv[1])
    need(manifest_path==root/"QUALIFICATION_MANIFEST.json","fixed local manifest path")
    raw=manifest_path.read_bytes()
    need(hashlib.sha256(raw).hexdigest()==sys.argv[2],"manifest identity")
    q=json.loads(raw);need(q["schema"]=="hepta.wsp.synthetic-admission-interface-host.v13r2","schema")
    need(q["limits"]=={"CPU_soft_hard":[4,5],"memory_bytes":268435456,
                       "nice":15,"single_CPU":True,"wall_seconds":10},"bounded host-only limits")
    sys.dont_write_bytecode=True
    sys.pycache_prefix=str(root/"uncreated-qualification-pycache")
    need(not Path(sys.pycache_prefix).exists(),"no task pycache")
    os.umask(0o077);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS,0,15)
    resource.setrlimit(resource.RLIMIT_CPU,(4,5))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def expire(*_):raise TimeoutError("fixed host fixture budget")
    signal.signal(signal.SIGALRM,expire);signal.signal(signal.SIGXCPU,expire);signal.alarm(10)
    need(Path(sys.executable).resolve()==Path(q["python"]["path"]).resolve()
         and sys.version==q["python"]["version"],"fixed Python")
    fixed_file(Path(q["python"]["path"]),{k:q["python"][k] for k in ("bytes","sha256")})
    source={label:fixed_file(root/item["path"],item["identity"]) for label,item in q["files"].items()}
    out=root/"qualification_actual_v1";out.mkdir(mode=0o700)
    report={"schema":q["schema"],"completed":False,"passed":False,"tests":1,
            "HIA_VM_native_Actor_PMF_calls":0,"process_starts":0,
            "Python_integer_norm_oracle_calls":0,"source_manifest":pin(raw)}
    try:
        old=source["old_helper"].decode();new=source["new_helper"].decode()
        needle="image = layout.pack_original_center_image(bytes(4324 * 8), bytes(4324 * 8), bytes(147 * 8))"
        need(old.count(needle)==1 and new==old.replace(needle,needle.replace(
             "pack_original_center_image","pack_fixture_image")),"only synthetic construction changes")
        spec=importlib.util.spec_from_file_location("fixed_preflight_wire_contract",root/q["files"]["contract"]["path"])
        layout=importlib.util.module_from_spec(spec);spec.loader.exec_module(layout)
        before_modules=set(sys.modules)
        env={"__builtins__":{},"layout":layout,"bytes":bytes}
        original_refused=False
        try:eval(compile(ast.Expression(image_expression(old)),"retained_failed_helper","eval"),env)
        except ValueError as error:
            need(str(error)=="original E6 center bytes differ","same original center rejection")
            original_refused=True
        need(original_refused,"old incorrect synthetic path still rejected")
        image=eval(compile(ast.Expression(image_expression(new)),"corrected_synthetic_helper","eval"),env)
        header=(int.from_bytes(b"HPQ147V1","little"),1,4324,147,64,2148,264,0)
        expected=struct.pack("<8Q",*header)+bytes((4324+4324+147)*8)
        need(type(image)is bytes and image==expected and len(image)==70424,
             "actual helper expression equals independently fixed complete synthetic image")
        body=ast.parse(source["production_owner"])
        init=next(n for n in ast.walk(body) if isinstance(n,ast.FunctionDef) and n.name=="__init__")
        calls=[n.func.attr for n in ast.walk(init) if isinstance(n,ast.Call)
               and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name)
               and n.func.value.id=="layout"]
        need(calls==["pack_original_center_image"],"production owner retains original center packer")
        need(not any(n=="hepta" or n.startswith("hepta.") for n in sys.modules)
             and not any(n=="tools" or n.startswith("tools.hia") for n in set(sys.modules)-before_modules),
             "no runtime import or execution")
        for label,item in q["files"].items():
            need(fixed_file(root/item["path"],item["identity"])==source[label],"all source unchanged")
        need(time.process_time()-cpu<4 and time.monotonic()-started<10,"completed inside fixed budget")
        report.update(completed=True,passed=True,original_synthetic_path_rejected=True,
            corrected_actual_source_expression_qualified=True,production_original_center_guard_unchanged=True,
            synthetic_fixture_has_no_production_authority=True,source_bytes_unchanged=True,
            actual_image=pin(image),source_selection="one actual Python AST image-expression; no HIA parser")
    except BaseException as error:
        report.update(error_type=type(error).__name__,error=str(error))
    finally:
        signal.alarm(0)
        report.update(CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started)
        save(out/"RESULT.json",wire(report));print(wire(report).decode(),end="")
    return 0 if report["completed"] and report["passed"] else 2

if __name__=="__main__":
    raise SystemExit(main())
