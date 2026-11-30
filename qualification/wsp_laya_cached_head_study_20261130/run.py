"""Source-first offline entry for one explicitly frozen CPU study."""
import hashlib,json,os,pathlib,resource,sys,time

def raw_file(path,maximum):
    p=pathlib.Path(path)
    if not p.is_absolute() or p.resolve()!=p or p.is_symlink():
        raise ValueError("canonical source/request path")
    raw=p.read_bytes()
    if len(raw)>maximum:raise ValueError("source/request size ceiling")
    return raw

def main():
    if len(sys.argv)!=5:raise ValueError("protocol path/hash, private inputs, create-only output")
    root=pathlib.Path(__file__).resolve().parent
    protocol_raw=raw_file(sys.argv[1],256<<10)
    if hashlib.sha256(protocol_raw).hexdigest()!=sys.argv[2]:
        raise ValueError("whole execution protocol hash")
    p=json.loads(protocol_raw)
    if p["schema"]!="hepta-laya-cached-head-study-protocol-v1" or p["status"]!="FROZEN_FOR_ONE_CPU_STUDY":
        raise ValueError("unqualified or draft original-study protocol")
    if pathlib.Path(sys.argv[1]).resolve().parent!=root:
        raise ValueError("protocol from same source closure")
    checked={}
    for name,pin in p["source_files"].items():
        rel=pathlib.PurePosixPath(name)
        if rel.is_absolute() or ".." in rel.parts or "\\" in name:
            raise ValueError("relative source closure")
        data=raw_file(str(root/rel),256<<10)
        if len(data)!=pin["bytes"] or hashlib.sha256(data).hexdigest()!=pin["sha256"]:
            raise ValueError("whole source changed: "+name)
        checked[name]=pin
    env=p["environment"]
    if any(os.environ.get(k)!=v for k,v in env.items()):
        raise ValueError("frozen process environment")
    if sorted(os.sched_getaffinity(0))!=[2,3]:
        raise ValueError("two declared CPU affinity slots")
    if p["arms_per_renderer"]!=["KEEP","DIRECT_LAST_ROW","GD_PROXY_64",
            "ADAMW_LAST_ROW_64","ADAMW_PRICE_64","GAUGE_ADAMW_LAST_ROW_64"]:
        raise ValueError("frozen original comparison arms")
    import importlib.metadata
    versions={name:importlib.metadata.version(name) for name in p["package_versions"]}
    if versions!=p["package_versions"]:raise ValueError("actual dependency versions changed")
    # Fail closed for Python-level network/process launches during import and study.
    # This is an offline-source policy, not a kernel network-sandbox certificate.
    denied=("socket.connect","socket.bind","socket.getaddrinfo","subprocess.Popen",
            "os.system","os.posix_spawn","os.fork","pty.spawn")
    def audit(event,args):
        if event in denied:raise RuntimeError("OFFLINE_STUDY_DENIED:"+event)
    sys.addaudithook(audit)
    # A different Python/NumPy capsule needs its own seven mathematical controls.
    # This happens before any actual original checkpoint/dataset read.
    started=time.monotonic();cpu=time.process_time()
    import unittest
    from test_direct_math import Controls
    tests=unittest.defaultTestLoader.loadTestsFromTestCase(Controls)
    qualification=unittest.TextTestRunner(verbosity=2).run(tests)
    if qualification.testsRun!=7 or not qualification.wasSuccessful():
        raise ArithmeticError("current CPU numeric capsule controls")
    print(json.dumps({"phase":"CPU_NUMERIC_CAPSULE_QUALIFIED","tests":7,
        "self_cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-started,
        "original_model_reads":0,"original_dataset_reads":0,"versions":versions}),flush=True)
    inputs=json.loads(raw_file(sys.argv[3],64<<10))
    from study import execute
    result=execute(p,inputs,sys.argv[4])
    return 0 if result["status"]=="COMPLETE_HISTORICAL_CPU_DIAGNOSTIC" else 1

if __name__=="__main__":
    os.umask(0o077)
    raise SystemExit(main())
