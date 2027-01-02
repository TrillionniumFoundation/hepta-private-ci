import ast, hashlib, io, json, os, pathlib, resource, signal, sys, tempfile, time, unittest
root=pathlib.Path(sys.argv[1]); rows=json.loads(sys.argv[2])
work=root.parent
tmp=work/"tmp"; tmp.mkdir(exist_ok=False); tempfile.tempdir=str(tmp)
resource.setrlimit(resource.RLIMIT_CPU,(15,16))
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
start=time.monotonic(); cpu=time.process_time()
checks=[]
for row in rows:
    raw=(root/row["path"]).read_bytes()
    actual={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob":hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()}
    if any(actual[k]!=row[k] for k in actual): raise ValueError("source mismatch: "+row["path"])
    checks.append({"path":row["path"],**actual})
sys.path.insert(0,str(root/"scripts"))
module=__import__("test_codespell_evidence")
suite=unittest.defaultTestLoader.loadTestsFromModule(module)
log=io.StringIO()
result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
after=[]
for row in rows:
    raw=(root/row["path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=row["sha256"]: raise ValueError("post-source mismatch: "+row["path"])
    after.append(row["path"])
report={"schema":"hepta.codespell-transition.local-unit-validation.v1","python":sys.version,"python_executable":sys.executable,"source_bindings":checks,"test_module_sha256":next(r["sha256"] for r in rows if r["path"]=="scripts/test_codespell_evidence.py"),"tests_run":result.testsRun,"failures":[str(t) for t,_ in result.failures],"errors":[str(t) for t,_ in result.errors],"skipped":[str(t) for t,_ in result.skipped],"successful":result.wasSuccessful(),"source_after_unchanged":len(after),"wall_prefix_seconds":time.monotonic()-start,"cpu_prefix_seconds":time.process_time()-cpu,"target_scanner_executed":False,"full_repository_scan_executed":False,"network_calls":0,"model_calls":0}
for name,data in [("UNIT_TESTS.stdout.txt",log.getvalue().encode()),("UNIT_TESTS.RESULT.json",(json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode())]:
    fd=os.open(work/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        view=memoryview(data)
        while view: view=view[os.write(fd,view):]
        os.fsync(fd)
    finally: os.close(fd)
print(log.getvalue(),end="")
print(json.dumps(report,ensure_ascii=False))
raise SystemExit(0 if result.wasSuccessful() else 1)
