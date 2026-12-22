"""Observe native bounded-input semantics; no sandbox/process success is simulated."""
import hashlib,importlib,json,os,subprocess,sys,time,traceback,unittest
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-b67-check-bounds-only-native-v1")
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
modules=["test_check_input_bounds"]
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
events=[];counters=[];process_starts=[];sandbox_starts=[];active={"id":None}
bounds_module=importlib.import_module("test_check_input_bounds")
original_outer_init=bounds_module.ReadCounter.__init__
original_inner_init=bounds_module.MeasuredSequence.__init__
original_popen=subprocess.Popen
original_admit=bounds_module.candidate._admit_bubblewrap
def observed_outer_init(self,*args,**kwargs):
    original_outer_init(self,*args,**kwargs)
    need(len(counters)<64,"finite observed counters")
    counters.append({"id":active["id"],"kind":"outer","value":self})
def observed_inner_init(self,*args,**kwargs):
    original_inner_init(self,*args,**kwargs)
    need(len(counters)<64,"finite observed counters")
    counters.append({"id":active["id"],"kind":"inner","value":self})
def forbidden_process_start(*args,**kwargs):
    process_starts.append(active["id"])
    raise AssertionError("B67_04_UNEXPECTED_PROCESS_START")
def forbidden_sandbox_admission(*args,**kwargs):
    sandbox_starts.append(active["id"])
    raise AssertionError("B67_04_UNEXPECTED_SANDBOX_ADMISSION")
bounds_module.ReadCounter.__init__=observed_outer_init
bounds_module.MeasuredSequence.__init__=observed_inner_init
subprocess.Popen=forbidden_process_start
bounds_module.candidate._admit_bubblewrap=forbidden_sandbox_admission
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
    bounds_module.ReadCounter.__init__=original_outer_init
    bounds_module.MeasuredSequence.__init__=original_inner_init
    subprocess.Popen=original_popen
    bounds_module.candidate._admit_bubblewrap=original_admit
observations=[]
for row in counters:
    obj=row["value"]
    detail={"id":row["id"],"kind":row["kind"],"reads":obj.reads,
            "maximum_reads":obj.maximum_reads}
    if row["kind"]=="inner":detail["reported_size"]=obj.reported_size
    observations.append(detail)
report={"schema":"hepta.B67.check-bounds-only.worker-result.v1","label":label,"arm":arm,
        "input_sha256":input_sha,"python_version":sys.version,"selected_test_ids":requested,
        "collected_test_ids":collected,"testsRun":run.testsRun,
        "successes":sum(row["event"]=="success" for row in events),"failures":len(run.failures),
        "errors":len(run.errors),"skips":len(run.skipped),"expected_failures":len(run.expectedFailures),
        "unexpected_successes":len(run.unexpectedSuccesses),"events":events,
        "actual_input_counter_observations":observations,
        "unexpected_process_start_attempts":process_starts,
        "unexpected_sandbox_admission_attempts":sandbox_starts,
        "wasSuccessful":run.wasSuccessful(),"worker_exit_code":0 if run.wasSuccessful() else 1,
        "wall_seconds":time.monotonic()-START,
        "observer":"real finite iterator/Sequence counters retained after unchanged constructors; no iterator method replaced",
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
