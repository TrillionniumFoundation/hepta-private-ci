"""Bounded actual Host protocol qualification; FakeBackend is never HIA/model evidence."""
import hashlib, importlib.util, io, json, os, resource, stat, sys, tempfile, time, traceback, unittest
from pathlib import Path
SOURCE = Path("/home/qian-qi/.cache/ndu-hia-f64-continuation-owner-282018167c22-v1")
ROOT = SOURCE / "host_qualification_v1/execution_v1"
START, CPU = time.monotonic(), time.process_time()
def need(ok, message):
    if not ok: raise RuntimeError(message)
def guard():
    need(time.monotonic()-START < 25, "PROGRAM_DEADLINE")
def identity(path, cap=1048576):
    guard()
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_size<=cap, "REGULAR_BOUNDED_FILE")
    raw=path.read_bytes(); after=path.lstat()
    need(len(raw)==before.st_size and all(getattr(before,k)==getattr(after,k)
         for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")), "FILE_CHANGED")
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def put(name,value):
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(raw)<=8388608,"RESULT_BYTES")
    with (ROOT/name).open("xb") as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
    need((ROOT/name).read_bytes()==raw,"DURABLE_READBACK")
    return {"path":str(ROOT/name),**identity(ROOT/name,8388608)}
class Observed(unittest.TextTestResult):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.events=[]
    def addSuccess(self,test):
        super().addSuccess(test);self.events.append({"method":test.id(),"kind":"method","status":"passed"})
    def addFailure(self,test,error):
        super().addFailure(test,error);self.events.append({"method":test.id(),"kind":"method","status":"failed"})
    def addError(self,test,error):
        super().addError(test,error);self.events.append({"method":test.id(),"kind":"method","status":"error"})
    def addSubTest(self,test,subtest,error):
        super().addSubTest(test,subtest,error)
        self.events.append({"method":test.id(),"case":str(subtest),"kind":"subtest",
                            "status":"passed" if error is None else "failed"})
plan=json.load(sys.stdin)
need(__debug__ and sys.flags.isolated==1 and sys.flags.no_site==1,"ISOLATED_NONOPTIMIZED_PYTHON_REQUIRED")
need(plan["schema"]=="ndu.hia.host-qualification.plan.v1" and plan["source_root"]==str(SOURCE)
     and plan["owned_root"]==str(ROOT),"FIXED_PLAN")
need(identity(Path(__file__))==plan["driver"],"DRIVER_PIN")
need(not ROOT.exists() and ROOT.parent.resolve(strict=True)==ROOT.parent,"FRESH_OWNED_ROOT")
ROOT.mkdir(mode=0o700)
resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
resource.setrlimit(resource.RLIMIT_CPU,(20,20))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
evidence={"source_before":{},"source_after":{}}
failure=None; test_result=None; stream=io.StringIO(); passed=False
try:
    need(len(plan["sources"])==20,"SOURCE_COUNT")
    need(len({p["name"] for p in plan["sources"]})==20,"UNIQUE_SOURCES")
    for pin in plan["sources"]:
        relative=Path(pin["name"])
        need(not relative.is_absolute() and ".." not in relative.parts,"RELATIVE_SOURCE")
        got=identity(SOURCE/relative)
        need(got=={k:pin[k] for k in ("bytes","sha256")},"SOURCE_PIN:"+str(relative))
        evidence["source_before"][str(relative)]=got
    evidence["runtime"]={"executable":sys.executable,"version":list(sys.version_info[:3]),
                         "isolated":sys.flags.isolated,"no_site":sys.flags.no_site,"optimize":sys.flags.optimize}
    put("RESERVATION.json",{"plan":plan,"source_before":evidence["source_before"],
        "max_host_methods":13,"max_expanded_scenarios":20,"model_calls":0,
        "HIA_calls":0,"Native_calls":0,"scope":"fresh temporary SQLite with explicit synthetic FakeBackend"})
    scratch=ROOT/"temporary";scratch.mkdir(mode=0o700);tempfile.tempdir=str(scratch)
    paths=[SOURCE/"source_v1",SOURCE/"references"]
    sys.path[:0]=[str(p) for p in paths]
    spec=importlib.util.spec_from_file_location("ndu_host_qualification",SOURCE/"qualification_v1/test_owner_contract.py")
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    for name,relative in (("owner_metadata_v2","references/owner_metadata_v2.py"),("word_patch","references/word_patch.py"),
        ("bias_owner","source_v1/bias_owner.py"),("host_backend","source_v1/host_backend.py"),
        ("owner_lock","source_v1/owner_lock.py"),("word_ledger","source_v1/word_ledger.py")):
        need(Path(sys.modules[name].__file__).resolve()==SOURCE/relative,"IMPORTED_SOURCE:"+name)
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(module.OwnerCases)
    need(suite.countTestCases()==13,"FIXED_METHOD_COUNT")
    guard()
    test_result=unittest.TextTestRunner(stream=stream,verbosity=2,resultclass=Observed).run(suite)
    guard()
    evidence["tests"]={"methods_run":test_result.testsRun,"failures":len(test_result.failures),
        "errors":len(test_result.errors),"skipped":len(test_result.skipped),"events":test_result.events,
        "subtest_events":sum(row["kind"]=="subtest" for row in test_result.events)}
    evidence["expanded_scenarios"]=test_result.testsRun-2+evidence["tests"]["subtest_events"]
    need(test_result.testsRun==13 and test_result.wasSuccessful() and not test_result.skipped
         and evidence["tests"]["subtest_events"]==9 and evidence["expanded_scenarios"]==20,"ACTUAL_HOST_CASES")
    passed=True
except BaseException as error:
    failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
finally:
    try:
        for pin in plan["sources"]:
            evidence["source_after"][pin["name"]]=identity(SOURCE/pin["name"])
        need(evidence["source_before"]==evidence["source_after"],"SOURCES_CHANGED")
        guard()
    except BaseException as error:
        passed=False
        evidence["postcondition_failure"]={"type":type(error).__name__,"message":str(error)}
    log=stream.getvalue().encode()
    need(len(log)<=1048576,"TEST_LOG_LIMIT")
    with (ROOT/"unittest.stdout").open("xb") as handle:
        handle.write(log);handle.flush();os.fsync(handle.fileno())
    result={"schema":"ndu.hia.host-qualification.actual.v1","passed":passed,"failure":failure,
        "evidence":evidence,"source_commit":plan["source_commit"],
        "test_log":identity(ROOT/"unittest.stdout"),"new_HIA_calls":0,"new_Native_calls":0,
        "new_model_calls":0,"synthetic_quality_only":True,"actual_HIA_qualification":False,
        "outer_H_terminal_still_required":True,"production_adoption":False,
        "usage":{"wall_seconds":time.monotonic()-START,"cpu_seconds":time.process_time()-CPU,
                 "peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    pin=put("RESULT.json",result);guard()
    print(json.dumps({"passed":passed,"result":pin,"host_methods":None if test_result is None else test_result.testsRun,
        "expanded_scenarios":evidence.get("expanded_scenarios"),"HIA_calls":0,"model_calls":0},sort_keys=True),flush=True)
sys.exit(0 if passed else 1)
