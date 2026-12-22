"""Observe fixed real B67 capture tests without fabricating child outcomes."""
import hashlib,importlib,json,os,subprocess,sys,time,traceback,unittest
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-b67-capture-only-native-v1")
SCOPE="tools/hepta-engineering-control"
def need(ok,why):
    if not ok:raise ValueError(why)
def pin(raw):
    git=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0")
    git.update(raw)
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob":git.hexdigest()}
def canonical(value):return (json.dumps(value,indent=2,sort_keys=True,ensure_ascii=True)+"\n").encode()
need(len(sys.argv)==4 and sys.argv[1]==str(ROOT),"fixed worker arguments")
label,input_sha=sys.argv[2:]
need(label in ("old_positive","old_negative","after"),"fixed label")
raw=(ROOT/"INPUT.json").read_bytes()
need(len(raw)<=256*1024 and pin(raw)["sha256"]==input_sha,"whole input")
cfg=json.loads(raw);plan=cfg["plans"][label];arm="after" if label=="after" else "control"
for row in cfg["expected_sources"][arm]:
    path=ROOT/arm/row["path"]
    need(path.is_file() and not path.is_symlink(),"ordinary source")
    need(pin(path.read_bytes())=={key:row[key] for key in ("bytes","sha256","git_blob")},"source identity")
sys.path.insert(0,str(ROOT/arm/SCOPE))
modules=["test_git_capture_bounds"]+(["test_process_capture_ownership"] if arm=="after" else [])
def flatten(suite):
    for value in suite:
        if isinstance(value,unittest.TestSuite):yield from flatten(value)
        else:yield value
collected=sorted(test.id() for name in modules for test in flatten(
    unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name))))
need(collected==cfg["all_ids"][arm],"exact complete test collection")
requested=plan["tests"]
suite=unittest.defaultTestLoader.loadTestsFromNames(requested)
need([test.id() for test in flatten(suite)]==requested,"exact selected native tests")
events=[];peaks=[];runs=[];active={"id":None}
import tracemalloc
original_peak=tracemalloc.get_traced_memory
original_run=subprocess.run
def observed_peak():
    value=original_peak()
    peaks.append({"id":active["id"],"current":value[0],"peak":value[1]})
    return value
def observed_run(*args,**kwargs):
    value=original_run(*args,**kwargs)
    row={"id":active["id"],"returncode":value.returncode}
    for stream in ("stdout","stderr"):
        output=getattr(value,stream)
        row[stream+"_type"]=type(output).__name__
        if isinstance(output,(str,bytes)):
            raw=output.encode() if isinstance(output,str) else output
            row[stream]=pin(raw)
            if len(raw)<=4096:row[stream+"_small_text"]=raw.decode("utf-8","replace")
        else:row[stream]=None
    runs.append(row)
    return value
tracemalloc.get_traced_memory=observed_peak
subprocess.run=observed_run
class RecordingResult(unittest.TextTestResult):
    def startTest(self, test):
        active["id"] = test.id()
        events.append({"event": "start", "id": test.id()})
        super().startTest(test)

    def stopTest(self, test):
        events.append({"event": "stop", "id": test.id()})
        super().stopTest(test)

    def addSuccess(self, test):
        events.append({"event": "success", "id": test.id()})
        super().addSuccess(test)

    def addFailure(self, test, error):
        events.append({"event": "failure", "id": test.id(), "exception_type": error[0].__name__,
                       "exception_message": str(error[1]),
                       "traceback": "".join(traceback.format_exception(*error))})
        super().addFailure(test, error)

    def addError(self, test, error):
        events.append({"event": "error", "id": test.id(), "exception_type": error[0].__name__,
                       "exception_message": str(error[1]),
                       "traceback": "".join(traceback.format_exception(*error))})
        super().addError(test, error)

    def addSkip(self, test, reason):
        events.append({"event": "skip", "id": test.id(), "reason": reason})
        super().addSkip(test, reason)

    def addExpectedFailure(self, test, error):
        events.append({"event": "expected_failure", "id": test.id(), "exception_type": error[0].__name__})
        super().addExpectedFailure(test, error)

    def addUnexpectedSuccess(self, test):
        events.append({"event": "unexpected_success", "id": test.id()})
        super().addUnexpectedSuccess(test)

    def addSubTest(self, test, subtest, error):
        record = {"event": "subtest", "id": test.id(), "subtest_id": subtest.id(), "successful": error is None}
        if error is not None:
            record.update(exception_type=error[0].__name__, exception_message=str(error[1]),
                          traceback="".join(traceback.format_exception(*error)))
        events.append(record)
        super().addSubTest(test, subtest, error)


try:
    run=unittest.TextTestRunner(stream=sys.stderr,verbosity=2,resultclass=RecordingResult).run(suite)
finally:
    tracemalloc.get_traced_memory=original_peak
    subprocess.run=original_run
report={"schema":"hepta.B67.capture-only.worker-result.v1","label":label,"arm":arm,
        "input_sha256":input_sha,"python_version":sys.version,"selected_test_ids":requested,
        "collected_test_ids":collected,"testsRun":run.testsRun,
        "successes":sum(row["event"]=="success" for row in events),"failures":len(run.failures),
        "errors":len(run.errors),"skips":len(run.skipped),"expected_failures":len(run.expectedFailures),
        "unexpected_successes":len(run.unexpectedSuccesses),"events":events,
        "actual_tracemalloc":peaks,"actual_completed_runs":runs,
        "wasSuccessful":run.wasSuccessful(),"worker_exit_code":0 if run.wasSuccessful() else 1,
        "wall_seconds":time.monotonic()-START,
        "observer":"real tracemalloc getter and real subprocess.run return values only; unchanged returned objects",
        "no_strong_sandbox_claim":True}
body=canonical(report)
need(len(body)<=2*1024*1024,"bounded full report")
path=ROOT/(label+".RESULT.json")
with path.open("xb") as handle:
    handle.write(body);handle.flush();os.fsync(handle.fileno())
need(path.read_bytes()==body,"full report readback")
print(json.dumps({"label":label,"report":pin(body),"testsRun":run.testsRun,
                  "wasSuccessful":run.wasSuccessful()},sort_keys=True),flush=True)
sys.exit(report["worker_exit_code"])
