"""Execute the frozen conditional comparison after both prerequisite gates."""
import hashlib,json,os,pathlib,resource,signal,subprocess,sys,time
BASE=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
REPO=BASE/"conditional_ndu_control/science_repo"
STAGE=REPO/"experiments/multimodal_output_portfolio/conditional_ndu_control_20261229"
ROOT=BASE/"execution/conditional_ndu_comparison_actual_rog_v1"
ARTIFACT=BASE/"execution/residual_controller_rog_v1/public_review"
REPLAY=BASE/"execution/residual_hcsn_replay_actual_rog_v1/public_review/results/REPLAY_QUALIFICATION.json"
QUALIFICATION=STAGE/"results_qualification_v1/QUALIFICATION.json"
REVIEW=BASE/"residual_hcsn_replay/independent_review_v1/INDEPENDENT_REVIEW.json"
EXPECTED="09b7548a4f91ec9cb556973c24aaa4bee686862799bf2f4ee0f49c43a75f3ed7"
ROOT.mkdir(parents=True,exist_ok=False);(ROOT/"ACTUAL_RUNNER.py").write_text(RUNNER_SOURCE)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(STAGE/"SOURCE_FREEZE.json")==EXPECTED
freeze=json.loads((STAGE/"SOURCE_FREEZE.json").read_text());protocol=json.loads((STAGE/"PRE_RUN_PROTOCOL.json").read_text())
assert sha(REPLAY)=="f97ddb4d46a34ad2cf1cc526034e8fce17da540b1f962081448d80bb78a8155d"
assert sha(QUALIFICATION)=="ca12bb08c9a09ce8df017930e96dfbc03cd26b28db62fb096f38d1cb653a7742"
assert sha(REVIEW)=="425426a21c54c978368c54a94dcfef8709b9d4af613ced175e38a07f18258998"
assert json.loads(REPLAY.read_text())["all_passed"] and json.loads(QUALIFICATION.read_text())["all_passed"] and json.loads(REVIEW.read_text())["all_passed"]
def check():
 for name,digest in freeze["scientific_sources"].items():assert sha(REPO/name)==digest
 for name,digest in protocol["actor_artifacts"].items():assert sha(ARTIFACT/name)==digest
check()
environment=os.environ.copy()
for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):environment[name]="1"
environment["PYTHONDONTWRITEBYTECODE"]="1"
launcher="""import json,os,pathlib,resource,runpy,sys
root=pathlib.Path(sys.argv[1]);repo=pathlib.Path(sys.argv[2]);base=repo.parent.parent
cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[0]})
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
record={"cpu_affinity":sorted(os.sched_getaffinity(0)),"address_space_limit":list(resource.getrlimit(resource.RLIMIT_AS)),"threads":{k:os.environ.get(k) for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS")}}
(root/"RESOURCE_LIMITS.json").write_text(json.dumps(record,indent=2)+"\\n")
import numpy,scipy,platform
(root/"ENVIRONMENT.json").write_text(json.dumps({"python":platform.python_version(),"numpy":numpy.__version__,"scipy":scipy.__version__,"executable":sys.executable},indent=2)+"\\n")
sys.path.insert(0,str(repo))
sys.argv=["compare","--artifact-root",str(base/"execution/residual_controller_rog_v1/public_review"),"--replay-report",str(base/"execution/residual_hcsn_replay_actual_rog_v1/public_review/results/REPLAY_QUALIFICATION.json"),"--qualification-report",str(repo/"experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/results_qualification_v1/QUALIFICATION.json"),"--output-dir",str(root/"results")]
runpy.run_module("experiments.multimodal_output_portfolio.conditional_ndu_control_20261229.compare",run_name="__main__")
"""
started=time.perf_counter();timed_out=False
with (ROOT/"science.stdout.log").open("wb") as stdout,(ROOT/"science.stderr.log").open("wb") as stderr:
 process=subprocess.Popen(["/usr/bin/python3","-I","-B","-c",launcher,str(ROOT),str(REPO)],stdout=stdout,stderr=stderr,env=environment,start_new_session=True)
 try:exit_code=process.wait(timeout=60)
 except subprocess.TimeoutExpired:
  timed_out=True;os.killpg(process.pid,signal.SIGTERM)
  try:exit_code=process.wait(timeout=3)
  except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);exit_code=process.wait()
elapsed=time.perf_counter()-started;check()
report_path=ROOT/"results/COMPARISON.json";report=json.loads(report_path.read_text()) if report_path.exists() else {}
gates=("conditional_target_passed","diagnostic_identities_passed","train_value_replay_passed","grid_bounds_passed")
passed=report.get("execution_complete",False) and all(report.get(k,False) for k in gates)
files={}
for p in sorted(ROOT.rglob("*")):
 if p.is_file():
  b=p.read_bytes();files[str(p.relative_to(ROOT))]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
receipt={"schema":"hepta.conditional-ndu-comparison-actual-rog.v1","source_freeze_sha256":EXPECTED,"exit_code":exit_code,"timed_out":timed_out,"elapsed_child_seconds":elapsed,"scientific_seconds":report.get("elapsed_seconds"),"child_peak_rss_kib":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,"timeout_seconds":60,"source_and_actor_inputs_unchanged":True,"prerequisite_replay_sha256":sha(REPLAY),"prerequisite_qualification_sha256":sha(QUALIFICATION),"prerequisite_independent_review_sha256":sha(REVIEW),"scientific_all_required_gates_passed":passed,"slsqp_target_passed_separate":report.get("slsqp_target_passed"),"training_steps":0,"fresh_dp_oracle_calls":0,"resource_enforcement":json.loads((ROOT/"RESOURCE_LIMITS.json").read_text()),"environment":json.loads((ROOT/"ENVIRONMENT.json").read_text()),"files":files,"route":"Parent-authorized ROG CPU fallback after confirmed full HCSN replay; no repeated training or new heldout claim."}
(ROOT/"RUN_RECEIPT.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
print(json.dumps({"root":str(ROOT),"exit_code":exit_code,"timed_out":timed_out,"required_gates_passed":passed,"summary":{k:v for k,v in report.items() if k not in ("cold","seeds")},"receipt_sha256":sha(ROOT/"RUN_RECEIPT.json"),"elapsed_child_seconds":elapsed,"peak_rss_kib":receipt["child_peak_rss_kib"]}),flush=True)
raise SystemExit(0 if exit_code==0 and not timed_out and passed else 1)
