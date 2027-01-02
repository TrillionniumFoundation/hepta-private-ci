"""One local stdlib/key-file observation. No audit modules or data are read."""
import time
START=time.monotonic()
import sys,os,json,hashlib,stat,resource,signal,importlib,importlib.util,subprocess
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
signal.alarm(10)
ROOT=Path("/workspace/scratch/bd719729a748/shadow_artifacts/primary12_saved_kkt_local_v1")
ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
def identity(p):
    p=Path(p).resolve(strict=True)
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        assert stat.S_ISREG(a.st_mode) and 0<=a.st_size<=64<<20
        h=hashlib.sha256();n=0
        while True:
            b=os.read(fd,1<<20)
            if not b:break
            n+=len(b);h.update(b)
        z=os.fstat(fd)
        assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and n==a.st_size
        return {"path":str(p),"bytes":n,"sha256":h.hexdigest()}
    finally:os.close(fd)
stdlib_names=("argparse","fractions","decimal","numbers","re","json","zipfile",
 "hashlib","traceback","types","signal","resource","stat","struct","math","io",
 "importlib.abc","importlib.util","encodings.ascii","encodings.latin_1","encodings.cp437")
for n in stdlib_names:importlib.import_module(n)
assert not any(n in sys.modules for n in ("numpy","scipy","torch","hepta"))
files={Path(sys.executable).resolve(strict=True),Path("/usr/bin/timeout").resolve(strict=True)}
origins={};frozen=[]
for n,m in tuple(sys.modules.items()):
    s=getattr(m,"__spec__",None);origin=getattr(s,"origin",None)
    if origin in ("built-in","frozen"):frozen.append(n)
    p=getattr(m,"__file__",None)
    if p and Path(p).is_file():
        q=Path(p).resolve(strict=True)
        if str(q).startswith(str(Path(sys.base_prefix).resolve())+"/"):
            files.add(q);origins[n]=str(q)
base=Path(sys.base_prefix)/"lib/python3.12"
for folder in ("encodings","re","json","zipfile"):
    for p in (base/folder).rglob("*.py"):files.add(p.resolve(strict=True))
mapped=[]
for line in Path("/proc/self/maps").read_text().splitlines():
    fields=line.split()
    if len(fields)>=6 and fields[-1].startswith("/") and "(deleted)" not in fields:
        p=Path(fields[-1])
        if p.is_file():
            q=p.resolve(strict=True);files.add(q);mapped.append(str(q))
rows=[identity(p) for p in sorted(files)]
assert len(rows)<=512 and sum(x["bytes"] for x in rows)<=64<<20
v=subprocess.run(["/usr/bin/timeout","--version"],check=True,capture_output=True,timeout=2)
assert b"GNU coreutils" in v.stdout and len(v.stdout)<=4096
out={"schema":"hepta.primary12-hcsn.local-runtime-observation.v1",
 "python_version":sys.version,"version_info":list(sys.version_info[:3]),
 "nominal_executable":sys.executable,"regular_executable":str(Path(sys.executable).resolve(strict=True)),
 "nominal_executable_leaf_symlink":os.readlink(sys.executable) if Path(sys.executable).is_symlink() else None,
 "platform":sys.platform,"byteorder":sys.byteorder,"machine":os.uname().machine,
 "startup_flags":{"isolated":sys.flags.isolated,"dont_write_bytecode":sys.flags.dont_write_bytecode,"optimize":sys.flags.optimize},
 "startup_sys_path":list(sys.path),"runtime_key_files":rows,"runtime_key_file_count":len(rows),
 "runtime_key_file_bytes":sum(x["bytes"] for x in rows),"observed_stdlib_module_origins":origins,
 "frozen_or_builtin_modules":sorted(frozen),"observed_mapped_regular_files":sorted(set(mapped)),
 "timeout_version_stdout":v.stdout.decode(),"timeout_version_stderr":v.stderr.decode(),"metadata_subprocesses":1,
 "runtime_scope":"Key files, observed stdlib modules, selected package source files and mapped regular libraries; not a complete OS/kernel/filesystem closure.",
 "stdlib_import_initialization_internal_RNG_exhaustively_instrumented":False,
 "target_modules_imported":0,"target_arithmetic_calls":0,"private_input_reads":0,"H_calls":0,
 "elapsed_before_snapshot_fsync":time.monotonic()-START,"audit_execution_admitted":False}
raw=(json.dumps(out,ensure_ascii=False,indent=2)+"\n").encode()
p=ROOT/"RUNTIME_OBSERVATION.json"
with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
assert p.read_bytes()==raw
fd=os.open(ROOT,os.O_DIRECTORY);os.fsync(fd);os.close(fd)
print(json.dumps({"path":str(p),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
 "runtime_files":len(rows),"runtime_bytes":sum(x["bytes"] for x in rows),
 "target_calls":0,"private_input_reads":0,"metadata_subprocesses":1}))
