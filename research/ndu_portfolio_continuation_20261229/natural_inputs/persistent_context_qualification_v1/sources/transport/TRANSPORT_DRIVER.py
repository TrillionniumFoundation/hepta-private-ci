"""One frozen persistent-context qualification; failures retain complete available evidence."""
import base64
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback
import zlib

from transport_io import (PUBLIC_NAMES, OPTIONAL_PUBLIC_NAMES, PRIVATE_NAMES, collect_results, document,
    file_identity, identity, make_archives, read_exact, safe_relative, write)

AS_BYTES = 16 * 1024 ** 3
SUPERVISOR_SHA = "ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403"
QUALIFIER = "research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/qualify_context.py"


def materialize(packet, work):
    before = {}
    if len(packet["sources"]) != packet["source_count"] or not 24 <= len(packet["sources"]) <= 48:
        raise ValueError("bounded exact packet member count")
    total = 0
    for name, row in sorted(packet["sources"].items()):
        safe_relative(name)
        expected = row["identity"]
        if type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= 256*1024:
            raise ValueError("packet member bound")
        compressed = base64.b85decode(row["compressed_b85"])
        decoder = zlib.decompressobj()
        raw = decoder.decompress(compressed, expected["bytes"]+1)
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or identity(raw) != expected:
            raise ValueError("exact compressed packet member: "+name)
        total += len(raw)
        if total > 2*1024*1024:
            raise ValueError("packet uncompressed budget")
        write(work/name, raw)
        before[name] = identity(raw)
    for name in ("TRANSPORT_DRIVER.py", "transport_io.py"):
        read_exact(Path(__file__).with_name(name), before["transport/"+name])
    freeze = work/packet["scientific_freeze_path"]
    if file_identity(freeze) != packet["scientific_freeze_identity"]:
        raise ValueError("exact scientific freeze")
    scientific = json.loads(freeze.read_bytes())
    if scientific["schema"] != "hepta.persistent-context-qualification-source-freeze.v1" or len(scientific["files"]) != 21:
        raise ValueError("twenty-one frozen scientific sources")
    for row in scientific["files"]:
        safe_relative(row["relative_path"])
        if before["science_repo/"+row["relative_path"]] != dict(bytes=row["bytes"], sha256=row["sha256"]):
            raise ValueError("canonical scientific source mapping")
    supervisor = work/"transport/completion_control_supervisor_v1.py"
    if before["transport/completion_control_supervisor_v1.py"]["sha256"] != SUPERVISOR_SHA:
        raise ValueError("qualified exact supervisor")
    return before, freeze, supervisor


def prepare_inputs(packet, work):
    source_root=Path(os.environ.get("HEPTA_PRIVATE_INPUT_ROOT",packet["rog_private_input_directory"])).resolve()
    declarations=packet["private_inputs"]
    model_names=set(packet["model_input_names"]);prior_names=set(packet["prior_input_names"])
    if len(declarations)!=14 or len(model_names)!=8 or len(prior_names)!=6:
        raise ValueError("eight original inputs and six immutable prior reports")
    if model_names & prior_names or set(declarations)!=model_names|prior_names:
        raise ValueError("exact fourteen input roles")
    output,prior_root=work/"private_inputs",work/"prior_inputs"
    output.mkdir(mode=0o700);prior_root.mkdir(mode=0o700)
    before,copies={},{}
    for name,expected in sorted(declarations.items()):
        if Path(name).name!=name:raise ValueError("input basename")
        raw=read_exact(source_root/name,expected)
        target=(output if name in model_names else prior_root)/name
        write(target,raw);before[name]=identity(raw);copies[name]=target
    if before["INPUT_MANIFEST.json"]["sha256"]!=packet["input_manifest_sha256"]:
        raise ValueError("unchanged train manifest")
    original=work/packet["original_dependency_manifest"]
    raw=read_exact(original,packet["dependency_manifest_identity"])
    declaration=json.loads(raw)
    if declaration["schema"]!="hepta.persistent-context-actual-dependencies.v1":
        raise ValueError("immutable dependency schema")
    if len(declaration["files"])!=6 or {r["relative_path"] for r in declaration["files"]}!=prior_names:
        raise ValueError("six exact prior report names")
    for row in declaration["files"]:
        expected={k:row[k] for k in ("bytes","sha256")}
        if before[row["relative_path"]]!=expected:raise ValueError("prior report identity")
    path=prior_root/"ACTUAL_DEPENDENCIES_V1.json"
    write(path,raw)
    return source_root,output,prior_root,before,copies,path,file_identity(path)

