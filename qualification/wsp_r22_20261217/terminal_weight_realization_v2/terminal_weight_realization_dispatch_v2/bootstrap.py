"""Create-only source delivery for one frozen terminal-weight realization."""
import hashlib,json,os,stat,sys
from pathlib import Path
ROOT=Path("/home/qian-qi/wsp-r22-terminal-weight-realization-ef7f2d66edc9-v2")
PYTHON=Path("/home/qian-qi/wsp28_native_margin_20261214_5177_v1/host_run_v1/python_install/python/bin/python3.12")
LOCK="8ccd56f89b8fa29a6a7ca187df9590392f27a907682ddc242a2d3b360eb11d95"
MANIFEST="22de704f2c9c4c6dfc39ed3f2d88b1d6697baf962854791bdb4215fd4bd83793"
def need(ok,message):
    if not ok:raise RuntimeError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(b):return {"bytes":len(b),"sha256":sha(b)}
def pairs(items):
    out={}
    for k,v in items:
        need(k not in out,"duplicate JSON key");out[k]=v
    return out
def parse(b):
    return json.loads(b,object_pairs_hook=pairs,
                      parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def create(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    try:
        offset=0
        while offset<len(raw):
            n=os.write(fd,raw[offset:]);need(n>0,"positive create write");offset+=n
        os.fsync(fd)
    finally:os.close(fd)
def main():
    need(not sys.flags.optimize and sys.version_info[:3]==(3,12,16)
         and sys.byteorder=="little","original Python profile")
    need(Path.cwd()==Path("/home/qian-qi"),"bootstrap initial cwd")
    need(Path(sys.executable).resolve()==PYTHON.resolve(),"fixed interpreter path")
    with PYTHON.open("rb") as f:exe=f.read(32*1024*1024+1)
    need(len(exe)<=32*1024*1024 and sha(exe)==
         "869ff4b1d2d51e48d4b8cbba2decabccf5a4dc1c57c3890079dd486070eb6dff",
         "fixed interpreter bytes")
    stdin=sys.stdin.buffer.read(1048577);need(len(stdin)<=1048576,"bounded stdin")
    bundle=parse(stdin)
    actual_source=sys.orig_argv[sys.orig_argv.index("-c")+1].encode()
    need(sha(actual_source)==bundle["bootstrap_sha256"],"exact bootstrap argument bytes")
    texts=bundle["files"];need(type(texts) is dict and len(texts)==23,"complete23 source files")
    files={}
    for name,text in texts.items():
        need(Path(name).name==name and name not in ("",".","..") and type(text) is str,"flat UTF8 source")
        files[name]=text.encode("utf-8")
    need(sum(map(len,files.values()))==208761,"complete source byte count")
    need(sha(files["MANIFEST.json"])==MANIFEST and sha(files["SOURCE_LOCK.json"])==LOCK,
         "frozen source/manifest identity")
    manifest=parse(files["MANIFEST.json"])
    need(set(files)==set(manifest["files"])|{"MANIFEST.json"}
         and all(pin(files[k])==v for k,v in manifest["files"].items()),"every source member pin")
    lock=parse(files["SOURCE_LOCK.json"])
    need(all(pin(files[k])==v for k,v in lock["files"].items()),"all locked run members")
    intent=parse(files["EXECUTION_INTENT.json"])
    protocol=parse(files["PROTOCOL.json"])
    expected_environment={"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1","VECLIB_MAXIMUM_THREADS":"1","BLIS_NUM_THREADS":"1","PYTHONDONTWRITEBYTECODE":"1","PYTHONPATH":"/home/qian-qi/wsp_global_root12_rog_20261215_5177_v1/stage_b_metadata_v2/support:/home/qian-qi/wsp28_native_margin_20261214_5177_v1/host_run_v1/deps"}
    need(intent["environment"]==expected_environment and
         all(os.environ.get(k)==v for k,v in expected_environment.items()),
         "original bound numerical dependency and thread environment")
    need(protocol["execution"]["PYTHONPATH"]==expected_environment["PYTHONPATH"]
         and ":".join(protocol["execution"]["dependency_paths"])==
             expected_environment["PYTHONPATH"],"exact ordered original dependency paths")
    argv=[str(PYTHON),str(ROOT/"source/run_realize.py"),LOCK]
    need(intent["argv"]==argv and intent["cwd"]==str(ROOT)
         and intent["source_lock"]==pin(files["SOURCE_LOCK.json"])
         and intent["idempotency_key"]=="wsp-r22-terminal-weight-realization-ef7f2d66edc9-v2",
         "unchanged execution intent")
    os.umask(0o077)
    ROOT.mkdir(mode=0o700,exist_ok=False)
    syncdir(ROOT.parent)
    create(ROOT/"PREPARATION_STARTED.json",canonical({
        "source_lock":pin(files["SOURCE_LOCK.json"]),"manifest":pin(files["MANIFEST.json"]),
        "stdin":pin(stdin),"bootstrap":pin(actual_source),
        "original_files_writable":False,"production_writes":0}))
    source=ROOT/"source";source.mkdir(mode=0o700,exist_ok=False)
    for name,raw in sorted(files.items()):create(source/name,raw)
    syncdir(source)
    need(set(p.name for p in source.iterdir())==set(files),"complete source roster readback")
    for name,raw in files.items():
        need((source/name).read_bytes()==raw,"full source readback:"+name)
    create(ROOT/"PREPARED.json",canonical({
        "files":{k:pin(v) for k,v in sorted(files.items())},
        "file_count":23,"bytes":208761,"source_lock":pin(files["SOURCE_LOCK.json"]),
        "scientific_entry_not_yet_execed_at_this_marker":True}))
    create(ROOT/"EXECVE_INTENT.json",canonical({
        "argv":argv,"cwd":str(ROOT),"source_lock":pin(files["SOURCE_LOCK.json"]),
        "no_shell":True,"unknown_outcome_requires_original_job_reconciliation":True}))
    syncdir(ROOT)
    print(json.dumps({"stage":"SOURCE_PREPARED_EXECV_NEXT","source_lock":LOCK,
                      "manifest":MANIFEST,"files":23,"bytes":208761}),flush=True)
    os.chdir(ROOT)
    os.execv(str(PYTHON),argv)
if __name__=="__main__":main()
