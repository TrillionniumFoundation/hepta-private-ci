#!/usr/bin/env python3
"""Qualify the cached normalized endpoint arithmetic; no private model is evaluated."""
import ctypes, hashlib, json, os, pathlib, re, resource, shutil, signal, subprocess, sys, time, traceback
ROOT=pathlib.Path("/home/qian-qi/hepta-runtime-wsp-endpoint-factor-cache-20261202-3fa")
OUT=ROOT/"NATIVE_CONTROLS_V2"
TARGET=pathlib.Path("/home/qian-qi/hepta-runtime-wsp-firstexit-20261201-3fa-target")
COMMIT="1ab43bf67cc1e8008422a1b243cb91b3712603f7"
TREE="3aaee2a4dd619b1bccfcb15b92acc3336970f693"
LIMIT=2390.
LOADER=("LD_LIBRARY_PATH","LD_PRELOAD","LD_AUDIT","GLIBC_TUNABLES")
START=time.monotonic()
CPU0=resource.getrusage(resource.RUSAGE_SELF)
CHILD0=resource.getrusage(resource.RUSAGE_CHILDREN)
RECORDS=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def enc(v):return (json.dumps(v,sort_keys=True,allow_nan=False,separators=(",",":"))+"\n").encode()
def put(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def dump(path,v):put(path,enc(v))
def check():
    left=LIMIT-(time.monotonic()-START)
    if left<=5:raise TimeoutError("no budget for bounded compiler cleanup")
    return left
def absent(pid):
    try:os.killpg(pid,0);return False
    except ProcessLookupError:return True
def command(name,argv,env,timeout=900):
    left=check()
    dump(OUT/(name+".REQUESTED.json"),{"name":name,"argv":argv,"cwd":str(ROOT),"source_commit":COMMIT})
    t=time.monotonic();p=None;error=None;cleanup=None
    a=resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        with (OUT/(name+".stdout")).open("xb") as out,(OUT/(name+".stderr")).open("xb") as err:
            p=subprocess.Popen(argv,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
            p.wait(timeout=min(timeout,left-5))
        if p.returncode!=0:raise RuntimeError(name+" exit "+str(p.returncode))
        if not absent(p.pid):raise RuntimeError(name+" left an owned process group")
    except BaseException as e:
        error={"type":type(e).__name__,"message":str(e)}
        if p is not None:
            if not absent(p.pid):
                try:os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError:pass
            end=min(START+LIMIT,time.monotonic()+5)
            try:p.wait(timeout=max(0,end-time.monotonic()))
            except subprocess.TimeoutExpired:pass
            while not absent(p.pid) and time.monotonic()<end:time.sleep(.01)
            cleanup={"leader_reaped":p.poll() is not None,"process_group_disappeared":absent(p.pid)}
    b=resource.getrusage(resource.RUSAGE_CHILDREN)
    r={"name":name,"argv":argv,"exit_code":None if p is None else p.returncode,
       "error":error,"cleanup":cleanup,"wall_seconds":time.monotonic()-t,
       "child_cpu_seconds":(b.ru_utime+b.ru_stime)-(a.ru_utime+a.ru_stime)}
    RECORDS.append(r);dump(OUT/(name+".RESULT.json"),r)
    if error:raise RuntimeError(name+" failed; complete prefix retained")
def hash_file(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def verify(expected):
    bad=[]
    for name,wanted in expected.items():
        path=ROOT/name
        if path.is_symlink() or not path.is_file() or blob(path.read_bytes())!=wanted:bad.append(name)
    return bad
def identity():
    src=(ROOT/"src/mcp/weight_semantic/policy_endpoint_cache.rs").read_text()
    block=src.split("let sources:",1)[1].split("];",1)[0]
    pairs=re.findall(r'\(\s*"([^"]+)",\s*include_bytes!\("([^"]+)"\)',block)
    assert len(pairs)==7
    h=hashlib.sha256(b"hepta.normalized-endpoint-cache.compiled-source.v1\0")
    for name,relative in pairs:
        raw=(ROOT/"src/mcp/weight_semantic"/relative).read_bytes()
        h.update(len(name.encode()).to_bytes(8,"little"));h.update(name.encode())
        h.update(len(raw).to_bytes(8,"little"));h.update(raw)
    return h.hexdigest()
def main():
    os.umask(0o077)
    OUT.mkdir(mode=0o700)
    expected={}
    result={"schema":"hepta.endpoint-cache.native-controls.v1","source_commit":COMMIT,"source_tree":TREE,
            "new_private_model_forwards":0,"new_private_artifacts":0,"new_policy_dp":0,"build_kind":"release"}
    try:
        expected=json.loads((ROOT/"EXPECTED_PREFORMAT_GIT_BLOBS.json").read_bytes())
        expected.update({"examples/weight-endpoint-cache-research.rs":"75121e0243eaa9c1f8f344513e6415e76b1bde9b","src/mcp/weight_semantic/policy_endpoint_cache.rs":"74af1f457ef02c46b00c58cf17deccbc626abd58","src/mcp/weight_semantic/policy_endpoint_cache_tests.rs":"08d4a57e0b409cfa90ba0316fedbc3597dae689b"})
        expected["src/mcp/weight_semantic.rs"]="15b70a9566a7073bb0fcb4160f5815b4ac9d1fe6"
        assert len(expected)==5603 and not verify(expected)
        source_raw=enc({"source_commit":COMMIT,"source_tree":TREE,"expected_git_blobs":expected,"source_count":len(expected)})
        put(OUT/"SOURCE_SEAL.json",source_raw)
        put(OUT/"BUILD_DRIVER.py",pathlib.Path(__file__).read_bytes())
        impl=identity()
        dump(OUT/"SOURCE_IMPLEMENTATION_IDENTITY.json",{"implementation_sha256":impl,"closure_files":7})
        assert all(os.environ.get(k) is None for k in LOADER)
        assert ctypes.CDLL(None).fegetround()==0
        env=dict(os.environ)
        env.update({"CARGO_TARGET_DIR":str(TARGET),"CARGO_BUILD_JOBS":"4","CARGO_INCREMENTAL":"0",
                    "RUSTFLAGS":"","CARGO_ENCODED_RUSTFLAGS":"","CARGO_TERM_COLOR":"never"})
        cargo="/home/qian-qi/.cargo/bin/cargo"
        command("fmt",[cargo,"+1.95.0","fmt","--all","--","--check"],env,30)
        for name,feature in (("all","--all-features"),("minimal","--no-default-features")):
            command("clippy_"+name,[cargo,"+1.95.0","clippy","--locked","--offline","--example","weight-endpoint-cache-research",feature,"--","-D","warnings"],env,600)
            command("tests_"+name,[cargo,"+1.95.0","nextest","run","--locked","--offline","--lib",feature,"-E","test(policy_normalized::cache::tests)","--test-threads","1","--retries","0","--no-fail-fast"],env,800)
        command("build_example",[cargo,"+1.95.0","build","--locked","--offline","--release","--all-features","--example","weight-endpoint-cache-research"],env,900)
        (OUT/"bin").mkdir(mode=0o700)
        binary=OUT/"bin/weight-endpoint-cache-research.source-bound.release"
        shutil.copyfile(TARGET/"release/examples/weight-endpoint-cache-research",binary)
        os.chmod(binary,0o500)
        command("identity",[str(binary),"--implementation-sha256"],env,10)
        assert (OUT/"identity.stdout").read_text().strip()==impl
        command("ldd",["/usr/bin/ldd",str(binary)],env,10)
        command("rustc",["/home/qian-qi/.cargo/bin/rustc","+1.95.0","--version","--verbose"],env,10)
        command("cargo",[cargo,"+1.95.0","--version"],env,10)
        libs={}
        for value in re.findall(r"(/[^\s()]+)",(OUT/"ldd.stdout").read_text()):
            path=pathlib.Path(value).resolve()
            if path.is_file():libs[str(path)]={"path":str(path),"bytes":path.stat().st_size,"sha256":hash_file(path)}
        assert len(libs)==4
        drift=verify(expected)
        assert not drift
        receipt={"schema":"hepta.endpoint-cache.bound-research-binary.v1","source_commit":COMMIT,"source_tree":TREE,
                 "binary":str(binary),"binary_bytes":binary.stat().st_size,"binary_sha256":hash_file(binary),
                 "build_kind":"release","formal_release_binary_claimed":False,
                 "implementation_sha256":impl,"source_seal_sha256":sha(source_raw),
                 "cargo_lock_sha256":hash_file(ROOT/"Cargo.lock"),
                 "libraries":list(libs.values()),"kernel_boot_id":pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                 "uname":list(os.uname()),"libc":list(__import__("platform").libc_ver()),
                 "loader_environment":{k:os.environ.get(k) for k in LOADER},"fegetround":0,
                 "rustc_verbose":(OUT/"rustc.stdout").read_text(),"cargo_version":(OUT/"cargo.stdout").read_text(),
                 "explicit_build_environment":{k:env[k] for k in ("CARGO_TARGET_DIR","CARGO_BUILD_JOBS","CARGO_INCREMENTAL","RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS")},
                 "new_private_model_forwards":0,"new_private_artifacts":0}
        dump(OUT/"BINARY_RUNTIME_RECEIPT.json",receipt)
        result["success"]=True
    except BaseException as error:
        result.update({"success":False,"error_type":type(error).__name__,"error":str(error),"traceback":traceback.format_exc()})
    result["source_drift"]=verify(expected) if expected else ["no complete source seal"]
    result["records"]=RECORDS
    a=resource.getrusage(resource.RUSAGE_SELF);b=resource.getrusage(resource.RUSAGE_CHILDREN)
    result["self_cpu_seconds"]=(a.ru_utime+a.ru_stime)-(CPU0.ru_utime+CPU0.ru_stime)
    result["child_cpu_seconds"]=(b.ru_utime+b.ru_stime)-(CHILD0.ru_utime+CHILD0.ru_stime)
    result["wall_seconds"]=time.monotonic()-START
    result["files"]={}
    for path in sorted(OUT.rglob("*")):
        if path.is_file():result["files"][str(path.relative_to(OUT))]={"bytes":path.stat().st_size,"sha256":hash_file(path)}
    dump(OUT/"RESULT.json",result);print(json.dumps(result),flush=True)
    return 0 if result["success"] and not result["source_drift"] else 2
if __name__=="__main__":sys.exit(main())