def resource_contract():
    allowed=sorted(os.sched_getaffinity(0))
    if not allowed:raise RuntimeError("no allowed CPU")
    os.sched_setaffinity(0,allowed[:1])
    inherited=resource.getrlimit(resource.RLIMIT_AS)
    if any(x!=resource.RLIM_INFINITY and x<AS_BYTES for x in inherited):
        raise RuntimeError("inherited AS below fixed sixteen-GiB contract")
    resource.setrlimit(resource.RLIMIT_AS,(AS_BYTES,AS_BYTES))
    found=[x.split("::",1)[1] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::")]
    if len(found)!=1:raise RuntimeError("one actual cgroup v2 membership")
    root=Path("/sys/fs/cgroup")/found[0].lstrip("/")
    memory=(root/"memory.max").read_text().strip();cpu=(root/"cpu.max").read_text().strip()
    own=str(os.getpid()) in (root/"cgroup.procs").read_text().split()
    if memory!="2147483648" or not own:raise RuntimeError("actual whole-tree two-GiB cgroup required")
    return dict(affinity=sorted(os.sched_getaffinity(0)),per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        cgroup_path=str(root),memory_max=memory,cpu_max=cpu,own_pid=os.getpid(),own_pid_present=own,
        aggregate_limit_read_from_live_cgroup=True,not_inferred_from_request_or_AS=True,
        torch_threads_requested=1,torch_interop_threads_requested=1,
        internal_acceptance_seconds=180,whole_scientific_tree_timeout_seconds=240,external_H_timeout_seconds=600)

def run(packet):
    transport_started=time.monotonic();host_phases={}
    os.umask(0o077)
    if packet["schema"]!="hepta.persistent-context-transport-packet.v1":
        raise ValueError("transport packet schema")
    work=Path.cwd()/"persistent_context_work";work.mkdir(mode=0o700,exist_ok=False)
    phase=time.monotonic()
    resources=resource_contract();document(work/"RESOURCES.json",resources)
    host_phases["resource_establishment_seconds"]=time.monotonic()-phase
    phase=time.monotonic();before,freeze,supervisor=materialize(packet,work)
    host_phases["source_materialization_validation_seconds"]=time.monotonic()-phase
    phase=time.monotonic()
    input_root,inputs,priors,input_before,copied_inputs,dependencies,dependency_identity=prepare_inputs(packet,work)
    host_phases["private_input_copy_validation_seconds"]=time.monotonic()-phase
    phase=time.monotonic()
    logs,results=work/"logs",work/"results";logs.mkdir(mode=0o700)
    scientific_argv=[str(work/"science_repo"/QUALIFIER),
        "--repo",str(work/"science_repo"),"--inputs",str(inputs),
        "--input-manifest-sha256",packet["input_manifest_sha256"],
        "--source-freeze",str(freeze),"--freeze-sha256",packet["scientific_freeze_identity"]["sha256"],
        "--prior-inputs",str(priors),"--dependency-manifest-sha256",dependency_identity["sha256"],
        "--output",str(results)]
    child_config,child_receipt=work/"CHILD_COMMAND.json",work/"CHILD_PREFLIGHT.json"
    document(child_config,dict(schema="hepta.persistent-context-child-command.v1",
        argv=scientific_argv,receipt=str(child_receipt)))
    command=[sys.executable,"-B",str(work/"transport/SCIENCE_CHILD.py"),str(child_config)]
    config,supervision_path=work/"SUPERVISOR_COMMAND.json",work/"SUPERVISOR_RECEIPT.json"
    document(config,dict(schema="hepta.completion-supervisor-command.v1",
        argv=command,deadline_seconds=240,stdout=str(logs/"qualification.stdout.log"),
        stderr=str(logs/"qualification.stderr.log")))
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",
        OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
    env.pop("PYTHONPATH",None)
    began=time.monotonic();host_phases["command_preparation_seconds"]=began-phase
    process=code=error=None;supervisor_launch_attempted=False
    with (logs/"supervisor.stdout.log").open("xb") as stdout,(logs/"supervisor.stderr.log").open("xb") as stderr:
        try:
            supervisor_launch_attempted=True
            process=subprocess.Popen([sys.executable,"-B",str(supervisor),"--config",str(config),
                "--receipt",str(supervision_path)],stdout=stdout,stderr=stderr,env=env,start_new_session=True)
            code=process.wait(timeout=248)
        except BaseException as exc:
            error=dict(type=type(exc).__name__,message=str(exc)[:512],traceback=traceback.format_exc()[-4096:])
            if process is not None and process.poll() is None:
                process.terminate()
                try:code=process.wait(timeout=7)
                except subprocess.TimeoutExpired:
                    process.kill();code=process.wait(timeout=2)
    supervision=None
    if supervision_path.is_file() and supervision_path.stat().st_size<=65536:
        supervision=json.loads(supervision_path.read_text())
    host_phases["supervision_inclusive_seconds"]=time.monotonic()-began
    quiescent=isinstance(supervision,dict) and supervision.get("complete_tree_quiescent") is True
    receipt=dict(schema="hepta.persistent-context-transport-run.v1",command=command,
        scientific_argv=scientific_argv,supervisor_returncode=code,transport_error=error,
        supervision=supervision,whole_tree_quiescent_before_artifact_io=quiescent,
        elapsed_through_supervision_seconds=host_phases["supervision_inclusive_seconds"],
        driver_elapsed_through_supervision_seconds=time.monotonic()-transport_started,
        resources=resources,host_phases=host_phases,
        source_before=before,input_before=input_before,execution_dependency_manifest=dependency_identity,
        supervisor_launch_attempted=supervisor_launch_attempted,
        scientific_leader_started=(True if isinstance(supervision,dict) and supervision.get("scientific_leader_pid") else None),
        unknown_scientific_work_is_not_reported_as_zero=True,no_automatic_scientific_retry=True,
        native_calls=0,training_updates=0,passed=False,archive_verification_is_separate_final_manifest=True)
    if not quiescent:
        document(work/"QUIESCENCE_FAILURE_RECEIPT.json",receipt)
        raise RuntimeError("owned tree quiescence unproved; artifact and log hash I/O refused")
    post_quiescence_started=time.monotonic()
    after,after_errors={},[]
    for name,expected in before.items():
        try:after[name]=identity(read_exact(work/name,expected,maximum=256*1024))
        except BaseException as exc:after_errors.append(dict(scope="source",path=name,error=str(exc)[:512]))
    for name in ("TRANSPORT_DRIVER.py","transport_io.py"):
        try:read_exact(Path(__file__).with_name(name),before["transport/"+name])
        except BaseException as exc:after_errors.append(dict(scope="executed_transport",path=name,error=str(exc)[:512]))
    try:dependency_after=identity(read_exact(dependencies,dependency_identity))
    except BaseException as exc:
        dependency_after=None;after_errors.append(dict(scope="dependency_manifest",error=str(exc)[:512]))
    input_after,provided_after={},{}
    for name,expected in input_before.items():
        for scope,path,target in (("copied_input",copied_inputs[name],input_after),
                                   ("provided_input",input_root/name,provided_after)):
            try:target[name]=identity(read_exact(path,expected))
            except BaseException as exc:after_errors.append(dict(scope=scope,path=name,error=str(exc)[:512]))
    preflight=None
    if child_receipt.is_file() and child_receipt.stat().st_size<=65536:
        preflight=json.loads(child_receipt.read_text())
    child_passed=(isinstance(preflight,dict) and preflight.get("passed") is True
        and preflight.get("scientific_entry_attempts")==1 and preflight.get("torch")=="2.9.1+cpu"
        and preflight.get("torch_cuda") is None and len(preflight.get("affinity",[]))==1
        and preflight.get("address_space")==[AS_BYTES]*2 and preflight.get("memory_max")=="2147483648"
        and preflight.get("own_pid_present") is True)
    public,private,artifact_errors=collect_results(results);report=None
    if "results/QUALIFICATION.json" in public:
        try:report=json.loads(public["results/QUALIFICATION.json"].read_text())
        except (ValueError,UnicodeDecodeError) as exc:
            artifact_errors.append(dict(path="QUALIFICATION.json",reason=type(exc).__name__))
    actual_names={name.removeprefix("results/") for name in public}
    complete_public=set(PUBLIC_NAMES).issubset(actual_names) and actual_names.issubset(set(PUBLIC_NAMES+OPTIONAL_PUBLIC_NAMES))
    complete_private=set(private)==set(PRIVATE_NAMES)
    scientific_passed=isinstance(report,dict) and report.get("passed") is True
    counts_match=isinstance(report,dict) and all(report.get(key)==value
        for key,value in packet["expected_report_counts"].items())
    receipt.update(source_after=after,sources_unchanged=before==after,input_after=input_after,
        provided_input_after=provided_after,inputs_unchanged=input_before==input_after==provided_after,
        execution_dependency_manifest_after=dependency_after,actual_model_input_files=8,actual_prior_report_input_files=6,
        child_preflight=preflight,child_preflight_passed=child_passed,
        scientific_entry_attempts=preflight.get("scientific_entry_attempts") if isinstance(preflight,dict) else None,
        preservation_errors=after_errors,artifact_errors=artifact_errors,public_names_present=sorted(actual_names),
        complete_public_result_set=complete_public,private_tensor_names_present=sorted(private),
        complete_private_tensor_set=complete_private,scientific_passed=scientific_passed,counts_match=counts_match,
        qualification_schema=report.get("schema") if isinstance(report,dict) else None,
        actual_forward_counts=report.get("actual_forward_counts") if isinstance(report,dict) else None,
        failed_or_killed_partial_physical_work_not_assumed_zero=True)
    supervision_integrity=(supervision.get("complete_tree_quiescent") is True and
        supervision.get("scientific_timeout") is False and supervision.get("leader_left_descendants") is False
        and not supervision.get("adopted_descendants") and supervision.get("error") is None
        and supervision.get("scientific_exit_code") in (0,1))
    schema_match=isinstance(report,dict) and report.get("schema")=="hepta.persistent-context-content-qualification.v1"
    exit_agrees=(schema_match and supervision.get("scientific_exit_code")==(0 if scientific_passed else 1))
    receipt["transport_invariants_passed"]=(error is None and supervision_integrity and child_passed
        and before==after and input_before==input_after==provided_after and dependency_after==dependency_identity
        and counts_match and complete_public and complete_private and not after_errors and not artifact_errors
        and schema_match and exit_agrees)
    complete=isinstance(report,dict) and report.get("execution_complete") is True
    receipt["scientific_status"]=("PASSED" if scientific_passed else "COMPLETED_WITH_FAILED_GATES") if complete else "UNKNOWN_OR_PARTIAL"
    receipt["weak_signal_observed"]=report.get("weak_signal_observed") if isinstance(report,dict) else None
    receipt["passed"]=(code==0 and supervision.get("passed") is True and scientific_passed and receipt["transport_invariants_passed"])
    host_phases["post_quiescence_identity_inventory_seconds"]=time.monotonic()-post_quiescence_started
    receipt["driver_seconds_before_receipt_write"]=time.monotonic()-transport_started
    document(work/"RUN_RECEIPT.json",receipt)
    public.update({"sources/"+name:work/name for name in before})
    for name in ("RESOURCES.json","CHILD_COMMAND.json","CHILD_PREFLIGHT.json",
                 "SUPERVISOR_COMMAND.json","SUPERVISOR_RECEIPT.json","RUN_RECEIPT.json"):
        if (work/name).is_file():public[name]=work/name
    public["metadata/EXECUTION_ACTUAL_DEPENDENCIES_V1.json"]=dependencies
    for path in logs.iterdir():
        if path.is_file() and not path.is_symlink() and path.name in (
            "qualification.stdout.log","qualification.stderr.log","supervisor.stdout.log","supervisor.stderr.log"):
            public["logs/"+path.name]=path
    artifacts=make_archives(work,public,private,copied_inputs,scientific_passed,
        receipt["transport_invariants_passed"] and code in (0,1) and error is None,
        host_phases,transport_started)
    print(json.dumps(dict(passed=artifacts["passed"],scientific_passed=scientific_passed,
        actual_forward_counts=receipt["actual_forward_counts"],native_calls=0,training_updates=0,
        whole_tree_quiescent=True,supervision_inclusive_seconds=receipt["elapsed_through_supervision_seconds"],
        driver_run_function_seconds=time.monotonic()-transport_started,
        thin_entry_and_driver_import_overhead_are_in_external_job_receipt=True,
        artifact_manifest=str(work/"artifacts/persistent_context_artifact_manifest.json")),sort_keys=True))
    return 0 if artifacts["passed"] else 1


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2*1024*1024:
        raise ValueError("bounded exact transport packet")
    try:
        raise SystemExit(run(json.loads(path.read_text())))
    except SystemExit:
        raise
    except BaseException as error:
        failure = dict(schema="hepta.persistent-context-transport-failure.v1",
            error_type=type(error).__name__, error=str(error)[:1024],
            traceback=traceback.format_exc()[-8192:],
            scientific_retry_performed=False, scientific_completion_not_inferred=True)
        try:
            document(Path.cwd()/"CONTEXT_TRANSPORT_FAILURE.json", failure)
        except BaseException:
            pass
        raise
