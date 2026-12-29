import hashlib, json, pathlib, subprocess, sys
ROOT=pathlib.Path("/dev/shm/ndu_r346_report_snapshot_282018_v1")
EXPECTED={"session.after.py":"b6ebb27539645ff0d0f676604d231aab5542367ced938f4aeabea09862e9a693","session.before.py":"ac185c0a77e6e942e1d818c476b2ad69da27eea93a3b1fc2412524891cd842a6","test_report_snapshot.py":"44c7edf5f2037a242681bb8be8652dc355d8b5bf26b2add7c0daf5a832cb2d23"}
for name,digest in EXPECTED.items():
    if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
        raise RuntimeError("fixed source identity mismatch: "+name)
rows=[]
for label,name,wanted in (("before","session.before.py",1),("after","session.after.py",0)):
    argv=[sys.executable,"-I","-B",str(ROOT/"test_report_snapshot.py"),str(ROOT/name)]
    result=subprocess.run(argv,cwd=ROOT,capture_output=True,timeout=10)
    for stream in ("stdout","stderr"):
        raw=getattr(result,stream)
        if len(raw)>65536:
            raise RuntimeError("metadata test log exceeded fixed cap")
        with (ROOT/(label+"."+stream)).open("xb") as handle:
            handle.write(raw)
    parsed=json.loads(result.stdout)
    row={"label":label,"source":name,"argv":argv,"returncode":result.returncode,
         "expected_returncode":wanted,"result":parsed,
         "stdout_sha256":hashlib.sha256(result.stdout).hexdigest(),
         "stderr_sha256":hashlib.sha256(result.stderr).hexdigest(),
         "stdout_bytes":len(result.stdout),"stderr_bytes":len(result.stderr)}
    rows.append(row)
    if result.returncode!=wanted or parsed["tests_run"]!=2 or parsed["errors"]!=0:
        raise RuntimeError("unexpected metadata regression result")
    if parsed["torch_imported"] or any(parsed[k] for k in ("model_forward","model_backward","native_calls")):
        raise RuntimeError("metadata-only boundary")
    if label=="before" and parsed["failures"]!=2:
        raise RuntimeError("original method did not expose both expected aliases")
    if label=="after" and (parsed["failures"]!=0 or not parsed["passed"]):
        raise RuntimeError("successor alias regression failed")
receipt={"schema":"ndu.report-snapshot.metadata-actual.v1","source_blob":"bd50d243175b149b9f49e3935266d2e7c12e9291",
         "source_pins":EXPECTED,"rows":rows,"complete":True,
         "new_model_forward":0,"new_model_backward":0,"new_native_calls":0,
         "qualified_old_numerics_rerun":False,"first_failure_preserved":True}
with (ROOT/"METADATA_RESULT.json").open("x") as handle:
    json.dump(receipt,handle,sort_keys=True,indent=2);handle.write("\n")
print(json.dumps(receipt,sort_keys=True))
