"""Transport only: exact inputs and one bounded real-model qualification.

The builder appends run(frozen_packet) after the actual native binary qualifies.
No model, objective, budget or native authority is created here.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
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


def direct_children(pid):
    """Prefer per-task child lists; restricted procfs may omit this optional file."""
    try:
        children = set()
        for task in Path(f"/proc/{pid}/task").iterdir():
            raw = (task/"children").read_text()
            if len(raw)>65536:
                raise RuntimeError("unexpected scientific child-list size")
            children.update(int(value) for value in raw.split())
        return children
    except FileNotFoundError:
        # Read only numeric PID/PPid metadata, never command arguments or env.
        # Only records whose PPid is this already-frozen owned process are used.
        children = set()
        for root in Path("/proc").iterdir():
            if not root.name.isdigit():
                continue
            try:
                fields = (root/"stat").read_text().rpartition(") ")[2].split()
            except (FileNotFoundError,ProcessLookupError,PermissionError):
                continue
            if len(fields)>1 and int(fields[1])==pid:
                children.add(int(root.name))
        return children


def kill_scientific_tree(process):
    """Freeze owned parents before enumerating children, then kill child-first.

    NativeRunner starts its own session. One killpg would miss those native
    descendants. Follow this Popen tree; a restricted-procfs fallback reads only
    numeric parent relationships and never signals unrelated host processes.
    """
    if process.poll() is not None:
        return []
    pending, frozen, stop_unconfirmed = [process.pid], [], []
    try:
        while pending:
            pid = pending.pop()
            if pid in frozen:
                continue
            try:
                os.kill(pid,signal.SIGSTOP)
            except ProcessLookupError:
                continue
            frozen.append(pid)
            stop_deadline = time.perf_counter()+0.5
            while True:
                try:
                    state = Path(f"/proc/{pid}/stat").read_text().rpartition(") ")[2].split()[0]
                except FileNotFoundError:
                    break
                if state in ("T","t","Z"):
                    break
                if time.perf_counter()>=stop_deadline:
                    stop_unconfirmed.append(pid)
                    break
                time.sleep(.002)
            pending.extend(direct_children(pid))
    finally:
        for pid in reversed(frozen):
            try:
                os.kill(pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
        process.wait(timeout=5)
    if stop_unconfirmed:
        raise RuntimeError("owned parent stop was unconfirmed before child enumeration")
    return frozen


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
    return dict(group=group,visibility="public" if group=="completion_public" else "private",
                original_private_archive=dict(file=target.name,**original),parts=parts)


def run(packet):
    began = time.perf_counter()
    if packet["schema"] != "hepta.completion-control-transport-packet.v1":
        raise ValueError("transport packet schema")
    base = Path.cwd()/"completion_control_work"
    base.mkdir(mode=0o700,exist_ok=False)
    repo,inputs,logs,archives,artifacts = [base/name for name in
        ("science_repo","private_inputs","logs","private_archives","artifacts")]
    for path in (repo,inputs,logs,archives,artifacts):
        path.mkdir(mode=0o700)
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
        if Path(name).name != name:
            raise ValueError("private input basename")
        source = private_root/name
        require_identity(source,record)
        destination = inputs/name
        descriptor = os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(descriptor,"wb") as stream:
            stream.write(source.read_bytes())
        require_identity(destination,record)
        input_before[name] = record
    native_name = packet["native_basename"]
    native = inputs/native_name
    if native_name not in input_before or native.read_bytes()[:4] != b"\x7fELF":
        raise ValueError("frozen native ELF input absent")
    native.chmod(stat.S_IRUSR|stat.S_IXUSR)
    scientific = repo/packet["scientific_directory"]
    run_freeze = repo/packet["run_freeze_path"]
    require_identity(run_freeze,packet["run_freeze_identity"])
    stdout,stderr = logs/"qualify.stdout.log",logs/"qualify.stderr.log"
    public,private = base/"public_results",base/"private_results"
    command = [sys.executable,"-B",str(scientific/"qualify_control.py"),"--repo",str(repo),
        "--run-freeze",str(run_freeze),"--expected-run-freeze-sha256",packet["run_freeze_identity"]["sha256"],
        "--private-inputs",str(inputs),"--native",str(native),
        "--public-output",str(public),"--private-output",str(private)]
    allowed = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,allowed[:min(2,len(allowed))])
    soft,hard = resource.getrlimit(resource.RLIMIT_AS)
    bound = min(2*1024**3,soft if soft!=resource.RLIM_INFINITY else 2*1024**3,
                hard if hard!=resource.RLIM_INFINITY else 2*1024**3)
    resource.setrlimit(resource.RLIMIT_AS,(bound,bound))
    environment = dict(os.environ,OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",OPENBLAS_NUM_THREADS="1",
                       PYTHONDONTWRITEBYTECODE="1")
    started,timeout,killed,launch_error = time.perf_counter(),False,[],None
    process = None
    with stdout.open("xb") as out,stderr.open("xb") as err:
        try:
            process = subprocess.Popen(command,stdout=out,stderr=err,env=environment,cwd=base,start_new_session=True)
            process.wait(timeout=240)
        except subprocess.TimeoutExpired:
            timeout = True
            killed = kill_scientific_tree(process)
        except OSError as error:
            launch_error = dict(type=type(error).__name__,message=str(error)[:1024])
            if process is not None and process.poll() is None:
                killed = kill_scientific_tree(process)
    exit_code = None if process is None else process.returncode
    scientific_seconds = time.perf_counter()-started
    sources_unchanged = all(identity(repo/name)==row for name,row in source_before.items())
    inputs_unchanged = all(identity(inputs/name)==row and identity(private_root/name)==row
                           for name,row in input_before.items())
    public_files = [("sources/"+name,repo/name) for name in source_before]
    public_files += [("logs/"+path.name,path) for path in (stdout,stderr)]
    if public.exists():
        for relative in packet["public_result_paths"]:
            path = public/relative
            if Path(relative).is_absolute() or ".." in Path(relative).parts:
                raise ValueError("public result path escaped its directory")
            if path.is_file():
                public_files.append(("results/"+relative,path))
        actual = {str(path.relative_to(public)) for path in public.rglob("*") if path.is_file()}
        unexpected = sorted(actual-set(packet["public_result_paths"]))
    else:
        unexpected = []
    qualification = public/"QUALIFICATION.json"
    qualification_read_error = None
    try:
        scientific_passed = qualification.is_file() and json.loads(qualification.read_text()).get("passed") is True
    except (OSError,ValueError) as error:
        scientific_passed = False
        qualification_read_error = dict(type=type(error).__name__,message=str(error)[:1024])
    receipt = dict(schema="hepta.completion-control-transport-receipt.v1",command=command,
        run_freeze=packet["run_freeze_identity"],scientific_exit_code=exit_code,launch_error=launch_error,
        scientific_timeout=timeout,scientific_deadline_seconds=240,scientific_seconds=scientific_seconds,
        killed_owned_processes=killed,scientific_passed=scientific_passed,
        source_before=source_before,input_before=input_before,sources_unchanged=sources_unchanged,
        inputs_unchanged=inputs_unchanged,unexpected_public_files=unexpected,
        qualification_read_error=qualification_read_error,
        affinity=sorted(os.sched_getaffinity(0)),inherited_per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        whole_tree_memory_cap_in_external_runtime_receipt=True,
        private_tensor_content_in_public_archive=False)
    receipt_path = base/"RUN_RECEIPT.json"
    write_json(receipt_path,receipt)
    public_files.append((receipt_path.name,receipt_path))
    groups = [archive("completion_public",public_files,archives,artifacts)]
    if private.exists():
        tensor_files,owner_files = [],[]
        for path in private.rglob("*"):
            if path.is_file():
                relative = str(path.relative_to(private))
                (tensor_files if path.suffix==".pt" else owner_files).append((relative,path))
        groups.append(archive("completion_private_tensors",tensor_files,archives,artifacts))
        groups.append(archive("completion_private_owners",owner_files,archives,artifacts))
    all_artifact_bytes = sum(row["bytes"] for group in groups for row in group["parts"])
    success = (exit_code==0 and not timeout and scientific_passed and sources_unchanged
               and inputs_unchanged and not unexpected and all_artifact_bytes<=96*1024*1024)
    outer = dict(schema="hepta.completion-control-artifact-manifest.v1",passed=success,groups=groups,
        all_artifact_bytes=all_artifact_bytes,total_transport_seconds=time.perf_counter()-began,
        original_archives_retained_in_private_work_directory=True,
        scientific_reexecution_on_packaging_failure=False)
    write_json(artifacts/"completion_artifact_manifest.json",outer)
    print(json.dumps(dict(passed=success,scientific_exit_code=exit_code,
        scientific_seconds=scientific_seconds,artifact_directory=str(artifacts),groups=groups)))
    raise SystemExit(0 if success else 1)
