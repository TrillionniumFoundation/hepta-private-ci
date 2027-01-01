"""Transport only: one frozen four-model functional-joint qualification.

This dedicated OS process reads its exact packet by filename. The unchanged
qualified Linux subreaper owns the scientific tree. Notebook limits are untouched.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import zipfile
import zlib


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def write_json(path,value):
    raw = (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
    return identity(path)


def require_identity(path,expected):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or identity(path) != expected:
        raise ValueError("frozen input identity differs: "+str(path))


def observe_tree_memory_limit():
    """Report actual cgroup observations; AS is never called an aggregate cap."""
    try:
        rows = [line for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")]
        if len(rows)!=1:
            raise ValueError("one unified cgroup membership was not observed")
        relative = rows[0].split(":",2)[2].lstrip("/")
        if ".." in Path(relative).parts:
            raise ValueError("unexpected cgroup path")
        group = Path("/sys/fs/cgroup")/relative
        maximum = (group/"memory.max").read_text().strip()
        members = (group/"cgroup.procs").read_text().splitlines()
        present = str(os.getpid()) in members
        limit = int(maximum) if maximum.isdigit() else None
        return dict(observed=True,pid=os.getpid(),membership=rows[0],path=str(group),
            memory_max_raw=maximum,memory_max_bytes=limit,driver_present_in_cgroup=present,
            aggregate_two_gib_limit_observed=present and limit==2147483648,
            cpu_max=(group/"cpu.max").read_text().strip(),
            scope="observed Linux cgroup; frozen descendants inherit membership; per-process AS is separate")
    except (OSError,ValueError) as error:
        return dict(observed=False,aggregate_two_gib_limit_observed=False,
            error_type=type(error).__name__,error=str(error)[:512],
            scope="aggregate cgroup limit not established; only declared per-process AS is required")


def archive(group,files,archive_root,artifacts):
    target = archive_root/(group+".zip")
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as handle:
        for name,path in sorted(files):
            if Path(path).is_symlink() or not Path(path).is_file():
                raise ValueError("archive member is not a regular owned file")
            handle.write(path,name)
    with zipfile.ZipFile(target) as handle:
        if handle.testzip() is not None:
            raise ValueError("archive CRC failure")
    original = identity(target)
    parts, raw = [],target.read_bytes()
    size = len(raw) if len(raw)<=4*1024*1024 else 2*1024*1024
    for number,start in enumerate(range(0,len(raw),size)):
        name = target.name if len(raw)<=4*1024*1024 else target.name+f".part{number:03d}"
        part = artifacts/name
        with part.open("xb") as stream:
            stream.write(raw[start:start+size])
        parts.append(dict(file=name,**identity(part)))
    joined = b"".join((artifacts/row["file"]).read_bytes() for row in parts)
    if dict(bytes=len(joined),sha256=hashlib.sha256(joined).hexdigest()) != original:
        raise ValueError("mechanical artifact parts do not reassemble exactly")
    return dict(group=group,visibility="public" if group=="four_joint_functional_public" else "private",
                original_private_archive=dict(file=target.name,**original),parts=parts)


def run(packet):
    began = time.perf_counter()
    if packet["schema"] != "hepta.four-functional-joint-transport-packet.v1":
        raise ValueError("transport packet schema")
    base = Path.cwd()/"four_joint_functional_work"
    base.mkdir(mode=0o700,exist_ok=False)
    repo,inputs,logs,archives,artifacts = [base/name for name in
        ("science_repo","private_inputs","logs","private_archives","artifacts")]
    for path in (repo,inputs,logs,archives,artifacts):
        path.mkdir(mode=0o700)
    for name in ("old","video"):
        (inputs/name).mkdir(mode=0o700)
    private_root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve(strict=True)
    source_before = {}
    for relative,record in packet["sources"].items():
        path = repo/relative
        if Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise ValueError("source path escaped repository")
        raw = zlib.decompress(base64.b85decode(record["compressed_b85"]))
        if dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()) != record["identity"]:
            raise ValueError("transport scientific-source identity")
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        source_before[relative] = identity(path)
    input_before = {}
    for name,record in packet["private_inputs"].items():
        if Path(name).name != name or record["group"] not in ("old","video"):
            raise ValueError("private input basename")
        source = private_root/name
        require_identity(source,record["identity"])
        destination = inputs/record["group"]/name
        descriptor = os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(descriptor,"wb") as stream:
            stream.write(source.read_bytes())
        require_identity(destination,record["identity"])
        input_before[name] = record
    scientific = repo/packet["scientific_directory"]
    run_freeze = repo/packet["run_freeze_path"]
    require_identity(run_freeze,packet["run_freeze_identity"])
    frozen_run = json.loads(run_freeze.read_text())
    if (frozen_run["schema"] != "hepta.four-functional-joint-run-freeze.v1"
            or frozen_run["private_inputs"] != packet["private_inputs"]
            or frozen_run["public_result_paths"] != packet["public_result_paths"]
            or frozen_run["source_freeze"] != dict(path=packet["source_freeze_path"],**packet["source_freeze_identity"])):
        raise ValueError("run input, result whitelist or source declaration changed")
    source_freeze = repo/packet["source_freeze_path"]
    require_identity(source_freeze,packet["source_freeze_identity"])
    if frozen_run["cgroup_policy"]!="observe-report-do-not-infer-from-AS":
        raise ValueError("whole-tree observation policy changed")
    actual_tree_limit = observe_tree_memory_limit()
    tree_limit_path = base/"TREE_MEMORY_OBSERVATION.json"
    write_json(tree_limit_path,actual_tree_limit)
    stdout,stderr = logs/"qualify.stdout.log",logs/"qualify.stderr.log"
    results = base/"results"
    command = [sys.executable,"-B",str(scientific/"qualify_four_joint.py"),"--mode","full",
        "--repo",str(repo),"--three-inputs",str(inputs/"old"),"--video-inputs",str(inputs/"video"),
        "--output",str(results),"--source-freeze",str(source_freeze),
        "--freeze-sha256",packet["source_freeze_identity"]["sha256"]]
    allowed = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,allowed[:min(2,len(allowed))])
    soft,hard = resource.getrlimit(resource.RLIMIT_AS)
    bound = min(2*1024**3,soft if soft!=resource.RLIM_INFINITY else 2*1024**3,
                hard if hard!=resource.RLIM_INFINITY else 2*1024**3)
    resource.setrlimit(resource.RLIMIT_AS,(bound,bound))
    environment = dict(os.environ,OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",OPENBLAS_NUM_THREADS="1",
                       PYTHONDONTWRITEBYTECODE="1")
    supervisor_path = repo/packet["supervisor_path"]
    if (packet["supervisor_path"] not in source_before
            or frozen_run["supervisor"] != dict(path=packet["supervisor_path"],
                **source_before[packet["supervisor_path"]])):
        raise ValueError("dedicated supervisor source is not in the exact transport inputs")
    supervisor_config = base/"SUPERVISOR_COMMAND.json"
    supervisor_receipt = base/"SUPERVISOR_RECEIPT.json"
    write_json(supervisor_config,dict(schema="hepta.completion-supervisor-command.v1",argv=command,
        deadline_seconds=240,stdout=str(stdout),stderr=str(stderr)))
    supervisory_command = [sys.executable,"-B",str(supervisor_path),"--config",str(supervisor_config),
                           "--receipt",str(supervisor_receipt)]
    supervisor_stdout,supervisor_stderr = logs/"supervisor.stdout.log",logs/"supervisor.stderr.log"
    started,launch_error = time.perf_counter(),None
    process = None
    with supervisor_stdout.open("xb") as out,supervisor_stderr.open("xb") as err:
        try:
            process = subprocess.Popen(supervisory_command,stdout=out,stderr=err,env=environment,
                                       cwd=base,start_new_session=True)
            process.wait(timeout=248)
        except subprocess.TimeoutExpired:
            launch_error = dict(type="SupervisorDeadline",message="240s scientific + bounded cleanup envelope expired")
            process.terminate()
            try:
                process.wait(timeout=7)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)
        except OSError as error:
            launch_error = dict(type=type(error).__name__,message=str(error)[:1024])
            if process is not None and process.poll() is None:
                process.terminate()
                process.wait(timeout=7)
    supervisor_code = None if process is None else process.returncode
    supervisor_wall = time.perf_counter()-started
    supervision = None
    try:
        if supervisor_receipt.is_file() and supervisor_receipt.stat().st_size<=65536:
            supervision = json.loads(supervisor_receipt.read_text())
    except (OSError,ValueError):
        pass
    if not isinstance(supervision,dict) or supervision.get("complete_tree_quiescent") is not True:
        # No artifact/log reads, hashes or archives while an owned descendant may write.
        failure = dict(schema="hepta.four-functional-joint-artifact-manifest.v1",passed=False,groups=[],
            reason="owned scientific tree quiescence unconfirmed; artifact I/O refused",
            supervisor_returncode=supervisor_code,launch_error=launch_error,
            original_work_directory_retained=True,scientific_reexecution=False)
        write_json(artifacts/"four_joint_functional_artifact_manifest.json",failure)
        print(json.dumps(failure))
        raise SystemExit(1)
    exit_code = supervision["scientific_exit_code"]
    scientific_seconds = supervision["scientific_seconds"]
    timeout = supervision["scientific_timeout"]
    killed = supervision["cleanup"]["killed_pids"]
    sources_unchanged = all(identity(repo/name)==row for name,row in source_before.items())
    inputs_unchanged = all(identity(inputs/row["group"]/name)==row["identity"]
                           and identity(private_root/name)==row["identity"]
                           for name,row in input_before.items())
    public_files = [("sources/"+name,repo/name) for name in source_before]
    public_files += [("logs/"+path.name,path) for path in
                     (stdout,stderr,supervisor_stdout,supervisor_stderr) if path.is_file()]
    public_files += [(path.name,path) for path in (supervisor_config,supervisor_receipt,tree_limit_path)]
    private_files = []
    if results.exists():
        for relative in packet["public_result_paths"]:
            path = results/relative
            if Path(relative).is_absolute() or ".." in Path(relative).parts:
                raise ValueError("public result path escaped its directory")
            if path.is_file():
                public_files.append(("results/"+relative,path))
        for path in results.rglob("*"):
            if path.is_file():
                relative = str(path.relative_to(results))
                if relative not in packet["public_result_paths"]:
                    private_files.append((relative,path))
    qualification = results/"QUALIFICATION.json"
    qualification_read_error = None
    try:
        scientific_passed = qualification.is_file() and json.loads(qualification.read_text()).get("passed") is True
    except (OSError,ValueError) as error:
        scientific_passed = False
        qualification_read_error = dict(type=type(error).__name__,message=str(error)[:1024])
    receipt = dict(schema="hepta.four-functional-joint-transport-receipt.v1",command=command,
        run_freeze=packet["run_freeze_identity"],scientific_exit_code=exit_code,launch_error=launch_error,
        scientific_timeout=timeout,scientific_deadline_seconds=240,scientific_seconds=scientific_seconds,
        killed_owned_processes=killed,scientific_passed=scientific_passed,
        source_before=source_before,input_before=input_before,sources_unchanged=sources_unchanged,
        inputs_unchanged=inputs_unchanged,unlisted_result_files_retained_privately=len(private_files),
        qualification_read_error=qualification_read_error,
        affinity=sorted(os.sched_getaffinity(0)),inherited_per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        supervisor_command=supervisory_command,supervisor_returncode=supervisor_code,
        supervisor_wall_seconds=supervisor_wall,supervision=supervision,
        process_tree_quiescent_before_artifact_io=True,
        whole_tree_memory_enforcement=actual_tree_limit,
        private_tensor_content_in_public_archive=False,
        scientific_launch_count=int(supervision["scientific_leader_pid"] is not None),
        training_updates=0,native_ndu_invocations=0)
    receipt_path = base/"RUN_RECEIPT.json"
    write_json(receipt_path,receipt)
    public_files.append((receipt_path.name,receipt_path))
    groups = [archive("four_joint_functional_public",public_files,archives,artifacts)]
    tensor_files = [(name,path) for name,path in private_files if path.suffix==".pt"]
    owner_files = [(name,path) for name,path in private_files if path.suffix!=".pt"]
    if tensor_files:
        groups.append(archive("four_joint_functional_private_tensors",tensor_files,archives,artifacts))
    if owner_files:
        groups.append(archive("four_joint_functional_private_state",owner_files,archives,artifacts))
    all_artifact_bytes = sum(row["bytes"] for group in groups for row in group["parts"])
    success = (supervisor_code==0 and supervision["passed"] and launch_error is None
               and exit_code==0 and not timeout and scientific_passed and sources_unchanged
               and inputs_unchanged and all_artifact_bytes<=96*1024*1024)
    outer = dict(schema="hepta.four-functional-joint-artifact-manifest.v1",passed=success,groups=groups,
        all_artifact_bytes=all_artifact_bytes,total_transport_seconds=time.perf_counter()-began,
        original_archives_retained_in_private_work_directory=True,
        scientific_reexecution_on_packaging_failure=False)
    write_json(artifacts/"four_joint_functional_artifact_manifest.json",outer)
    print(json.dumps(dict(passed=success,scientific_exit_code=exit_code,
        scientific_seconds=scientific_seconds,artifact_directory=str(artifacts),groups=groups)))
    raise SystemExit(0 if success else 1)


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet",required=True)
    parser.add_argument("--output-root",required=True)
    args = parser.parse_args()
    if Path(args.output_root).resolve(strict=True) != Path.cwd().resolve():
        raise ValueError("dedicated transport driver must start in its declared output directory")
    raw = Path(args.packet).read_bytes()
    if len(raw)>1048576:
        raise ValueError("bounded frozen transport packet required")
    os.umask(0o077)
    run(json.loads(raw))


if __name__ == "__main__":
    main()
