import ast, hashlib, json, os, platform, resource, sys, time
from pathlib import Path, PurePosixPath
START=time.monotonic()
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(15,15))
resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
os.umask(0o077)
base=Path("/home/qian-qi/.local/share/ndu-bank425-ordinary-preparation-ca8ebade3ce1-v1")
raw_input=(base/"PREPARATION_INPUT_V1.json").read_bytes()
if len(raw_input)>8<<20 or hashlib.sha256(raw_input).hexdigest()!="fa2435a83d1201d91f24cfc525adcda912ca3b90fc4ca0a38c4133122124ded5": raise ValueError("INPUT_CAP_OR_IDENTITY")
payload=json.loads(raw_input)
def raw(v): return (json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def identify(data): return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),git_blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest())
def put(path,data):
    if len(data)>2<<20: raise ValueError("FILE_CAP")
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    f=path.open("xb")
    try: f.write(data);f.flush();os.fsync(f.fileno())
    finally: f.close()
    if path.read_bytes()!=data: raise ValueError("READBACK")
py=Path(sys.executable).resolve(); pydata=py.read_bytes()
if len(pydata)>16<<20: raise ValueError("PYTHON_CAP")
pyid={"path":str(py),"bytes":len(pydata),"sha256":hashlib.sha256(pydata).hexdigest()}
cpu=min(os.sched_getaffinity(0))
if cpu!=0: raise ValueError("CPU0_REQUIRED")
if pyid!={"path":"/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python","bytes":8020928,"sha256":"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"} or sys.version!="3.12.3 (main, Aug 31 2026, 10:18:26) [GCC 13.3.0]": raise ValueError("EXPECTED_PYTHON")
report={"schema":"hepta.ordinary-tests.preparation-result.v1","candidate_calls":0,"test_invocations":0,"tasks":[]}
for task in payload["tasks"]:
    root=Path(task["root"]); root.mkdir(mode=0o700)
    source=root/"source";source.mkdir(mode=0o700)
    pins=[];asts=[];methods=[]
    for f in task["files"]:
        rel=PurePosixPath(f["path"])
        if rel.is_absolute() or ".." in rel.parts: raise ValueError("PATH")
        data=f["text"].encode("utf-8"); ident=identify(data)
        for k in ("bytes","sha256","git_blob"):
            if k in f and f[k]!=ident[k]: raise ValueError("SOURCE_IDENTITY "+f["path"]+" "+k)
        put(source/f["path"],data);pins.append({"path":f["path"],**ident})
        if f["path"].endswith(".py"):
            tree=ast.parse(f["text"],filename=f["path"]); asts.append(f["path"])
            if f["path"]==task["test"]:
                cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==task["test_class"])
                methods=sorted(n.name for n in cls.body if isinstance(n,ast.FunctionDef) and n.name.startswith("test_"))
    if len(methods)!=task["test_count"] or len(pins)!=task["expected_source_files"]: raise ValueError("ORIGINAL_SET")
    roots=task["import_roots"]
    if roots != ["science_repo","tests","basis/real_bank_source_v1/science_repo","basis/renderer_source_v1/science_repo","basis/envelope_source_v1/tests","basis/envelope_source_v1/science_repo","basis/envelope_source_v1/basis/shared_weight_table_source_v1/tests","basis/envelope_source_v1/basis/shared_weight_table_source_v1/science_repo","basis/envelope_source_v1/basis/shared_weight_table_source_v1/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs","basis/envelope_source_v1/basis/shared_weight_table_source_v1/basis/h36_p256_full_graph_source_v1/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs","basis/envelope_source_v1/basis/shared_weight_table_source_v1/basis/h36_p256_full_graph_source_v1/basis/h36_p256_fixed_family_source_v1/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs","basis/envelope_source_v1/basis/shared_weight_table_source_v1/basis/h36_p256_full_graph_source_v1/basis/h36_p256_fixed_family_source_v1/basis/science_repo","basis/envelope_source_v1/basis/shared_weight_table_source_v1/basis/h36_p256_full_graph_source_v1/basis/h36_p256_fixed_family_source_v1/basis/h36_is_quality_replay_source_v1/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs","basis/envelope_source_v1/basis/shared_weight_table_source_v1/basis/h36_p256_full_graph_source_v1/basis/h36_p256_fixed_family_source_v1/basis/h36_is_quality_replay_source_v1/basis/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs","basis/envelope_source_v1/basis/shared_weight_table_source_v1/basis/h36_p256_full_graph_source_v1/basis/h36_p256_fixed_family_source_v1/basis/h36_is_quality_replay_source_v1/basis/science_repo","basis/envelope_source_v1/basis/shared_weight_table_source_v1/basis/h36_p256_full_graph_source_v1/basis/h36_p256_fixed_family_source_v1/basis/h36_is_quality_replay_source_v1/basis/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1","basis/envelope_source_v1/basis/shared_weight_table_source_v1/basis/h36_p256_full_graph_source_v1/basis/h36_p256_fixed_family_source_v1/basis/h36_is_quality_replay_source_v1/basis/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/video_forward_owner_v1","basis/envelope_source_v1/basis/shared_weight_table_source_v1/basis/h36_p256_full_graph_source_v1/basis/h36_p256_fixed_family_source_v1/basis/h36_is_quality_replay_source_v1/basis/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction","basis/envelope_source_v1/basis/shared_weight_table_source_v1/basis/h36_p256_full_graph_source_v1/basis/h36_p256_fixed_family_source_v1/basis/h36_is_quality_replay_source_v1/basis/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction"]: raise ValueError("IMPORT_ROOTS")
    bootstrap=("import resource,runpy,sys; resource.setrlimit(resource.RLIMIT_FSIZE,(524288,524288)); "
        "resource.setrlimit(resource.RLIMIT_CORE,(0,0)); sys.path[:0]="+repr([str(source/r) for r in roots])+"; ")
    if task["entry_mode"]=="FILE_MAIN":
        bootstrap+="sys.argv=["+repr(str(source/task["test"]))+",'-v']; runpy.run_path(sys.argv[0],run_name='__main__')"
    elif task["entry_mode"]=="MODULE_UNITTEST" and (task["test_module"],task["test"]) == ("test_bank_attained","tests/test_bank_attained.py"):
        bootstrap+="sys.argv=['unittest','-v',"+repr(task["test_module"])+"]; runpy.run_module('unittest',run_name='__main__')"
    else: raise ValueError("ENTRY_MODE")
    run={"schema":"hepta.ordinary-unittest.concrete-run.v1","request_id":task["request_id"],
        "source_root":str(source),"actual_root":str(root/"actual"),"host_root":str(root/"host"),
        "original_source_packet_blob":task["packet_blob"],"root_source_acceptance_blob":task["acceptance_blob"],
        "execution_authority":"ROOT explicitly authorized these original ordinary tests; no added qualification variants",
        "maximum_all_route_test_invocations":1,"prior_test_invocations":0,"automatic_retries":0,
        "python_identity":pyid,"python_version":sys.version,"cpu":cpu,"platform":platform.platform(),
        "source_files":pins,"launcher_sha256":next(x["sha256"] for x in pins if x["path"]=="RUN_ORDINARY_TESTS.py"),
        "test_methods":methods,"test_entry":task["test"],"source_planned_call_counts":task["counts"],
        "argv":[str(py),"-B","-I","-c",bootstrap],
        "bounds":{"one_affinity_cpu":True,"per_process_as_bytes":16<<30,"per_process_cpu_seconds":20,
            "tree_wall_seconds":20,"tree_cleanup_seconds":5,"outer_persistent_wall_seconds":45,
            "child_each_stream_fsize_bytes":524288,"parent_fsize_bytes":32<<20,
            "source_single_file_bytes":2<<20,"expanded_archive_bytes":32<<20,"archive_originals":439,"archive_total_members":440,"archive_name_bytes":384,
            "zip_bytes":32<<20,"minimum_free_bytes":128<<20,"aggregate_cgroup_bound":2147483648},
        "environment_metadata_carrier_blob":"b67c152a1f2a96ee79ef3aa0c2771bb3550f37f8",
        "transport_input_bytes":8<<20,
        "delivery":"Same command after authoritative ECHILD retains full original ZIP and verifies every CRC/SHA. Bounded same-version data-only collection retains complete Git byte carrier before local Library upload; incomplete transfer is a gap, never a science retry."}
    run_bytes=raw(run);put(root/"RUN.json",run_bytes)
    cmd=[str(py),"-B","-I",str(source/"RUN_ORDINARY_TESTS.py"),str(root/"RUN.json"),hashlib.sha256(run_bytes).hexdigest()]
    inv={"schema":"hepta.ordinary-unittest.invocation.v1","argv":cmd,"cwd":str(root),"one_execution_only":True}
    put(root/"INVOCATION.json",raw(inv))
    stats=os.statvfs(root)
    row={"tag":task["tag"],"root":str(root),"source_files":pins,"ast_only":asts,"run_text":run_bytes.decode(),
         "run_identity":identify(run_bytes),"invocation":inv,"actual_absent":not (root/"actual").exists(),
         "host_absent":not (root/"host").exists(),"free_bytes":stats.f_bavail*stats.f_frsize}
    if not row["actual_absent"] or not row["host_absent"] or row["free_bytes"]<128<<20: raise ValueError("FRESH_CAPACITY")
    report["tasks"].append(row)
report["elapsed_seconds"]=time.monotonic()-START
if report["elapsed_seconds"]>30: raise TimeoutError("METADATA_30_SECONDS")
put(base/"PREPARATION_RESULT_V1.json",raw(report))
print(raw({"schema":"hepta.bank425.metadata-receipt.v1","result_path":str(base/"PREPARATION_RESULT_V1.json"),"result_identity":identify(raw(report)),"candidate_calls":0,"test_invocations":0,"tasks":[{"tag":r["tag"],"root":r["root"],"run_identity":r["run_identity"],"invocation":r["invocation"],"actual_absent":r["actual_absent"],"host_absent":r["host_absent"],"free_bytes":r["free_bytes"]} for r in report["tasks"]]}).decode(),end="",flush=True)
