"""One native child, immutable snapshot admission, actual limits and complete prefix archive."""
import argparse,hashlib,json,os,pathlib,platform,resource,signal,subprocess,sys,time,traceback,zipfile
CPU=(100,105)
AS_BYTES=768*1024*1024
FSIZE_BYTES=64*1024*1024
WAIT_SECONDS=120
ZIP_BYTES=32*1024*1024
def sha(data):return hashlib.sha256(data).hexdigest()
def jsave(path,value):
    data=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
def limits():
    resource.setrlimit(resource.RLIMIT_CPU,CPU)
    resource.setrlimit(resource.RLIMIT_AS,(AS_BYTES,AS_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE,(FSIZE_BYTES,FSIZE_BYTES))
def alive_group(pid):
    try:os.killpg(pid,0);return True
    except ProcessLookupError:return False
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True)
    p.add_argument("--expected-manifest",required=True)
    p.add_argument("--published-commit",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    out=pathlib.Path(a.output)
    if not out.is_absolute() or not pathlib.Path(a.source).is_absolute():
        raise ValueError("absolute source and output paths required")
    out.mkdir(parents=False,exist_ok=False)
    start=time.monotonic();execution={"status":"not_launched","child_launch_attempts":0,"child_launches":0,
        "automatic_retries":0,"wait_seconds_after_popen":WAIT_SECONDS,
        "source_manifest_sha256":a.expected_manifest,"published_commit":a.published_commit}
    scientific_pass=False;exit_code=None;proc=None
    try:
        source=pathlib.Path(a.source).resolve()
        raw=(source/"SOURCE_MANIFEST.json").read_bytes()
        if sha(raw)!=a.expected_manifest:raise ValueError("immutable manifest mismatch")
        if len(a.published_commit)!=40 or any(c not in "0123456789abcdef" for c in a.published_commit):
            raise ValueError("full commit required")
        manifest=json.loads(raw);members=manifest["members"]
        names=[r["path"] for r in members]
        if len(names)!=len(set(names)):raise ValueError("duplicate source member")
        actual={p.name for p in source.iterdir() if p.is_file() and p.name!="SOURCE_MANIFEST.json"}
        if actual!=set(names):raise ValueError("source member set")
        snapshot=out/"source";snapshot.mkdir()
        for item in members:
            name=item["path"]
            if "/" in name or name in (".",".."):raise ValueError("member basename")
            src=source/name
            if src.is_symlink():raise ValueError("symlink source")
            data=src.read_bytes()
            if len(data)!=item["bytes"] or sha(data)!=item["sha256"]:raise ValueError("member mismatch")
            with (snapshot/name).open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
        with (snapshot/"SOURCE_MANIFEST.json").open("xb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        if pathlib.Path(__file__).read_bytes()!=(snapshot/"supervise.py").read_bytes():
            raise ValueError("actual supervisor source mismatch")
        command=[sys.executable,str(snapshot/"run.py"),"--output",str(out/"science"),
                 "--expected-manifest",a.expected_manifest,"--published-commit",a.published_commit]
        jsave(out/"PARENT_ADMISSION.json",{"status":"passed_before_child_import",
          "source_manifest_sha256":sha(raw),"members":members,"command":command,
          "actual_parent_executable":str(pathlib.Path(sys.executable).resolve()),
          "parent_python":sys.version,"parent_platform":platform.platform(),
          "requested_child_cpu":CPU,"requested_child_as":AS_BYTES,
          "requested_child_fsize":FSIZE_BYTES,
          "native_outer_contract":"rog h process: nice15, CPUQuota100, MemoryMax1GiB, timeout180",
          "source_snapshot":"verified bytes executed; original source is not the child entry"})
        env=dict(os.environ)
        env.update({"PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"1",
                    "OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1"})
        usage_before=resource.getrusage(resource.RUSAGE_CHILDREN)
        with (out/"stdout.bin").open("xb") as stdout,(out/"stderr.bin").open("xb") as stderr:
            execution["child_launch_attempts"]=1
            jsave(out/"LAUNCH_ATTEMPT.json",{"command":command,"attempt":1,
                  "status":"about_to_call_Popen","retry_allowed":False})
            proc=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                                  cwd=snapshot,env=env,start_new_session=True,preexec_fn=limits)
            execution["child_launches"]=1;execution["pid"]=proc.pid
            launched=time.monotonic();timed_out=False
            try:exit_code=proc.wait(timeout=WAIT_SECONDS)
            except subprocess.TimeoutExpired:
                timed_out=True;os.killpg(proc.pid,signal.SIGKILL);exit_code=proc.wait(timeout=5)
            if alive_group(proc.pid):
                os.killpg(proc.pid,signal.SIGKILL);execution["residual_group_killed"]=True
            execution["termination_confirmed"]=not alive_group(proc.pid)
            execution["wait_wall_seconds"]=time.monotonic()-launched;execution["timed_out"]=timed_out
            stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
        usage_after=resource.getrusage(resource.RUSAGE_CHILDREN)
        execution.update({"exit_code":exit_code,"child_user_seconds":usage_after.ru_utime-usage_before.ru_utime,
          "child_system_seconds":usage_after.ru_stime-usage_before.ru_stime,
          "child_max_rss_kib":usage_after.ru_maxrss,"status":"child_finished"})
        admission=out/"science"/"ADMISSION.json"
        if admission.exists():
            admitted=json.loads(admission.read_text());env_record=admitted["environment"]
            execution["limits_readback_matches"]=(env_record["cpu_limit"]==list(CPU) and
                env_record["address_space_limit"]==[AS_BYTES,AS_BYTES] and
                env_record["file_size_limit"]==[FSIZE_BYTES,FSIZE_BYTES])
            execution["child_source_matches"]=(env_record["source_manifest_sha256"]==a.expected_manifest
                and env_record["published_commit"]==a.published_commit)
        result_path=out/"science"/"data"/"RESULT.json"
        if result_path.exists():scientific_pass=json.loads(result_path.read_text()).get("status")=="passed"
        execution["scientific_result_passed"]=scientific_pass
    except BaseException as exc:
        execution.update({"status":"failed","exception":type(exc).__name__,
                          "message":str(exc),"traceback":traceback.format_exc()})
        if proc is not None and alive_group(proc.pid):
            os.killpg(proc.pid,signal.SIGKILL)
            try:proc.wait(timeout=5)
            except BaseException:pass
            execution["termination_confirmed"]=not alive_group(proc.pid)
    execution["parent_seconds_before_archive"]=time.monotonic()-start
    jsave(out/"EXECUTION.json",execution)
    rows=[]
    for path in sorted(out.rglob("*")):
        if path.is_symlink():raise ValueError("unexpected output symlink; preserve directory")
        if path.is_file():
            data=path.read_bytes()
            rows.append({"path":str(path.relative_to(out)),"bytes":len(data),"sha256":sha(data)})
    jsave(out/"FILE_MANIFEST.json",{"files":rows,"payload_count":len(rows),
                                  "total_payload_bytes":sum(r["bytes"] for r in rows)})
    archive=out.parent/(out.name+".original.zip")
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for row in rows:z.write(out/row["path"],row["path"])
        z.write(out/"FILE_MANIFEST.json","FILE_MANIFEST.json")
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise OSError("archive CRC; preserve prefix")
        for row in rows:
            data=z.read(row["path"])
            if len(data)!=row["bytes"] or sha(data)!=row["sha256"]:raise OSError("archive payload mismatch")
    archive_data=archive.read_bytes();transport=len(archive_data)<=ZIP_BYTES
    ok=(scientific_pass and exit_code==0 and execution.get("termination_confirmed") and
        execution.get("limits_readback_matches") and execution.get("child_source_matches") and transport)
    receipt={"status":"passed" if ok else "failed","scientific_result_passed":scientific_pass,
      "execution":execution,"archive_path":str(archive),"archive_bytes":len(archive_data),
      "archive_sha256":sha(archive_data),"payload_count":len(rows),"archive_entries":len(rows)+1,
      "transport_gate_limit":ZIP_BYTES,"transport_gate_passed":transport,
      "post_archive_seconds":time.monotonic()-start,"source_manifest_sha256":a.expected_manifest,
      "published_commit":a.published_commit,"library_uploaded":False,
      "scope":"one manufactured-gradient qualification; no model/data/old study calls"}
    jsave(out.parent/(out.name+".RECEIPT.json"),receipt)
    print(json.dumps(receipt,sort_keys=True),flush=True)
    return 0 if ok else 1
if __name__=="__main__":raise SystemExit(main())
