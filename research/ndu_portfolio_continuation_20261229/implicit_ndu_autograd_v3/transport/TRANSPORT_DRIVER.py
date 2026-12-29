"""Bounded public scalar qualification in an owned OS process."""
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback
import zipfile
import zlib

AS_BYTES = 17179869184
SUPERVISOR_SHA = "ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403"

def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def file_identity(path):
    return dict(path=str(path), **identity(path.read_bytes()))

def write(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def document(path, value):
    write(path, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode())

def run(packet):
    os.umask(0o077)
    root = Path.cwd()
    work = root/"implicit_ndu_qualification_work"
    work.mkdir(mode=0o700, exist_ok=False)
    sources, results, logs = work/"sources", work/"results", work/"logs"
    logs.mkdir(mode=0o700)
    before = {}
    for name, row in packet["sources"].items():
        if Path(name).name != name or not name or row["identity"]["bytes"] > 65536:
            raise ValueError("bounded source basename")
        raw = zlib.decompress(base64.b85decode(row["compressed_b85"]))
        if identity(raw) != row["identity"]:
            raise ValueError("source packet identity: "+name)
        write(sources/name, raw)
        before[name] = identity(raw)
    freeze = sources/packet["scientific_freeze_name"]
    if identity(freeze.read_bytes()) != packet["scientific_freeze_identity"]:
        raise ValueError("scientific freeze identity")
    scientific = json.loads(freeze.read_text())
    if len(scientific["files"]) != 6:
        raise ValueError("six scientific sources required")
    for name, expected in scientific["files"].items():
        if before[name] != expected:
            raise ValueError("scientific source identity")
    supervisor = sources/"completion_control_supervisor_v1.py"
    if identity(supervisor.read_bytes())["sha256"] != SUPERVISOR_SHA:
        raise ValueError("qualified subreaper identity")
    observed = json.loads((sources/"PRIOR_ENVIRONMENT.json").read_text())
    if observed["torch_version"] != packet["expected_torch_version"]:
        raise ValueError("prior exact Torch version")
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise RuntimeError("no allowed CPU")
    os.sched_setaffinity(0, allowed[:1])
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    if any(x != resource.RLIM_INFINITY and x < AS_BYTES for x in (soft, hard)):
        raise RuntimeError("inherited AS below declared contract")
    resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
    resources = dict(affinity=sorted(os.sched_getaffinity(0)),
        per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        whole_tree_memory_cap_claim=False,
        resource_scope="owned driver and inherited descendants; AS is per process")
    document(work/"RESOURCES.json", resources)
    command = [sys.executable, "-B", str(sources/"qualify.py"),
        "--output", str(results), "--source-freeze", str(freeze),
        "--freeze-sha256", packet["scientific_freeze_identity"]["sha256"],
        "--expected-torch-version", packet["expected_torch_version"],
        "--expected-as-bytes", str(AS_BYTES)]
    command_file, supervision_file = work/"SUPERVISOR_COMMAND.json", work/"SUPERVISOR_RECEIPT.json"
    document(command_file, dict(schema="hepta.completion-supervisor-command.v1",
        argv=command, deadline_seconds=240,
        stdout=str(logs/"qualification.stdout.log"),
        stderr=str(logs/"qualification.stderr.log")))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
    began = time.monotonic()
    process, code, error = None, None, None
    with (logs/"supervisor.stdout.log").open("xb") as stdout, (logs/"supervisor.stderr.log").open("xb") as stderr:
        try:
            process = subprocess.Popen([sys.executable, "-B", str(supervisor),
                "--config", str(command_file), "--receipt", str(supervision_file)],
                stdout=stdout, stderr=stderr, env=env, start_new_session=True)
            code = process.wait(timeout=248)
        except BaseException as exc:
            error = dict(type=type(exc).__name__, message=str(exc)[:512],
                traceback=traceback.format_exc()[-4096:])
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    code = process.wait(timeout=7)
                except subprocess.TimeoutExpired:
                    process.kill()
                    code = process.wait(timeout=2)
    supervision = None
    if supervision_file.is_file() and supervision_file.stat().st_size <= 65536:
        supervision = json.loads(supervision_file.read_text())
    quiescent = isinstance(supervision, dict) and supervision.get("complete_tree_quiescent") is True
    receipt = dict(schema="hepta.implicit-ndu-transport-run.v1",
        command=command, supervisor_returncode=code, transport_error=error,
        supervision=supervision, whole_tree_quiescent_before_artifact_io=quiescent,
        elapsed_through_supervision_seconds=time.monotonic()-began,
        resources=resources, source_before=before, passed=False,
        scientific_execution_attempts=1, model_calls=0, native_calls=0,
        parameter_updates=0, no_automatic_scientific_retry=True)
    if not quiescent:
        document(root/"bundle_receipt.json", receipt)
        raise RuntimeError("owned process tree quiescence unproved; artifact I/O refused")
    after = {name:identity((sources/name).read_bytes()) for name in before}
    receipt["source_after"], receipt["sources_unchanged"] = after, before == after
    files, actual_results, artifact_errors = {}, [], []
    if results.is_dir():
        for path in sorted(results.iterdir()):
            if path.is_symlink() or not path.is_file() or path.name not in packet["public_result_names"]:
                artifact_errors.append(dict(path=path.name,reason="unexpected result path"))
                continue
            if path.stat().st_size > 4*1024*1024:
                artifact_errors.append(dict(path=path.name,reason="result exceeds frozen JSON bound"))
                continue
            files["results/"+path.name] = path
            actual_results.append(path.name)
    report = None
    if "QUALIFICATION.json" in actual_results:
        try:
            report = json.loads((results/"QUALIFICATION.json").read_text())
        except (ValueError, UnicodeDecodeError) as exc:
            artifact_errors.append(dict(path="QUALIFICATION.json",reason=type(exc).__name__))
    receipt["qualification_report_present"] = report is not None
    receipt["scientific_passed"] = isinstance(report, dict) and report.get("passed") is True
    receipt["public_result_names_present"] = actual_results
    receipt["artifact_errors"] = artifact_errors
    receipt["complete_public_result_set"] = set(actual_results) == set(packet["public_result_names"])-{"FAILED.json"}
    receipt["passed"] = (code == 0 and error is None and supervision.get("passed") is True
        and before == after and receipt["scientific_passed"] and not artifact_errors and receipt["complete_public_result_set"])
    if isinstance(report, dict):
        receipt["qualification_schema"] = report.get("schema")
        receipt["preserved_counts"] = {k:report.get(k) for k in packet["expected_counts"]}
        receipt["counts_match"] = all(report.get(k) == v for k,v in packet["expected_counts"].items())
        receipt["passed"] = receipt["passed"] and receipt["counts_match"] and report.get("schema") == packet["qualification_schema"]
    document(work/"RUN_RECEIPT.json", receipt)
    files.update({"sources/"+name:sources/name for name in before})
    files.update({"logs/"+path.name:path for path in logs.iterdir() if path.is_file()})
    for name in ["RESOURCES.json", "SUPERVISOR_COMMAND.json", "SUPERVISOR_RECEIPT.json", "RUN_RECEIPT.json"]:
        files[name] = work/name
    archive = root/"implicit_ndu_public_results.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as out:
        for name,path in sorted(files.items()):
            out.write(path, name)
    with zipfile.ZipFile(archive) as check:
        if check.testzip() is not None or set(check.namelist()) != set(files):
            raise RuntimeError("public archive integrity")
    within_cap = archive.stat().st_size <= 32*1024*1024
    bundle = dict(schema="hepta.implicit-ndu-public-bundle-receipt.v1",
        passed=receipt["passed"] and within_cap, archive=file_identity(archive),
        archive_within_profile_cap=within_cap, complete_tree_quiescent=True,
        files={name:file_identity(path) for name,path in sorted(files.items())},
        source_freeze=packet["scientific_freeze_identity"],
        expected_torch_version=packet["expected_torch_version"],
        aggregate_memory_cap_claim=False, private_inputs=0,
        whole_transport_seconds=time.monotonic()-began,
        scientific_retry_performed=False)
    document(root/"bundle_receipt.json", bundle)
    print(json.dumps(dict(passed=bundle["passed"],archive=bundle["archive"],
        scientific_report_passed=receipt["scientific_passed"],source_identity_passed=before==after,
        complete_tree_quiescent=True,model_calls=0,native_calls=0,parameter_updates=0)))
    return 0 if bundle["passed"] else 1

if __name__ == "__main__":
    packet_path = Path(sys.argv[1])
    if packet_path.stat().st_size > 512*1024:
        raise ValueError("bounded transport packet")
    raise SystemExit(run(json.loads(packet_path.read_text())))
