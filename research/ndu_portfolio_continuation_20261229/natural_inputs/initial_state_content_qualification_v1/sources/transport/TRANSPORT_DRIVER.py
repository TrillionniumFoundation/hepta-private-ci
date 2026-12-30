"""One frozen 54-forward initializer qualification; failures retain complete available evidence."""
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
QUALIFIER = "research/ndu_portfolio_continuation_20261229/natural_inputs/initial_state_content_qualification_v1/qualify_initial_state.py"


def materialize(packet, work):
    before = {}
    if len(packet["sources"]) != packet["source_count"] or not 30 <= len(packet["sources"]) <= 64:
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
    if scientific["schema"] != "hepta.content-gradient-source-freeze.v1" or len(scientific["files"]) != 24:
        raise ValueError("twenty-four frozen scientific sources")
    for row in scientific["files"]:
        safe_relative(row["relative_path"])
        if before["science_repo/"+row["relative_path"]] != dict(bytes=row["bytes"], sha256=row["sha256"]):
            raise ValueError("canonical scientific source mapping")
    supervisor = work/"transport/completion_control_supervisor_v1.py"
    if before["transport/completion_control_supervisor_v1.py"]["sha256"] != SUPERVISOR_SHA:
        raise ValueError("qualified exact supervisor")
    return before, freeze, supervisor


def prepare_inputs(packet, work):
    source_root = Path(os.environ.get("HEPTA_PRIVATE_INPUT_ROOT", packet["rog_private_input_directory"])).resolve()
    declarations = packet["private_inputs"]
    model_names = set(packet["model_input_names"])
    content_names = set(packet["content_dependency_input_names"].values())
    if len(declarations) != 12 or len(model_names) != 8 or len(content_names) != 4:
        raise ValueError("eight model inputs and four prior public evidence files")
    if model_names & content_names or set(declarations) != model_names | content_names:
        raise ValueError("exact input role partition")
    output, content_root = work/"private_inputs", work/"content_prerequisites"
    output.mkdir(mode=0o700)
    content_root.mkdir(mode=0o700)
    before, copies = {}, {}
    for name,expected in sorted(declarations.items()):
        if Path(name).name != name:
            raise ValueError("private channel basename")
        raw = read_exact(source_root/name,expected)
        target = (output if name in model_names else content_root)/name
        write(target,raw)
        before[name],copies[name] = identity(raw),target
    if before["INPUT_MANIFEST.json"]["sha256"] != packet["input_manifest_sha256"]:
        raise ValueError("unchanged prepared train manifest")
    return source_root, output, before, copies


def dependency_manifest(packet, work, copied_inputs):
    original = json.loads((work/packet["original_dependency_manifest"]).read_text())
    scalar_original_path = work/packet["original_scalar_manifest"]
    scalar_original = json.loads(scalar_original_path.read_text())
    read_exact(scalar_original_path,dict(bytes=original["scalar_manifest"]["bytes"],
        sha256=original["scalar_manifest"]["sha256"]))
    if set(original) != {"schema","scalar_manifest","content_files"} or len(original["content_files"]) != 4:
        raise ValueError("exact two-level prerequisite schema")
    if set(scalar_original) != {"schema","files"} or len(scalar_original["files"]) != 6:
        raise ValueError("six original scalar prerequisite roles")
    scalar_files = {}
    for role,relative in sorted(packet["scalar_dependency_paths"].items()):
        row = scalar_original["files"][role]
        expected = dict(bytes=row["bytes"],sha256=row["sha256"])
        read_exact(work/relative,expected)
        scalar_files[role] = dict(path=str((work/relative).resolve()),**expected)
    if set(scalar_files) != set(scalar_original["files"]):
        raise ValueError("scalar role mapping")
    scalar_path = work/"SCALAR_DEPENDENCIES_EXECUTION.json"
    document(scalar_path,dict(schema=scalar_original["schema"],files=scalar_files))
    content_files = {}
    for role,name in sorted(packet["content_dependency_input_names"].items()):
        row = original["content_files"][role]
        expected = dict(bytes=row["bytes"],sha256=row["sha256"])
        read_exact(copied_inputs[name],expected)
        content_files[role] = dict(path=str(copied_inputs[name].resolve()),**expected)
    if set(content_files) != set(original["content_files"]):
        raise ValueError("four prior content evidence roles")
    path = work/"ACTUAL_DEPENDENCIES_EXECUTION.json"
    document(path,dict(schema=original["schema"],
        scalar_manifest=dict(path=str(scalar_path.resolve()),**file_identity(scalar_path)),
        content_files=content_files))
    return path,file_identity(path),scalar_path,file_identity(scalar_path)


