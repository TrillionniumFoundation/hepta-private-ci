"""Create one concrete metadata-only RUN; do not import candidate Rust or execute tools."""
import ast,hashlib,json,re
from pathlib import Path
W=Path("/workspace/scratch/ca8ebade3ce1/runtime_compute")
S=W/"anytime8_test_transport_source_v1"
C="/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229"
T=C+"/execution/time_uniform_confidence_test_transport_v1"
A=C+"/execution/time_uniform_confidence_tests_v1"
TARGET=C+"/execution/time_uniform_confidence_target_v1"
PREP=C+"/execution/time_uniform_confidence_checkout_v3"
REPO=PREP+"/repo"
FORMAT=C+"/execution/time_uniform_confidence_format_v1"
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def write(name,value):
 raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 with (S/name).open("xb") as f:f.write(raw)
 return pin(raw)
def file_row(local,remote):
 return {"path":remote,**pin(local.read_bytes())}
inputs=json.loads((W/"anytime8_format_source_v1/FORMAT_INPUTS_V1.json").read_text())
ff=W/"anytime8_formatted_actual_v1/FORMATTED_SOURCE_FREEZE_V1.json"
formatted=json.loads(ff.read_text())
assert formatted["status"]=="FORMATTED_NOT_COMPILED_OR_TESTED"
old=json.loads(inputs["unformatted_freeze"]["text"])
source={}
for row in old["baseline_files"]:source[REPO+"/"+row["path"]]=dict(row,path=REPO+"/"+row["path"])
for row in formatted["files"]:source[REPO+"/"+row["path"]]={k:row[k] for k in ("bytes","sha256")}|{"path":REPO+"/"+row["path"]}
for row in inputs["source_pins"]:source[PREP+"/unformatted_source/"+row["path"]]=dict(row,path=PREP+"/unformatted_source/"+row["path"])
for row in inputs["entry_pins"]:source[row["path"]]={k:row[k] for k in ("path","bytes","sha256")}
source[FORMAT+"/FORMATTED_SOURCE_FREEZE_V1.json"]=file_row(ff,FORMAT+"/FORMATTED_SOURCE_FREEZE_V1.json")
runtime=[]
for name in ("RUN_ONCE.py","LOGGED_CHILD.py","retention.py","completion_supervisor.py"):
 p=S/name;raw=p.read_bytes();ast.parse(raw)
 row=file_row(p,T+"/"+name);runtime.append({"path":name,**pin(raw),"lines":len(raw.splitlines())});source[row["path"]]=row
names=re.findall(r"#\[test\]\s*fn\s+([a-z0-9_]+)\s*\(",
 (W/"anytime8_formatted_actual_v1/formatted/codex-rs/hepta-bellman-operator/src/research_time_uniform_confidence_tests.rs").read_text())
namespace="research_time_uniform_confidence::tests::"
selected=[namespace+n for n in names]
assert len(names)==len(set(names))==8
filt="test(/^"+re.escape(namespace)+"("+("|".join(re.escape(x) for x in names))+")$/)"
argv=["/home/qian-qi/.cargo/bin/just","test","-p","codex-hepta-bellman-operator",
 "--lib","--locked","--test-threads","1","--retries","0","--color","never","--no-tests","fail","-E",filt]
run={"schema":"hepta.anytime8.finite-run.v1","status":"FROZEN_NOT_EXECUTED",
 "request":"ndu-time-uniform-eight-tests-rog-ca8ebade3ce1-v1","repo":REPO,
 "actual_root":A,"target_root":TARGET,"base_commit":formatted["base_commit"],
 "python":"/usr/bin/python3.12","logged_child":T+"/LOGGED_CHILD.py",
 "test_argv":argv,"test_source_path":REPO+"/codex-rs/hepta-bellman-operator/src/research_time_uniform_confidence_tests.rs",
 "test_namespace":namespace,"selected_tests":selected,
 "changed_files":[r["path"] for r in formatted["files"]],
 "source_pins":[source[n] for n in sorted(source)],
 "source_symlinks":[{"path":FORMAT+"/bin/python3","target":"/usr/bin/python3.12"}],
 "formatted_freeze":file_row(ff,FORMAT+"/FORMATTED_SOURCE_FREEZE_V1.json"),
 "environment":{"RUSTUP_TOOLCHAIN":"1.96.0","CARGO_BUILD_JOBS":"1","NEXTEST_TEST_THREADS":"1",
  "RUST_TEST_THREADS":"1","CARGO_TARGET_DIR":TARGET,"TMPDIR":TARGET+"/tmp",
  "PATH":FORMAT+"/bin:/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:/usr/bin:/bin",
  "NEXTEST_PROFILE":"local","RUST_MIN_STACK":"8388608","CARGO_TERM_COLOR":"never"},
 "limits":{"cpu":1,"own_cgroup_memory_max_bytes":2*1024**3,"per_process_as_bytes":16*1024**3,
  "per_build_file_fsize_bytes":1024**3,"child_compile_and_tests_seconds":240,
  "supervised_child_wrapper_max_seconds":250,"whole_tree_seconds":270,"h_outer_seconds":300,
  "log_each_bytes":4*1024**2,"reserved_metadata_each_bytes":128*1024,"metadata_absolute_cap_bytes":1024**2,
  "retained_files_max":128,"retained_bytes_max":16*1024**2,"outer_both_stream_bytes_max":128*1024,
  "initial_free_disk_bytes_min":16*1024**3,"target_posthoc_bytes_max":8*1024**3,
  "target_posthoc_files_max":20000,"target_quota_enforced":False},
 "rules":{"science_invocations_max":1,"automatic_retries":0,"old_unknown_replayed":False,
  "old_fixed_n_six_tests_selected":False,"old_count_tests_selected":False,
  "failure_and_partial_retained":True,"complete_tree_echild_required":True,
  "eight_exact_junit_passes_required":True,"no_scientific_rerun":True},
 "planned_public_calls":{"new_radius":23,"existing_budget_helper":4,"total":27,
  "measured_call_counter":False,"source_static_count_only":True},
 "source_gate_git_blob":"14c153853e04cd2ce37cb17fcdb070de5f96139c",
 "integration_peer_git_blob":"9306e6fa0054ab071f503ce406d01da15b48b35b",
 "format_job":"1a2cb685da0-13a23-2fa7",
 "format_terminal_sha256":"90ba44a9a29df9b0524fcd97ec1016725e254b5429ad3ee09f70a33344e8fcf7"}
rp=write("RUN_FREEZE_V1.json",run)
assert rp["bytes"]<=128*1024
inv={"host":"rog","executable":run["python"],"args":["-B","-I",T+"/RUN_ONCE.py",
 "--run",T+"/RUN_FREEZE_V1.json","--run-sha256",rp["sha256"]],"cwd":C,
 "cpu_quota_percent":100,"memory_max_bytes":2*1024**3,"nice":10,"timeout_seconds":300,
 "idempotency_key":run["request"]}
ip=write("ROG_INVOCATION_V1.json",inv)
sp=write("TRANSPORT_SOURCE_FREEZE_V1.json",{"schema":"hepta.anytime8.test-transport-source.v1",
 "status":"SOURCE_ONLY_PENDING_FINAL_RUN_GATE","runtime":runtime,
 "run":rp,"invocation":ip,"source_files":len(source),"metadata_build_only":True,
 "compiler_calls":0,"test_calls":0})
print(json.dumps({"run":rp,"invocation":ip,"freeze":sp,"runtime":runtime,
 "source_pins":len(source),"selected_tests":selected,"compiler_calls":0,"test_calls":0}))
