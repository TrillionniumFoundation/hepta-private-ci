"""Create-only source materialization and AST/compile checks. Never import candidate modules."""
import ast, hashlib, json, os, pathlib, re, stat, sys, time, traceback
ROOT=pathlib.Path("/home/qian-qi/work/ndu-query-free-ndu-assembly-29c21622-20261225-v2")
PACKET_SHA="c83220a578860e0cbbe7fe599a13566c5096086a0d5a5d68f9085bcc558b98b6"
SCIENCE_SHA="7c0469fc2f8360cdd69c48742f8bea53045a11b97f35824cdabc1477ac814efb"
EXECUTOR_SHA="720348b4b6600f7eceb7328a1ee31f2c73d17f953e93348595185036c895c6fd"
PYTHON_SHA="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
START=time.monotonic()
def record(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def output(value):
    print(json.dumps(value,sort_keys=True),flush=True)
def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        cursor=0
        while cursor<len(raw):
            count=os.write(fd,raw[cursor:])
            if count<=0:raise OSError("No write progress")
            cursor+=count
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes()!=raw:raise OSError("Create-only readback differs")
def encoded(value):
    return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode()
def main():
    if len(sys.argv)!=2 or re.fullmatch("[0-9a-f]{64}",sys.argv[1]) is None:
        raise ValueError("Exact preparer SHA argument required")
    raw=sys.stdin.buffer.read((1<<20)+1)
    if len(raw)>1<<20:raise ValueError("Bounded metadata input exceeded")
    envelope=json.loads(raw)
    packet_raw=envelope["packet_text"].encode()
    preparer_raw=envelope["preparer_source"].encode()
    if record(packet_raw)["sha256"]!=PACKET_SHA or record(preparer_raw)["sha256"]!=sys.argv[1]:
        raise ValueError("Frozen input/preparer bytes differ")
    p=json.loads(packet_raw)
    if p["science_manifest"]!=SCIENCE_SHA or p["executor_manifest"]!=EXECUTOR_SHA:
        raise ValueError("Frozen candidate manifest differs")
    executable=pathlib.Path(sys.executable).resolve(strict=True)
    if (str(executable)!="/usr/bin/python3.14" or record(executable.read_bytes())["sha256"]!=PYTHON_SHA
            or tuple(sys.version_info[:3])!=(3,14,4) or sys.implementation.name!="cpython"
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode):
        raise ValueError("Actual metadata interpreter/invocation differs")
    if ROOT.parent.resolve(strict=True)!=ROOT.parent or not ROOT.parent.is_dir():
        raise ValueError("Owned parent identity differs")
    if os.path.lexists(ROOT):raise ValueError("V2 destination exists; no retry or rename")
    files={}
    for group,manifest_name,wanted_sha,prefix in (
        ("science_files","SOURCE_MANIFEST.json",SCIENCE_SHA,"source/"),
        ("executor_files","EXECUTOR_MANIFEST.json",EXECUTOR_SHA,"source/execution/")):
        source=p[group];mraw=source[manifest_name].encode()
        if record(mraw)["sha256"]!=wanted_sha:raise ValueError("Manifest bytes differ")
        manifest=json.loads(mraw)
        if set(source)!=set(manifest["files"])|{manifest_name}:
            raise ValueError("Source membership differs")
        for name,text in source.items():
            pure=pathlib.PurePosixPath(name)
            if pure.is_absolute() or any(x in ("",".","..") for x in pure.parts) or "\\" in name:
                raise ValueError("Unsafe member")
            data=text.encode()
            if name!=manifest_name and record(data)!=manifest["files"][name]:
                raise ValueError("Source member bytes differ")
            files[prefix+name]=data
    for name,text in p["metadata_files"].items():
        pure=pathlib.PurePosixPath(name)
        if pure.is_absolute() or any(x in ("",".","..") for x in pure.parts) or "\\" in name:
            raise ValueError("Unsafe retained metadata member")
        files["metadata/"+name]=text.encode()
    ROOT.mkdir(mode=0o700,exist_ok=False)
    write(ROOT/"STATIC_PREPARER.py",preparer_raw)
    write(ROOT/"PACKET.original.json",packet_raw)
    rows={};compiled=[];json_parsed=[]
    for name,data in files.items():
        write(ROOT/name,data)
        rows[name]=record(data)
    for name,data in files.items():
        if name.endswith(".py"):
            tree=ast.parse(data.decode(),filename=name)
            compile(tree,name,"exec",dont_inherit=True,optimize=0)
            compiled.append(name)
        elif name.endswith(".json"):
            json.loads(data);json_parsed.append(name)
    result={"passed":True,"operation":"source materialization and AST/compile only",
        "root":str(ROOT),"science_manifest":SCIENCE_SHA,"executor_manifest":EXECUTOR_SHA,
        "packet":record(packet_raw),"preparer":record(preparer_raw),
        "source_members":25,"metadata_members":len(p["metadata_files"]),
        "python_AST_compile_paths":compiled,"python_AST_compile_count":len(compiled),
        "JSON_parse_paths":json_parsed,"files":rows,
        "actual_python":{"executable":str(executable),"sha256":PYTHON_SHA,"version":sys.version},
        "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "candidate_imports":0,"runtime_identity_calls":0,"math_function_calls":0,
        "qualification_cases":0,"coefficient_calls":0,"model_or_solver_calls":0,
        "old_outputs_modified":0,"automatic_retry":False,
        "wall_seconds":time.monotonic()-START}
    write(ROOT/"STATIC_CHECKS.json",encoded(result))
    inventory={}
    for path in sorted(ROOT.rglob("*")):
        if path.is_file():
            status=path.lstat()
            if not stat.S_ISREG(status.st_mode) or status.st_nlink!=1 or path.is_symlink():
                raise ValueError("Nonplain created member")
            inventory[path.relative_to(ROOT).as_posix()]=record(path.read_bytes())
    write(ROOT/"FILE_MANIFEST.json",encoded({"files":inventory,"scientific_execution":0}))
    output({"passed":True,"root":str(ROOT),"source_members":25,
        "AST_compile_count":len(compiled),"science_manifest":SCIENCE_SHA,
        "executor_manifest":EXECUTOR_SHA,"static_checks":record((ROOT/"STATIC_CHECKS.json").read_bytes()),
        "file_manifest":record((ROOT/"FILE_MANIFEST.json").read_bytes()),
        "scientific_execution":0})
    return 0
try:
    raise SystemExit(main())
except Exception as error:
    failure={"passed":False,"type":type(error).__name__,"message":str(error),
        "traceback":traceback.format_exc(),"scientific_execution":0,"automatic_retry":False}
    if ROOT.is_dir() and not (ROOT/"STATIC_FAILURE.json").exists():
        try:write(ROOT/"STATIC_FAILURE.json",encoded(failure))
        except Exception as retention_error:failure["retention_error"]=repr(retention_error)
    output(failure)
    raise
