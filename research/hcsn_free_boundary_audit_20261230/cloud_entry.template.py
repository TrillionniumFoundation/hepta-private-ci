import os,sys,json,hashlib,time,runpy,unittest
from pathlib import Path
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
sys.dont_write_bytecode=True
started=time.perf_counter()
work=Path.cwd()/"hcsn_work"
work.mkdir(exist_ok=False)
FILES=__FILES__
for name,content in FILES.items():
 path=work/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(content)
sys.path.insert(0,str(work))
flow=work/"tools/hcsn/parameter_flow_20261230"
sys.path.insert(0,str(flow))
runpy.run_path(str(flow/"verify.py"),run_name="__main__")
sys.path.remove(str(flow))
from tools.hcsn.replayed_feature_edit_20261230.qualify import qualify
edit=qualify()
suite=unittest.defaultTestLoader.loadTestsFromName("tools.hcsn.replayed_feature_edit_20261230.test_editor")
checks=unittest.TextTestRunner(verbosity=2).run(suite)
parameter_flow=json.loads((flow/"results.json").read_text())
result={"schema":"hepta.hcsn.cloud-crosscheck.v1","source_repository":"TrillionniumFoundation/hepta-private-ci","old_source_commit":"6d341283fb8c4eda5b147f77b4c8fb09c7e305ef","files_sha256":{k:hashlib.sha256(v.encode()).hexdigest() for k,v in FILES.items()},"parameter_flow":parameter_flow,"replayed_feature_edit":edit,"unittest":{"tests_run":checks.testsRun,"failures":len(checks.failures),"errors":len(checks.errors),"successful":checks.wasSuccessful()},"elapsed_seconds":time.perf_counter()-started}
result["passed"]=all(parameter_flow["checks"].values()) and edit["passed"] and checks.wasSuccessful()
Path("hcsn_cloud_results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
print(json.dumps({"hcsn_cloud_passed":result["passed"],"elapsed_seconds":result["elapsed_seconds"]}))
if not result["passed"]: raise SystemExit(1)
