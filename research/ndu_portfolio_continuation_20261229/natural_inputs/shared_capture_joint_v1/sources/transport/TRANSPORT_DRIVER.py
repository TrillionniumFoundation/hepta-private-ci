"""One frozen shared-capture joint qualification; all available failures remain evidence."""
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

from transport_io import (PUBLIC_NAMES, OPTIONAL_PUBLIC_NAMES, PRIVATE_TENSORS, OPTIONAL_TENSORS,
    OWNER_DATABASES, OWNER_SIDECARS, RAW_NAMES, collect_results, document, file_identity, identity,
    make_archives, read_exact, safe_relative, write)

AS_BYTES = 16 * 1024 ** 3
SUPERVISOR_SHA = "ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403"
QUALIFIER = "research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1/qualify_shared_capture.py"


def materialize(packet, work):
    before = {}
    if len(packet["sources"]) != packet["source_count"] or not 48 <= len(packet["sources"]) <= 72:
        raise ValueError("bounded exact packet member count")
    total = 0
    for name, row in sorted(packet["sources"].items()):
        safe_relative(name)
        expected = row["identity"]
        if type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= 256*1024:
            raise ValueError("packet member bound")
        decoder = zlib.decompressobj()
        raw = decoder.decompress(base64.b85decode(row["compressed_b85"]), expected["bytes"]+1)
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
    if (scientific["schema"] != "hepta.shared-capture-qualified-source-freeze.v1"
            or not isinstance(scientific["files"], dict) or len(scientific["files"]) != 41):
        raise ValueError("forty-one frozen scientific sources")
    for name, expected in scientific["files"].items():
        safe_relative(name)
        if before["science_repo/"+name] != expected:
            raise ValueError("canonical scientific source mapping")
    if before["transport/completion_control_supervisor_v1.py"]["sha256"] != SUPERVISOR_SHA:
        raise ValueError("qualified exact supervisor")
    return before, freeze, work/"transport/completion_control_supervisor_v1.py"


def prepare_inputs(packet, work):
    root = Path(os.environ.get("HEPTA_PRIVATE_INPUT_ROOT", packet["rog_private_input_directory"])).resolve()
    declarations = packet["private_inputs"]
    if len(declarations) != 11 or sum(row["bytes"] for row in declarations.values()) != 346030:
        raise ValueError("eleven fixed source-view inputs")
    output = work/"private_inputs"
    output.mkdir(mode=0o700)
    before, copies = {}, {}
    for name, expected in sorted(declarations.items()):
        if Path(name).name != name:
            raise ValueError("input basename")
        raw = read_exact(root/name, expected)
        write(output/name, raw)
        before[name], copies[name] = identity(raw), output/name
    manifest = json.loads((output/"INPUT_MANIFEST.json").read_bytes())
    if (before["INPUT_MANIFEST.json"]["sha256"] != packet["input_manifest_sha256"]
            or manifest["schema"] != "hepta.shared-capture-derived-private-inputs.v1"
            or set(manifest["files"]) != set(declarations)-{"INPUT_MANIFEST.json"}
            or any(before[name] != row for name, row in manifest["files"].items())):
        raise ValueError("unchanged prepared source-view manifest")
    return root, output, before, copies