def resource_contract():
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise RuntimeError("no allowed CPU")
    os.sched_setaffinity(0, allowed[:1])
    inherited = resource.getrlimit(resource.RLIMIT_AS)
    if any(value != resource.RLIM_INFINITY and value < AS_BYTES for value in inherited):
        raise RuntimeError("inherited AS below frozen sixteen-GiB per-process contract")
    resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
    return dict(affinity=sorted(os.sched_getaffinity(0)),
        per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        torch_threads_requested=1, torch_interop_threads_requested=1,
        internal_acceptance_seconds=180, whole_scientific_tree_timeout_seconds=240,
        external_H_timeout_seconds=600, requested_H_memory_max_bytes=2147483648,
        whole_tree_memory_cap_claim=False,
        actual_aggregate_enforcement_is_external_receipt_not_inferred_from_request_or_AS=True)


def run(packet):
    os.umask(0o077)
    if packet["schema"] != "hepta.initial-content-transport-packet.v1":
        raise ValueError("transport packet schema")
    root = Path.cwd()
    work = root/"initial_gradient_work"
    work.mkdir(mode=0o700, exist_ok=False)
    before, freeze, supervisor = materialize(packet, work)
    input_root, inputs, input_before, copied_inputs = prepare_inputs(packet, work)
    dependencies, dependencies_identity, scalar_manifest, scalar_identity = dependency_manifest(packet, work, copied_inputs)
    resources = resource_contract()
    document(work/"RESOURCES.json", resources)
    logs, results = work/"logs", work/"results"
    logs.mkdir(mode=0o700)
    command = [sys.executable, "-B", str(work/"science_repo"/QUALIFIER),
        "--repo", str(work/"science_repo"), "--inputs", str(inputs),
        "--input-manifest-sha256", packet["input_manifest_sha256"],
        "--source-freeze", str(freeze), "--freeze-sha256", packet["scientific_freeze_identity"]["sha256"],
        "--dependency-inputs", str(dependencies), "--dependency-inputs-sha256", dependencies_identity["sha256"],
        "--output", str(results)]
    config, supervision_path = work/"SUPERVISOR_COMMAND.json", work/"SUPERVISOR_RECEIPT.json"
    document(config, dict(schema="hepta.completion-supervisor-command.v1",
        argv=command, deadline_seconds=240, stdout=str(logs/"qualification.stdout.log"),
        stderr=str(logs/"qualification.stderr.log")))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
        OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
    env.pop("PYTHONPATH", None)
    began = time.monotonic()
    process, code, error = None, None, None
    supervisor_launch_attempted = False
    with (logs/"supervisor.stdout.log").open("xb") as stdout, (logs/"supervisor.stderr.log").open("xb") as stderr:
        try:
            supervisor_launch_attempted = True
            process = subprocess.Popen([sys.executable, "-B", str(supervisor),
                "--config", str(config), "--receipt", str(supervision_path)],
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
    if supervision_path.is_file() and supervision_path.stat().st_size <= 65536:
        supervision = json.loads(supervision_path.read_text())
    quiescent = isinstance(supervision, dict) and supervision.get("complete_tree_quiescent") is True
    receipt = dict(schema="hepta.initial-content-transport-run.v1",
        command=command, supervisor_returncode=code, transport_error=error,
        supervision=supervision, whole_tree_quiescent_before_artifact_io=quiescent,
        elapsed_through_supervision_seconds=time.monotonic()-began,
        resources=resources, source_before=before, input_before=input_before,
        original_dependency_manifest=packet["sources"][packet["original_dependency_manifest"]]["identity"],
        execution_dependency_manifest=dependencies_identity,
        execution_scalar_manifest=scalar_identity,
        supervisor_launch_attempted=supervisor_launch_attempted,
        scientific_execution_attempts=(1 if isinstance(supervision,dict) and supervision.get("scientific_leader_pid") else None),
        scientific_started=(True if isinstance(supervision,dict) and supervision.get("scientific_leader_pid") else None),
        unknown_scientific_work_is_not_reported_as_zero=True,
        no_automatic_scientific_retry=True, native_calls=0, training_updates=0,
        passed=False, archive_verification_is_separate_final_manifest=True)
    if not quiescent:
        document(work/"QUIESCENCE_FAILURE_RECEIPT.json", receipt)
        raise RuntimeError("owned tree quiescence unproved; artifact and log hash I/O refused")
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
    try:
        dependency_after = identity(read_exact(dependencies, dependencies_identity))
    except BaseException as exc:
        dependency_after = None
        after_errors.append(dict(scope="dependency_manifest", error=str(exc)[:512]))
    try:
        scalar_after = identity(read_exact(scalar_manifest,scalar_identity))
    except BaseException as exc:
        scalar_after = None
        after_errors.append(dict(scope="scalar_execution_manifest",error=str(exc)[:512]))
    input_after, provided_after = {}, {}
    for name, expected in input_before.items():
        for scope, path, target in (("copied_input", copied_inputs[name], input_after),
                                   ("provided_input", input_root/name, provided_after)):
            try:
                target[name] = identity(read_exact(path, expected))
            except BaseException as exc:
                after_errors.append(dict(scope=scope, path=name, error=str(exc)[:512]))
    public, private, artifact_errors = collect_results(results)
    report = None
    if "results/QUALIFICATION.json" in public:
        try:
            report = json.loads(public["results/QUALIFICATION.json"].read_text())
        except (ValueError, UnicodeDecodeError) as exc:
            artifact_errors.append(dict(path="QUALIFICATION.json", reason=type(exc).__name__))
    actual_names = {name.removeprefix("results/") for name in public}
    complete_public = set(PUBLIC_NAMES).issubset(actual_names) and actual_names.issubset(set(PUBLIC_NAMES+OPTIONAL_PUBLIC_NAMES))
    complete_private = set(private) == set(PRIVATE_NAMES)
    scientific_passed = isinstance(report, dict) and report.get("passed") is True
    counts_match = isinstance(report, dict) and all(report.get(key) == value
        for key, value in packet["expected_report_counts"].items())
    receipt.update(source_after=after, sources_unchanged=before == after,
        input_after=input_after, provided_input_after=provided_after,
        inputs_unchanged=input_before == input_after == provided_after,
        execution_dependency_manifest_after=dependency_after,
        execution_scalar_manifest_after=scalar_after,
        actual_model_input_files=8, actual_prior_content_input_files=4,
        preservation_errors=after_errors, artifact_errors=artifact_errors,
        public_names_present=sorted(actual_names), complete_public_result_set=complete_public,
        private_tensor_names_present=sorted(private), complete_private_tensor_set=complete_private,
        scientific_passed=scientific_passed, counts_match=counts_match,
        qualification_schema=report.get("schema") if isinstance(report, dict) else None,
        actual_forward_counts=report.get("actual_forward_counts") if isinstance(report, dict) else None,
        failed_or_killed_partial_physical_work_not_assumed_zero=True)
    supervision_integrity = (supervision.get("complete_tree_quiescent") is True and
        supervision.get("scientific_timeout") is False and supervision.get("leader_left_descendants") is False and
        not supervision.get("adopted_descendants") and supervision.get("error") is None and
        supervision.get("scientific_exit_code") in (0,1))
    receipt["transport_invariants_passed"] = (error is None and supervision_integrity and
        before == after and input_before == input_after == provided_after and
        dependency_after == dependencies_identity and scalar_after == scalar_identity and
        counts_match and complete_public and complete_private and not after_errors and not artifact_errors and
        isinstance(report,dict) and report.get("schema") == "hepta.real-initial-state-content-ndu-qualification.v1")
    receipt["scientific_status"] = report.get("status") if isinstance(report,dict) else "UNKNOWN_OR_PARTIAL"
    receipt["weak_local_checks"] = report.get("weak_local_checks") if isinstance(report,dict) else None
    receipt["weak_terminal_checks"] = report.get("weak_terminal_checks") if isinstance(report,dict) else None
    receipt["passed"] = (code == 0 and supervision.get("passed") is True and
        scientific_passed and receipt["transport_invariants_passed"])
    document(work/"RUN_RECEIPT.json", receipt)
    public.update({"sources/"+name: work/name for name in before})
    for name in ("RESOURCES.json", "SUPERVISOR_COMMAND.json", "SUPERVISOR_RECEIPT.json",
                 "ACTUAL_DEPENDENCIES_EXECUTION.json", "SCALAR_DEPENDENCIES_EXECUTION.json", "RUN_RECEIPT.json"):
        public[name] = work/name
    for path in logs.iterdir():
        if path.is_file() and not path.is_symlink() and path.name in (
                "qualification.stdout.log", "qualification.stderr.log",
                "supervisor.stdout.log", "supervisor.stderr.log"):
            public["logs/"+path.name] = path
    artifacts = make_archives(work, public, private, copied_inputs, scientific_passed,
        receipt["transport_invariants_passed"] and code in (0,1) and error is None)
    print(json.dumps(dict(passed=artifacts["passed"], scientific_passed=scientific_passed,
        actual_forward_counts=receipt["actual_forward_counts"],
        native_calls=0, training_updates=0, whole_tree_quiescent=True,
        scientific_elapsed_seconds=receipt["elapsed_through_supervision_seconds"],
        whole_transport_seconds=time.monotonic()-began,
        artifact_manifest=str(work/"artifacts/initial_gradient_artifact_manifest.json")), sort_keys=True))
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
        failure = dict(schema="hepta.initial-content-transport-failure.v1",
            error_type=type(error).__name__, error=str(error)[:1024],
            traceback=traceback.format_exc()[-8192:],
            scientific_retry_performed=False, scientific_completion_not_inferred=True)
        try:
            document(Path.cwd()/"INITIAL_TRANSPORT_FAILURE.json", failure)
        except BaseException:
            pass
        raise
