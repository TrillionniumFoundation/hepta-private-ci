import hashlib,json,os,pathlib,resource,signal,subprocess,sys,time
root=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
src=root/"ndu_kernel_error_source_v1"
out=root/"execution"/"ndu_kernel_error_actual_rog_v1"
expected={
"SOURCE_CANDIDATE_V1.json":"ef595eaec2b8d1c96c048824270f05eabb3bc8a3aeeef4d020cce64f882ce24c",
"derive_profile_bounds.py":"e763eb34fa9f32a384623d5cbff2f72e0c7aa03fd3e587f2fa2ab89cd22fcc70",
"DECLARED_PROFILE.json":"e2bf7ab87ffa24c85a24c6dbda665b2546ca936b8ec6762405218424e93a255b",
"THEORY_ZH.md":"07236acfbe2c3bc262e0a0e7f9da62e951f397912422e47306949a01e9b78c9f",
"PRE_REVIEW_PROTOCOL_ZH.md":"f0d0b3a92e8474bb0eb4b2bf7b29ea4a0b556935e9e1dc90a82cf81b7a9ee37c",
"DOMAIN_INVARIANCE_ADDENDUM_V1_ZH.md":"5f9593eb77289912dbdfba8e3a11ade5fef9dc45e2571b3f2d79d36e08541054"}
def ident(p):
 b=p.read_bytes()
 return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
before={n:ident(src/n) for n in expected}
for n,h in expected.items():
 assert before[n]["sha256"]==h,(n,before[n])
assert not out.exists(),str(out)
out.mkdir(parents=True,mode=0o700)
wrapper_source=sys.stdin.read()
assert wrapper_source
(out/"EXECUTION_WRAPPER.py").write_text(wrapper_source)
affinity=sorted(os.sched_getaffinity(0))[:1]
assert len(affinity)==1
argv=["/usr/bin/python3","-I","-S","-B",str(src/"derive_profile_bounds.py"),
"--input",str(src/"DECLARED_PROFILE.json"),"--expected-sha256",expected["DECLARED_PROFILE.json"],
"--output",str(out/"DERIVED_PROFILE_BOUNDS.json")]
invocation={"argv":argv,"cwd":str(src),"cpu_affinity":affinity,"child_rlimit_as_bytes":134217728,
"scientific_timeout_seconds":10,"parent_cgroup_membership":pathlib.Path("/proc/self/cgroup").read_text(),
"scope":"one exact Fraction derivation; no native, model, training or sampling"}
(out/"INVOCATION.json").write_text(json.dumps(invocation,indent=2,sort_keys=True)+"\n")
def limits():
 os.sched_setaffinity(0,affinity)
 resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
 resource.setrlimit(resource.RLIMIT_CPU,(10,11))
 actual={"pid":os.getpid(),"parent_pid":os.getppid(),"cpu_affinity":sorted(os.sched_getaffinity(0)),"rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),"rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),"cgroup_membership":pathlib.Path("/proc/self/cgroup").read_text()}
 (out/"CHILD_RESOURCE_LIMITS.json").write_text(json.dumps(actual,indent=2,sort_keys=True)+"\n")
env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1"}
started=time.monotonic()
timed_out=False
child=None
with (out/"stdout.log").open("xb") as so,(out/"stderr.log").open("xb") as se:
 child=subprocess.Popen(argv,cwd=src,env=env,stdout=so,stderr=se,start_new_session=True,preexec_fn=limits)
 try:
  child.wait(timeout=10)
 except subprocess.TimeoutExpired:
  timed_out=True
 finally:
  try: os.killpg(child.pid,signal.SIGKILL)
  except ProcessLookupError: pass
  child.wait()
elapsed=time.monotonic()-started
after={n:ident(src/n) for n in expected}
assert before==after,"source changed"
result_path=out/"DERIVED_PROFILE_BOUNDS.json"
result=json.loads(result_path.read_text()) if result_path.exists() else None
actual_limits=json.loads((out/"CHILD_RESOURCE_LIMITS.json").read_text())
checks={"actual_child_resource_limits":actual_limits["cpu_affinity"]==affinity and actual_limits["rlimit_as"]==[134217728,134217728]}
if result is not None:
 checks["expected_schema"]=result["schema"]=="hepta.ndu-kernel-error-exact-consequences.v1"
 checks["input_identity"]=result["input_sha256"]==expected["DECLARED_PROFILE.json"]
 checks["zero_sampling_native_model_training"]=(result["actual_sampling_or_calibration"] is False and result["native_calls"]==result["model_calls"]==result["training_updates"]==0)
 checks["horizon"]=result["horizon"]==36
 for key,value in result["values"].items():
  n=int(value["exact"]["numerator"]);d=int(value["exact"]["denominator"])
  q=value["decimal_bracket"];scale=q["scale"]
  checks[key+"_exact_bracket"]=(d>0 and scale>0 and q["lower_integer"]*d<=n*scale<=q["upper_integer"]*d and q["upper_integer"]-q["lower_integer"]<=1)
cgroup_records=[]
for line in invocation["parent_cgroup_membership"].splitlines():
 if line.startswith("0::"):
  p=pathlib.Path("/sys/fs/cgroup")/line.split("::",1)[1].lstrip("/")
  for name in ("memory.max","cpu.max","memory.peak","cgroup.procs"):
   f=p/name
   if f.is_file():
    cgroup_records.append({"path":str(f),"text":f.read_text()})
receipt={"schema":"hepta.ndu-kernel-error-execution.v1","derivation_completed":child.returncode==0 and not timed_out and bool(checks) and all(checks.values()),
"child_exit_code":child.returncode,"timed_out":timed_out,"elapsed_seconds":elapsed,
"invocation":invocation,"source_before":before,"source_after":after,
"postrun_integrity_checks":checks,"observed_parent_cgroup":cgroup_records,
"peak_child_rss_kib":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
"outputs":[ident(p) for p in sorted(out.iterdir()) if p.is_file()],"actual_sampling_or_calibration":False,"native_calls":0,"model_calls":0,"training_updates":0}
rp=out/"RUN_RECEIPT.json"
rp.write_text(json.dumps(receipt,indent=2,sort_keys=True,allow_nan=False)+"\n")
print(json.dumps({"output_root":str(out),"receipt":ident(rp),"completed":receipt["derivation_completed"],"exit_code":child.returncode,"elapsed_seconds":elapsed,"result_identity":ident(result_path) if result_path.exists() else None,"decimal_brackets":{k:v["decimal_bracket"] for k,v in result["values"].items()} if result else None},sort_keys=True))
sys.exit(0 if receipt["derivation_completed"] else 1)