def resource_contract():
    allowed=sorted(os.sched_getaffinity(0))
    if not allowed:raise RuntimeError("no allowed CPU")
    os.sched_setaffinity(0,allowed[:1])
    inherited=resource.getrlimit(resource.RLIMIT_AS)
    if any(x!=resource.RLIM_INFINITY and x<AS_BYTES for x in inherited):
        raise RuntimeError("inherited AS below fixed sixteen-GiB contract")
    resource.setrlimit(resource.RLIMIT_AS,(AS_BYTES,AS_BYTES))
    observed=None
    try:
        found=[x.split("::",1)[1] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::")]
        if len(found)==1:
            root=Path("/sys/fs/cgroup")/found[0].lstrip("/")
            observed=dict(path=str(root),memory_max=(root/"memory.max").read_text().strip(),
                cpu_max=(root/"cpu.max").read_text().strip(),own_pid=os.getpid(),
                own_pid_present=str(os.getpid()) in (root/"cgroup.procs").read_text().split())
    except (OSError,ValueError) as error:
        observed=dict(error_type=type(error).__name__,error=str(error)[:512])
    return dict(affinity=sorted(os.sched_getaffinity(0)),per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        cgroup_observation=observed,requested_H_memory_max_bytes=2147483648,
        aggregate_enforcement_not_inferred_from_request_or_AS=True,
        aggregate_limit_observation_is_not_a_scientific_precondition=True,
        torch_threads_requested=1,torch_interop_threads_requested=1,
        internal_acceptance_seconds=180,whole_scientific_tree_timeout_seconds=240,external_H_timeout_seconds=600)

def read_report(path, maximum=4*1024*1024):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("bounded regular report")
    return json.loads(path.read_bytes())


def run(packet):
    transport_started = time.monotonic()
    host_phases = {}
    os.umask(0o077)
    if packet["schema"] != "hepta.shared-capture-transport-packet.v1":
        raise ValueError("transport packet schema")
    work = Path.cwd()/"shared_capture_joint_work"
    work.mkdir(mode=0o700, exist_ok=False)
    phase = time.monotonic()
    resources = resource_contract()
    document(work/"RESOURCES.json", resources)
    host_phases["resource_establishment_seconds"] = time.monotonic()-phase
    phase = time.monotonic()
    before, freeze, supervisor = materialize(packet, work)
    host_phases["source_materialization_validation_seconds"] = time.monotonic()-phase
    phase = time.monotonic()
    input_root, inputs, input_before, copied_inputs = prepare_inputs(packet, work)
    host_phases["private_input_copy_validation_seconds"] = time.monotonic()-phase
    phase = time.monotonic()
    logs, results = work/"logs", work/"results"
    logs.mkdir(mode=0o700)
    scientific_argv = [str(work/"science_repo"/QUALIFIER), "--mode", "full",
        "--repo", str(work/"science_repo"), "--inputs", str(inputs),
        "--input-manifest-sha256", packet["input_manifest_sha256"], "--output", str(results),
        "--source-freeze", str(freeze), "--freeze-sha256", packet["scientific_freeze_identity"]["sha256"]]
    child_config, child_receipt = work/"CHILD_COMMAND.json", work/"CHILD_PREFLIGHT.json"
    document(child_config, dict(schema="hepta.shared-capture-child-command.v1",
        argv=scientific_argv, receipt=str(child_receipt)))
    command = [sys.executable, "-B", str(work/"transport/SCIENCE_CHILD.py"), str(child_config)]
    config, supervision_path = work/"SUPERVISOR_COMMAND.json", work/"SUPERVISOR_RECEIPT.json"
    document(config, dict(schema="hepta.completion-supervisor-command.v1",
        argv=command, deadline_seconds=240, stdout=str(logs/"qualification.stdout.log"),
        stderr=str(logs/"qualification.stderr.log")))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
        OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
    env.pop("PYTHONPATH", None)
    began = time.monotonic()
    host_phases["command_preparation_seconds"] = began-phase
    process = code = error = None
    supervisor_launch_attempted = False
    with (logs/"supervisor.stdout.log").open("xb") as stdout, (logs/"supervisor.stderr.log").open("xb") as stderr:
        try:
            supervisor_launch_attempted = True
            process = subprocess.Popen([sys.executable, "-B", str(supervisor), "--config", str(config),
                "--receipt", str(supervision_path)], stdout=stdout, stderr=stderr, env=env, start_new_session=True)
            code = process.wait(timeout=248)
        except BaseException as exc:
            error = dict(type=type(exc).__name__, message=str(exc)[:512], traceback=traceback.format_exc()[-4096:])
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    code = process.wait(timeout=7)
                except subprocess.TimeoutExpired:
                    process.kill()
                    code = process.wait(timeout=2)
    supervision = None
    if supervision_path.is_file() and supervision_path.stat().st_size <= 65536:
        supervision = json.loads(supervision_path.read_bytes())
    host_phases["supervision_inclusive_seconds"] = time.monotonic()-began
    quiescent = isinstance(supervision, dict) and supervision.get("complete_tree_quiescent") is True
    receipt = dict(schema="hepta.shared-capture-transport-run.v1", command=command,
        scientific_argv=scientific_argv, supervisor_returncode=code, transport_error=error,
        supervision=supervision, whole_tree_quiescent_before_artifact_io=quiescent,
        elapsed_through_supervision_seconds=host_phases["supervision_inclusive_seconds"],
        driver_elapsed_through_supervision_seconds=time.monotonic()-transport_started,
        resources=resources, host_phases=host_phases, source_before=before, input_before=input_before,
        supervisor_launch_attempted=supervisor_launch_attempted,
        scientific_leader_started=(True if isinstance(supervision, dict) and supervision.get("scientific_leader_pid") else None),
        unknown_scientific_work_is_not_reported_as_zero=True, no_automatic_scientific_retry=True,
        native_invocations=0, training_updates=0, passed=False,
        archive_verification_is_separate_final_manifest=True)
    if not quiescent:
        document(work/"QUIESCENCE_FAILURE_RECEIPT.json", receipt)
        raise RuntimeError("owned tree quiescence unproved; artifact and log hash I/O refused")
    post_started = time.monotonic()
    after, after_errors = {}, []
    for name, expected in before.items():
        try:
            after[name] = identity(read_exact(work/name, expected, maximum=256*1024))
        except BaseException as exc:
            after_errors.append(dict(scope="source", path=name, error=str(exc)[:512]))
    for name in ("TRANSPORT_DRIVER.py", "transport_io.py"):
        try:
            read_exact(Path(__file__).with_name(name), before["transport/"+name])
        except BaseException as exc:
            after_errors.append(dict(scope="executed_transport", path=name, error=str(exc)[:512]))
    input_after, provided_after = {}, {}
    for name, expected in input_before.items():
        for scope, path, target in (("copied_input", copied_inputs[name], input_after),
                ("provided_input", input_root/name, provided_after)):
            try:
                target[name] = identity(read_exact(path, expected))
            except BaseException as exc:
                after_errors.append(dict(scope=scope, path=name, error=str(exc)[:512]))
    preflight = None
    try:
        if child_receipt.exists():
            preflight = read_report(child_receipt, 65536)
    except BaseException as exc:
        after_errors.append(dict(scope="child_preflight", error=str(exc)[:512]))
    child_passed = (isinstance(preflight, dict) and preflight.get("passed") is True
        and preflight.get("scientific_entry_attempts") == 1 and preflight.get("torch") == "2.9.1+cpu"
        and preflight.get("torch_cuda") is None and len(preflight.get("affinity", [])) == 1
        and preflight.get("address_space") == [AS_BYTES]*2)
    public, private, artifact_errors = collect_results(results, input_before)
    report = None
    if "results/QUALIFICATION.json" in public:
        try:
            report = read_report(public["results/QUALIFICATION.json"])
        except BaseException as exc:
            artifact_errors.append(dict(path="QUALIFICATION.json", reason=str(exc)[:512]))
    names = {name.removeprefix("results/") for name in public}
    complete_public = set(PUBLIC_NAMES).issubset(names) and names.issubset(set(PUBLIC_NAMES+OPTIONAL_PUBLIC_NAMES))
    fresh_expected = {"fresh_inputs/"+x for x in input_before if x not in RAW_NAMES}
    complete_private = (set(private["tensors"]) == set(PRIVATE_TENSORS)
        and set(OWNER_DATABASES).issubset(private["owners"])
        and set(private["owners"]).issubset(set(OWNER_DATABASES+OWNER_SIDECARS))
        and set(private["fresh_inputs"]) == fresh_expected and not private["unlisted"])
    fresh_after = {}
    for name in sorted(fresh_expected & set(private["fresh_inputs"])):
        try:
            fresh_after[name] = identity(read_exact(private["fresh_inputs"][name], input_before[Path(name).name]))
        except BaseException as exc:
            after_errors.append(dict(scope="fresh_nonraw_copy", path=name, error=str(exc)[:512]))
    scientific_passed = isinstance(report, dict) and report.get("passed") is True
    counts_match = isinstance(report, dict) and all(report.get(k) == v for k, v in packet["expected_report_counts"].items())
    specific = False
    if isinstance(report, dict):
        try:
            specific = (report["child_runs"]["crash"]["exit_code"] == 76
                and report["child_runs"]["resume"]["exit_code"] == 0
                and report["crash"]["bridge_returned"] is False and report["crash"]["tensor_snapshot_written"] is False
                and report["crash"]["local_controller_round"] == 1 and report["crash"]["committed_controller"]["round"] == 2
                and report["crash"]["owner"]["run"]["used_operations"] == 7
                and report["resumed"]["owner_operations_after_restore"] == 13
                and report["normal"]["owner"]["run"]["used_operations"] == report["resumed"]["owner"]["run"]["used_operations"] == 20
                and report["resumed"]["raw_attempts"] == {"image": 0, "video": 0}
                and sorted(report["resumed"]["raw_files_absent"]) == sorted(RAW_NAMES)
                and len(report["resumed"]["restored_frontiers"]) == 3
                and all(row["epoch"] == 1 for row in report["resumed"]["restored_frontiers"])
                and len({report["parent_pid"], report["crash"]["pid"], report["resumed"]["pid"]}) == 3
                and not any("crash/"+x in names for x in ("SOURCE_AFTER.json", "INPUT_AFTER.json", "ENTRY_RECEIPT.json")))
        except (KeyError, TypeError, ValueError):
            specific = False
    supervision_integrity = (supervision.get("scientific_timeout") is False
        and supervision.get("leader_left_descendants") is False and not supervision.get("adopted_descendants")
        and supervision.get("error") is None and supervision.get("scientific_exit_code") in (0, 1))
    schema_match = isinstance(report, dict) and report.get("schema") == "hepta.shared-capture-joint-qualification.v1"
    receipt.update(source_after=after, sources_unchanged=before == after,
        input_after=input_after, provided_input_after=provided_after, inputs_unchanged=input_before == input_after == provided_after,
        fresh_input_after=fresh_after, actual_formal_input_files=11,
        child_preflight=preflight, child_preflight_passed=child_passed,
        scientific_entry_attempts=preflight.get("scientific_entry_attempts") if isinstance(preflight, dict) else None,
        preservation_errors=after_errors, artifact_errors=artifact_errors, public_names_present=sorted(names),
        private_names_present={k: sorted(v) for k, v in private.items()},
        complete_public_result_set=complete_public, complete_private_result_set=complete_private,
        scientific_passed=scientific_passed, expected_counts_match=counts_match, crash_resume_contract_match=specific,
        qualification_schema=report.get("schema") if isinstance(report, dict) else None,
        combined_physical_work=report.get("combined_physical_work") if isinstance(report, dict) else None,
        crash76_normally_has_no_SOURCE_AFTER_or_ENTRY_RECEIPT=True,
        failed_or_killed_partial_physical_work_not_assumed_zero=True,
        typed_Torch_input_digest_validation_is_scientific_not_completed_by_stdlib_prepare=True)
    receipt["transport_invariants_passed"] = (error is None and supervision_integrity and child_passed
        and before == after and input_before == input_after == provided_after and len(fresh_after) == 9
        and complete_public and complete_private and not after_errors and not artifact_errors
        and schema_match and counts_match and specific and supervision.get("scientific_exit_code") == 0)
    receipt["scientific_status"] = "PASSED" if scientific_passed else "UNKNOWN_OR_PARTIAL_FAILED"
    receipt["passed"] = code == 0 and supervision.get("passed") is True and scientific_passed and receipt["transport_invariants_passed"]
    host_phases["post_quiescence_identity_inventory_seconds"] = time.monotonic()-post_started
    receipt["driver_seconds_before_receipt_write"] = time.monotonic()-transport_started
    document(work/"RUN_RECEIPT.json", receipt)
    public.update({"sources/"+name: work/name for name in before})
    for name in ("RESOURCES.json", "CHILD_COMMAND.json", "CHILD_PREFLIGHT.json",
            "SUPERVISOR_COMMAND.json", "SUPERVISOR_RECEIPT.json", "RUN_RECEIPT.json"):
        if (work/name).is_file():
            public[name] = work/name
    for path in logs.iterdir():
        if path.is_file() and not path.is_symlink() and path.name in (
                "qualification.stdout.log", "qualification.stderr.log", "supervisor.stdout.log", "supervisor.stderr.log"):
            public["logs/"+path.name] = path
    artifacts = make_archives(work, public, private, copied_inputs, scientific_passed,
        receipt["transport_invariants_passed"] and code == 0 and error is None, host_phases, transport_started)
    print(json.dumps(dict(passed=artifacts["passed"], scientific_passed=scientific_passed,
        combined_physical_work=receipt["combined_physical_work"], native_invocations=0, training_updates=0,
        whole_tree_quiescent=True, supervision_inclusive_seconds=receipt["elapsed_through_supervision_seconds"],
        driver_run_function_seconds=time.monotonic()-transport_started,
        thin_entry_and_driver_import_overhead_are_in_external_job_receipt=True,
        artifact_manifest=str(work/"artifacts/shared_capture_artifact_manifest.json")), sort_keys=True))
    return 0 if artifacts["passed"] else 1


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2*1024*1024:
        raise ValueError("bounded exact transport packet")
    try:
        raise SystemExit(run(json.loads(path.read_bytes())))
    except SystemExit:
        raise
    except BaseException as error:
        failure = dict(schema="hepta.shared-capture-transport-failure.v1",
            error_type=type(error).__name__, error=str(error)[:1024], traceback=traceback.format_exc()[-8192:],
            scientific_retry_performed=False, scientific_completion_not_inferred=True)
        try:
            document(Path.cwd()/"SHARED_CAPTURE_TRANSPORT_FAILURE.json", failure)
        except BaseException:
            pass
        raise
