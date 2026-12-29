"""Owned ROG execution wrapper; scientific source and inputs remain frozen."""
import hashlib,importlib.util,json,os,resource,subprocess,sys,time
from pathlib import Path
sys.dont_write_bytecode=True
def identity(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""): h.update(block)
    return {"bytes":Path(path).stat().st_size,"sha256":h.hexdigest()}
def require(path,expected):
    path=Path(path)
    assert path.is_file() and not path.is_symlink(),str(path)
    assert identity(path)==expected,str(path)
def write(path,value):
    with Path(path).open("x") as stream:
        json.dump(value,stream,indent=2,allow_nan=False);stream.write("\n")
def cpu_times():
    rows={}
    for line in Path("/proc/stat").read_text().splitlines():
        key,*values=line.split()
        if key.startswith("cpu") and key[3:].isdigit():
            nums=list(map(int,values));rows[int(key[3:])]=(sum(nums[:8]),nums[3]+nums[4])
    return rows
def main():
    config=json.load(sys.stdin)
    assert config["schema"]=="hepta.completion-rog-launch.v1"
    os.umask(0o077)
    root=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
    out=Path(config["output_directory"])
    assert out.is_relative_to(root/"execution")
    out.mkdir(exist_ok=False);work=out/"work";work.mkdir()
    for name in ("source","source_freeze","private_input_manifest","dedicated_supervisor","scientific_run_freeze","routing_compatibility"):
        require(config[name]["path"],config[name]["identity"])
    manifest=json.loads(Path(config["private_input_manifest"]["path"]).read_text())
    assert manifest["schema"]=="hepta.authorized-rog-private-inputs.v1" and manifest["is_private"] is True
    inputs=manifest["files"];assert len(inputs)==11
    assert sum(row["bytes"] for row in inputs)==manifest["total_bytes"]==25198100
    parents={str(Path(row["path"]).parent) for row in inputs};assert len(parents)==1
    input_root=next(iter(parents))
    for row in inputs:
        path=Path(row["path"])
        assert path.name==row["basename"] and path.stat().st_nlink==1
        assert path.stat().st_uid==os.geteuid() and not path.stat().st_mode&0o077
        require(path,{key:row[key] for key in ("bytes","sha256")})
    mem={key:int(value.split()[0]) for key,value in
         (line.split(":",1) for line in Path("/proc/meminfo").read_text().splitlines())}
    assert mem["MemAvailable"]>3*1024*1024
    available=sorted(os.sched_getaffinity(0));assert len(available)>=2
    first=cpu_times();time.sleep(.25);second=cpu_times()
    idle={c:(second[c][1]-first[c][1])/max(1,second[c][0]-first[c][0]) for c in available}
    assert sum(idle.values())>=2
    chosen=sorted(sorted(available,key=lambda c:(-idle[c],c))[:2])
    cgline=next(row for row in Path("/proc/self/cgroup").read_text().splitlines() if row.startswith("0::"))
    cgroup=Path("/sys/fs/cgroup")/cgline[3:].lstrip("/")
    cg_before={name:(cgroup/name).read_text().strip() for name in ("memory.max","cpu.max","memory.current")}
    assert int(cg_before["memory.max"])==2147483648
    quota,period=map(int,cg_before["cpu.max"].split());assert quota==2*period
    python="/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python"
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",OMP_NUM_THREADS="2",
             MKL_NUM_THREADS="2",OPENBLAS_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",
             TMPDIR=str(work),HEPTA_PRIVATE_INPUT_ROOT=input_root)
    env.pop("PYTHONPATH",None)
    def limits():
        os.sched_setaffinity(0,set(chosen))
        resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
    check=subprocess.run([python,"-I","-B","-c",
        "import json,sys,torch,numpy;print(json.dumps({'python':sys.version,'executable':sys.executable,'torch':torch.__version__,'numpy':numpy.__version__}))"],
        env=env,preexec_fn=limits,capture_output=True,timeout=30)
    (out/"environment.stdout.log").write_bytes(check.stdout)
    (out/"environment.stderr.log").write_bytes(check.stderr)
    assert check.returncode==0
    environment=json.loads(check.stdout);assert environment["torch"]=="2.9.1+cpu"
    spec=importlib.util.spec_from_file_location("_completion_owned_tree",config["dedicated_supervisor"]["path"])
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    helper.become_subreaper()
    preflight={"schema":"hepta.completion-rog-preflight.v1","config":config,
        "environment":environment,"affinity":chosen,"host_memory_available_kib":mem["MemAvailable"],
        "sampled_idle_core_equivalents":sum(idle.values()),"cgroup_before":cg_before,
        "per_process_rlimit_as_bytes":2147483648,"scientific_deadline_seconds":240,
        "transport_timeout_seconds":550,"provider_runtime_allocated":False,"cloud_execution_claimed":False}
    write(out/"PREFLIGHT.json",preflight)
    command=[python,"-I","-B",config["source"]["path"]]
    began,timed_out,cleanup,rows=time.perf_counter(),False,None,[]
    with (out/"transport.stdout.log").open("xb") as stdout,(out/"transport.stderr.log").open("xb") as stderr:
        process=subprocess.Popen(command,cwd=work,env=env,preexec_fn=limits,
            stdout=stdout,stderr=stderr,start_new_session=True)
        print(json.dumps({"phase":"completion_transport_started","pid":process.pid,"affinity":chosen}),flush=True)
        try:
            try: code=process.wait(timeout=550)
            except subprocess.TimeoutExpired: timed_out,code=True,124
        finally: cleanup=helper.terminate_all(rows,seconds=5)
    if not cleanup["complete"]:
        write(out/"QUIESCENCE_FAILURE.json",{"cleanup":cleanup,"reaped":rows,
              "artifact_io_refused":True,"scientific_reexecution":False})
        raise RuntimeError("owned tree not quiescent; no artifact reads performed")
    if rows or cleanup["killed_pids"]: code=code or 90
    unchanged=True
    for name in ("source","source_freeze","private_input_manifest","dedicated_supervisor","scientific_run_freeze","routing_compatibility"):
        unchanged &= identity(config[name]["path"])==config[name]["identity"]
    for row in inputs: unchanged &= identity(row["path"])=={key:row[key] for key in ("bytes","sha256")}
    artifact_root=work/"completion_control_work/artifacts";artifact_records={}
    if artifact_root.is_dir():
        for path in sorted(artifact_root.iterdir()):
            assert path.is_file() and not path.is_symlink()
            artifact_records[path.name]={**identity(path),"is_private":path.name.startswith("completion_private_")}
    outer_manifest=artifact_root/"completion_artifact_manifest.json"
    document=json.loads(outer_manifest.read_text()) if outer_manifest.is_file() else None
    passed=code==0 and not timed_out and unchanged and document is not None and document["passed"] is True
    receipt={"schema":"hepta.completion-rog-execution.v1","preflight":preflight,"command":command,
        "transport_exit_code":code,"transport_timed_out":timed_out,
        "complete_transport_wall_seconds":time.perf_counter()-began,
        "cgroup_memory_peak_bytes":int((cgroup/"memory.peak").read_text()),
        "child_peak_rss_kib":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "outer_tree_cleanup":cleanup,"outer_adopted_descendants":rows,
        "all_source_and_inputs_unchanged":bool(unchanged),"artifact_directory":str(artifact_root),
        "artifacts":artifact_records,"passed":passed,"cloud_execution_claimed":False,
        "scientific_reexecution":False}
    write(out/"ROG_RUN_RECEIPT.json",receipt)
    print(json.dumps({"phase":"finished","passed":passed,"transport_exit_code":code,
        "receipt":str(out/"ROG_RUN_RECEIPT.json"),"receipt_identity":identity(out/"ROG_RUN_RECEIPT.json")}),flush=True)
    return 0 if passed else (code or 1)
if __name__=="__main__":
    raise SystemExit(main())
