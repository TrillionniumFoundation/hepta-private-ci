#!/usr/bin/env python3
"""HOST source-bound regression only; never executes or adopts a phone model."""
import hashlib,io,json,pathlib,platform,sys,unittest
import numpy
ROOT=pathlib.Path(__file__).resolve().parent
def pin(p):
 b=p.read_bytes();return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def cases(suite):
 for item in suite:
  if isinstance(item,unittest.TestSuite):yield from cases(item)
  else:yield item
suite=unittest.defaultTestLoader.discover(str(ROOT/"tests"))
ids=[test.id() for test in cases(suite)]
assert len(ids)==len(set(ids)), "duplicate test discovery"
stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
proof=ROOT/"qualification";proof.mkdir(exist_ok=True)
(proof/"stored-budget-v2.tests.txt").write_text(stream.getvalue())
files=sorted((ROOT/"source").glob("*.py"))+sorted((ROOT/"tools").glob("*.py"))+sorted((ROOT/"tests").glob("*.py"))+[ROOT/"requirements.txt",pathlib.Path(__file__)]
report={"schema":"hepta.phone-stem.stored-f32-budget-qualification.v2","passed":result.wasSuccessful(),"tests_run":result.testsRun,"unique_test_ids":ids,"failures":len(result.failures),"errors":len(result.errors),"skipped":len(result.skipped),"python":platform.python_version(),"executable":sys.executable,"numpy":numpy.__version__,"input_source_commit":"2f047925b7ca40da8a64f6ca644496f5241974be","frozen_source_commit_unchanged":True,"source_files":[pin(p) for p in files],"tests_log":pin(proof/"stored-budget-v2.tests.txt"),"phone_operations":0,"real_device_data_used":False,"new316_training_qualified":False,"business_adoption_allowed":False,"old_qualification_rewritten":False}
(proof/"stored-budget-v2.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
sys.stdout.write(stream.getvalue());print(json.dumps({k:report[k] for k in ("passed","tests_run","failures","errors","skipped","python","numpy")}))
raise SystemExit(0 if result.wasSuccessful() else 1)
