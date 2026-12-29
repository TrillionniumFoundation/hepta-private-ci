"""Execute the parent-reviewed rounding profile once under hard local limits."""
import hashlib,json,os,pathlib,resource,signal,subprocess,sys,time
BASE=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
REPO=BASE/"ndu_budget_rounding/science_repo"
ROOT=BASE/"execution/ndu_budget_rounding_actual_rog_v1"
STAGE=REPO/"experiments/multimodal_output_portfolio/ndu_budget_rounding_20261229"
EXPECTED="fe2bb3586a7dba7ef6c502536f8b21ff96d9da74d59b659e28efc3cc46e0df3a"
ROOT.mkdir(parents=True,exist_ok=False)
(ROOT/"ACTUAL_RUNNER.py").write_text(RUNNER_SOURCE)
freeze_bytes=(STAGE/"SOURCE_FREEZE.json").read_bytes()
assert hashlib.sha256(freeze_bytes).hexdigest()==EXPECTED
freeze=json.loads(freeze_bytes); inputs={**freeze["scientific_sources"],**freeze["fixed_inputs"]}
def check():
 for name,sha in inputs.items():assert hashlib.sha256((REPO/name).read_bytes()).hexdigest()==sha
check()
environment=os.environ.copy()
for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):environment[name]="1"
environment["PYTHONDONTWRITEBYTECODE"]="1"
launcher="""import json,os,pathlib,resource,runpy,sys
root=pathlib.Path(sys.argv[1]);repo=pathlib.Path(sys.argv[2])
cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[0]})
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
record={"cpu_affinity":sorted(os.sched_getaffinity(0)),"address_space_limit":list(resource.getrlimit(resource.RLIMIT_AS)),"threads":{k:os.environ.get(k) for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS")}}
(root/"RESOURCE_LIMITS.json").write_text(json.dumps(record,indent=2)+"\\n")
import numpy,scipy,platform
(root/"ENVIRONMENT.json").write_text(json.dumps({"python":platform.python_version(),"numpy":numpy.__version__,"scipy":scipy.__version__,"executable":sys.executable},indent=2)+"\\n")
sys.path.insert(0,str(repo));sys.argv=["qualify","--output-dir",str(root/"results")]
runpy.run_module("experiments.multimodal_output_portfolio.ndu_budget_rounding_20261229.qualify",run_name="__main__")
"""
started=time.perf_counter();timed_out=False
with (ROOT/"science.stdout.log").open("wb") as stdout,(ROOT/"science.stderr.log").open("wb") as stderr:
 process=subprocess.Popen(["/usr/bin/python3","-I","-B","-c",launcher,str(ROOT),str(REPO)],stdout=stdout,stderr=stderr,env=environment,start_new_session=True)
 try:exit_code=process.wait(timeout=30)
 except subprocess.TimeoutExpired:
  timed_out=True;os.killpg(process.pid,signal.SIGTERM)
  try:exit_code=process.wait(timeout=3)
  except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);exit_code=process.wait()
elapsed=time.perf_counter()-started
check()
report_path=ROOT/"results/QUALIFICATION.json"
report=json.loads(report_path.read_text()) if report_path.exists() else {}
files={}
for p in sorted(ROOT.rglob("*")):
 if p.is_file():
  b=p.read_bytes();files[str(p.relative_to(ROOT))]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
receipt={"schema":"hepta.ndu-budget-rounding-actual-rog.v1","source_freeze_sha256":EXPECTED,"exit_code":exit_code,"timed_out":timed_out,"elapsed_child_seconds":elapsed,"scientific_seconds":report.get("elapsed_seconds"),"child_peak_rss_kib":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,"timeout_seconds":30,"source_and_fixed_inputs_unchanged":True,"scientific_all_passed":report.get("all_passed",False),"hia_executed":False,"training_steps":0,"resource_enforcement":json.loads((ROOT/"RESOURCE_LIMITS.json").read_text()),"environment":json.loads((ROOT/"ENVIRONMENT.json").read_text()),"files":files,"route":"Parent-authorized isolated ROG CPU fallback; cloud work did not produce an available scientific allocation."}
(ROOT/"RUN_RECEIPT.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
print(json.dumps({"root":str(ROOT),"exit_code":exit_code,"timed_out":timed_out,"all_passed":report.get("all_passed"),"summary":report.get("summary"),"receipt_sha256":hashlib.sha256((ROOT/"RUN_RECEIPT.json").read_bytes()).hexdigest(),"elapsed_child_seconds":elapsed,"scientific_seconds":report.get("elapsed_seconds"),"peak_rss_kib":receipt["child_peak_rss_kib"]}),flush=True)
raise SystemExit(0 if exit_code==0 and not timed_out and report.get("all_passed") else 1)
