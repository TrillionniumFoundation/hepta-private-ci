"""One fixed E_t+C qualification, then post-ECHILD exact streaming delivery."""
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
from transport_io import (PUBLIC_NAMES, PRIVATE_NAMES, collect_results, document,
    file_identity, identity, make_archives, read_exact, safe_relative, write)

AS_BYTES = 17179869184
FILE_BYTES = 4194304
QUALIFIER = "research/ndu_portfolio_continuation_20261229/natural_inputs/structured_context_qualification_v1/qualify_structured.py"
EXPECTED = dict(model_forward_entries=2, stem_forward_entries=2,
    input_projection_entries=26, input_projection_completed=26,
    head_entries=24, head_completed=24, block_entries=2028, block_completed=2028,
    decoder_entries=206, decoder_completed=206, completed_block_events=2208,
    completed_dense_macs=53479936, completed_output_tensor_bytes=4948480)


def materialize(packet, work):
    if len(packet["sources"]) != packet["source_count"] or not 28 <= packet["source_count"] <= 64:
        raise ValueError("bounded exact public packet")
    before, total = {}, 0
    for name, row in sorted(packet["sources"].items()):
        safe_relative(name)
        expected = row["identity"]
        if type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= 262144:
            raise ValueError("bounded public source member")
        decoder = zlib.decompressobj()
        raw = decoder.decompress(base64.b85decode(row["compressed_b85"]), expected["bytes"]+1)
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or identity(raw) != expected:
            raise ValueError("exact bounded packet member")
        total += len(raw)
        if total > 2097152:
            raise ValueError("uncompressed public packet cap")
        write(work/name, raw)
        before[name] = identity(raw)
    for name in ("TRANSPORT_DRIVER.py", "transport_io.py", "volume_stream.py"):
        read_exact(Path(__file__).with_name(name), before["transport/"+name])
    freeze = work/packet["scientific_freeze_path"]
    read_exact(freeze, packet["scientific_freeze_identity"])
    declaration = json.loads(freeze.read_bytes())
    if declaration["schema"] != "hepta.structured-context-source-freeze.v1" or len(declaration["files"]) != 23:
        raise ValueError("frozen twenty-three scientific sources")
    seen = set()
    for row in declaration["files"]:
        name = row["relative_path"]
        safe_relative(name)
        if name in seen or before["science_repo/"+name] != {k:row[k] for k in ("bytes", "sha256")}:
            raise ValueError("unique exact scientific inventory")
        seen.add(name)
    if QUALIFIER not in seen:
        raise ValueError("exact original scientific entry")
    supervisor = work/"transport/completion_supervisor.py"
    read_exact(supervisor, packet["supervisor_identity"])
    environment = work/"transport/ENVIRONMENT_BINDING_V1.json"
    read_exact(environment, packet["environment_binding_identity"])
    if json.loads(environment.read_bytes())["environment"] != packet["expected_environment"]:
        raise ValueError("environment declaration identity")
    return before, freeze, supervisor, environment


def prepare_inputs(packet, work):
    formal_root = os.environ.get("HEPTA_PRIVATE_INPUT_ROOT")
    if not formal_root:
        raise ValueError("formal private input root is required; no guessed fallback")
    root = Path(formal_root).resolve(strict=True)
    declarations = packet["private_inputs"]
    if len(declarations) != 8 or sum(r["bytes"] for r in declarations.values()) != 1473682:
        raise ValueError("eight exact original batch-four inputs")
    output = work/"private_inputs"
    output.mkdir(mode=0o700)
    before, copies = {}, {}
    for name, expected in sorted(declarations.items()):
        if Path(name).name != name:
            raise ValueError("flat original input basename")
        raw = read_exact(root/name, expected)
        write(output/name, raw)
        before[name], copies[name] = identity(raw), output/name
    manifest = json.loads((output/"INPUT_MANIFEST.json").read_bytes())
    if (before["INPUT_MANIFEST.json"]["sha256"] != packet["input_manifest_sha256"]
            or manifest["schema"] != "hepta.content-gradient-batch4-inputs.v1"
            or manifest["files"] != {k:v for k,v in before.items() if k != "INPUT_MANIFEST.json"}):
        raise ValueError("unchanged prepared input manifest")
    return root, output, before, copies


def resources(route):
    if route != "colab_private_cpu600":
        raise ValueError("this frozen environment binding requires the ordinary Colab CPU600 route")
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise RuntimeError("one available CPU required")
    os.sched_setaffinity(0, allowed[:1])
    old = resource.getrlimit(resource.RLIMIT_AS)
    if any(v != resource.RLIM_INFINITY and v < AS_BYTES for v in old):
        raise RuntimeError("inherited AS is below the explicit contract")
    resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
    fsize = list(resource.getrlimit(resource.RLIMIT_FSIZE))
    if fsize != [FILE_BYTES]*2:
        raise RuntimeError("formal CPU600 FSIZE must be the actual four-MiB limit")
    observation = None
    try:
        membership = Path("/proc/self/cgroup").read_text()
        locations = [line.split("::",1)[1] for line in membership.splitlines() if line.startswith("0::")]
        observation = dict(membership=membership, aggregate_enforcement_established=False)
        if len(locations) == 1 and ".." not in Path(locations[0]).parts:
            cgroup = Path("/sys/fs/cgroup")/locations[0].lstrip("/")
            observation.update(path=str(cgroup), memory_max=(cgroup/"memory.max").read_text().strip(),
                cpu_max=(cgroup/"cpu.max").read_text().strip(), own_pid=os.getpid(),
                own_pid_present=str(os.getpid()) in (cgroup/"cgroup.procs").read_text().split())
    except (OSError, ValueError) as error:
        observation = dict(error_type=type(error).__name__, error=str(error)[:512],
            aggregate_enforcement_established=False)
    return dict(affinity=sorted(os.sched_getaffinity(0)), per_process_AS=list(resource.getrlimit(resource.RLIMIT_AS)),
        file_size_limit=fsize, cgroup_observation=observation, execution_route=route,
        requested_H_memory_max_bytes=None, aggregate_cap_is_not_assumed=True,
        internal_activity_seconds=180, whole_scientific_tree_seconds=240, external_task_seconds=600,
        requested_torch_threads=1, requested_torch_interop_threads=1)


def read_report(path, maximum=FILE_BYTES):
    file_identity(path, maximum)
    return json.loads(path.read_bytes())


def run(packet):
    began = time.monotonic()
    os.umask(0o077)
    if packet["schema"] != "hepta.structured-context-transport-packet.v1":
        raise ValueError("fixed transport packet")
    work = Path.cwd()/"structured_context_work"
    work.mkdir(mode=0o700, exist_ok=False)
    phase = time.monotonic()
    phases = {}
    observed = resources(packet["execution_route"])
    document(work/"RESOURCES.json", observed)
    before, freeze, supervisor, environment = materialize(packet, work)
    input_root, inputs, input_before, copies = prepare_inputs(packet, work)
    phases["resources_materialization_and_inputs_seconds"] = time.monotonic()-phase
    logs, results, child_cwd = work/"logs", work/"results", work/"scientific_cwd"
    logs.mkdir(mode=0o700)
    child_cwd.mkdir(mode=0o700)
    argv = [str(work/"science_repo"/QUALIFIER), "--repo", str(work/"science_repo"),
        "--inputs", str(inputs), "--source-freeze", str(freeze),
        "--freeze-sha256", packet["scientific_freeze_identity"]["sha256"],
        "--environment", str(environment), "--environment-sha256", packet["environment_binding_identity"]["sha256"],
        "--output", str(results)]
    child_config, child_receipt = work/"CHILD_COMMAND.json", work/"CHILD_PREFLIGHT.json"
    document(child_config, dict(schema="hepta.structured-context-child-command.v1", argv=argv,
        receipt=str(child_receipt), expected_environment=packet["expected_environment"]))
    command = [sys.executable, "-B", str(work/"transport/SCIENCE_CHILD.py"), str(child_config)]
    config, supervision_path = work/"SUPERVISOR_COMMAND.json", work/"SUPERVISOR_RECEIPT.json"
    document(config, dict(schema="hepta.completion-supervisor-command.v1", argv=command,
        deadline_seconds=240, stdout=str(logs/"science.stdout.log"), stderr=str(logs/"science.stderr.log")))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
        OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
    env.pop("PYTHONPATH", None)
    phase = time.monotonic()
    process = code = error = None
    with (logs/"supervisor.stdout.log").open("xb") as stdout, (logs/"supervisor.stderr.log").open("xb") as stderr:
        try:
            process = subprocess.Popen([sys.executable,"-B",str(supervisor),"--config",str(config),
                "--receipt",str(supervision_path)], stdout=stdout, stderr=stderr, env=env,
                cwd=str(child_cwd), start_new_session=True)
            code = process.wait(timeout=255)
        except BaseException as exc:
            error = dict(type=type(exc).__name__, message=str(exc)[:1024], traceback=traceback.format_exc()[-4096:])
            if process is not None and process.poll() is None:
                try:
                    process.terminate()
                    code = process.wait(timeout=7)
                except BaseException as cleanup_error:
                    error["cleanup_error"] = dict(type=type(cleanup_error).__name__, message=str(cleanup_error)[:512])
    phases["supervision_inclusive_seconds"] = time.monotonic()-phase
    supervision = read_report(supervision_path, 65536) if supervision_path.is_file() else None
    quiet = type(supervision) is dict and supervision.get("complete_tree_quiescent") is True
    receipt = dict(schema="hepta.structured-context-transport-run.v1", passed=False,
        scientific_argv=argv, command=command, scientific_cwd=str(child_cwd), supervision=supervision,
        supervisor_returncode=code, transport_error=error,
        scientific_started=True if quiet and type(supervision.get("scientific_leader_pid")) is int else None,
        whole_tree_quiescent_before_artifact_io=quiet, resources=observed,
        source_before=before, input_before=input_before, host_phases=phases,
        expected_environment=packet["expected_environment"], no_automatic_scientific_retry=True,
        unknown_failed_work_not_inferred_zero=True, external_delivery_acknowledged=False)
    if not quiet:
        document(work/"QUIESCENCE_FAILURE_RECEIPT.json", receipt)
        raise RuntimeError("ECHILD not established; refuse artifact/log hashing")
    phase = time.monotonic()
    after, input_after, provided_after, preservation = {}, {}, {}, []
    for name, expected in before.items():
        try:
            after[name] = identity(read_exact(work/name, expected, 262144))
        except BaseException as exc:
            preservation.append(dict(scope="source", path=name, error=str(exc)[:512]))
    for name in ("TRANSPORT_DRIVER.py", "transport_io.py", "volume_stream.py"):
        try:
            read_exact(Path(__file__).with_name(name), before["transport/"+name])
        except BaseException as exc:
            preservation.append(dict(scope="executed_transport", path=name, error=str(exc)[:512]))
    for name, expected in input_before.items():
        for scope,path,target in (("copied",copies[name],input_after), ("provided",input_root/name,provided_after)):
            try:
                target[name] = identity(read_exact(path, expected))
            except BaseException as exc:
                preservation.append(dict(scope=scope, path=name, error=str(exc)[:512]))
    public, private, inventory_errors = collect_results(results)
    preflight = report = None
    try:
        if child_receipt.exists():
            preflight = read_report(child_receipt, 65536)
        if "results/QUALIFICATION.json" in public:
            report = read_report(public["results/QUALIFICATION.json"])
    except BaseException as exc:
        inventory_errors.append(dict(scope="result_or_preflight", error=str(exc)[:512]))
    child_ok = (type(preflight) is dict and preflight.get("passed") is True
        and preflight.get("scientific_entry_attempts") == 1
        and preflight.get("actual_environment") == packet["expected_environment"]
        and len(preflight.get("affinity", [])) == 1 and preflight.get("per_process_AS") == [AS_BYTES]*2
        and preflight.get("file_size_limit") == [FILE_BYTES]*2)
    schema_ok = type(report) is dict and report.get("schema") == "hepta.structured-context-qualification.v1"
    scientific_passed = schema_ok and report.get("passed") is True
    actual = report.get("actual_meter", {}).get("counts", {}) if schema_ok else {}
    actual_caps = (set(actual) == set(EXPECTED)
        and all(type(actual[k]) is int and 0 <= actual[k] <= cap for k,cap in EXPECTED.items()))
    complete = schema_ok and report.get("complete_fixed_work") is True and actual == EXPECTED
    names = {name.removeprefix("results/") for name in public}
    normal_public = set(PUBLIC_NAMES).issubset(names)
    normal_private = set(private["tensors"]) == {"private/"+n for n in PRIVATE_NAMES} and not private["pending"] and not private["unlisted"]
    code_consistent = supervision.get("scientific_exit_code") == (0 if scientific_passed else 1)
    supervision_ok = (not supervision.get("scientific_timeout") and not supervision.get("leader_left_descendants")
        and not supervision.get("adopted_descendants") and supervision.get("error") is None)
    transport_ok = (error is None and child_ok and supervision_ok and schema_ok and code_consistent
        and before == after and input_before == input_after == provided_after
        and not preservation and not inventory_errors and actual_caps
        and (not complete or (normal_public and normal_private)))
    receipt.update(source_after=after, sources_unchanged=before==after, input_after=input_after,
        provided_input_after=provided_after, inputs_unchanged=input_before==input_after==provided_after,
        child_preflight=preflight, preservation_errors=preservation, inventory_errors=inventory_errors,
        scientific_passed=scientific_passed, execution_complete=complete,
        actual_meter=actual, actual_caps_satisfied=actual_caps,
        functional_identity_passed=report.get("functional_identity_passed") if schema_ok else None,
        head_signal_and_fd_passed=report.get("head_signal_and_fd_passed") if schema_ok else None,
        normal_public_inventory_complete=normal_public, normal_private_inventory_complete=normal_private,
        public_names=sorted(names), private_names={k:sorted(v) for k,v in private.items()},
        transport_invariants_passed=transport_ok, passed=scientific_passed and transport_ok and code==0)
    phases["post_quiescence_identity_inventory_seconds"] = time.monotonic()-phase
    receipt["driver_seconds_before_receipt"] = time.monotonic()-began
    document(work/"RUN_RECEIPT.json", receipt)
    public.update({"sources/"+name:work/name for name in before})
    for name in ("RESOURCES.json", "CHILD_COMMAND.json", "CHILD_PREFLIGHT.json", "SUPERVISOR_COMMAND.json",
                 "SUPERVISOR_RECEIPT.json", "RUN_RECEIPT.json"):
        if (work/name).is_file():
            public[name] = work/name
    for name in ("science.stdout.log", "science.stderr.log", "supervisor.stdout.log", "supervisor.stderr.log"):
        if (logs/name).is_file() and not (logs/name).is_symlink():
            public["logs/"+name] = logs/name
    archives = make_archives(work, public, private, copies, scientific_passed, transport_ok, phases, began)
    print(json.dumps(dict(passed=archives["passed"], scientific_passed=scientific_passed,
        execution_complete=complete, transport_invariants_passed=transport_ok,
        whole_tree_quiescent=True, actual_meter=actual, driver_seconds=time.monotonic()-began,
        artifact_manifest=str(work/"artifacts/structured_artifact_manifest.json")), sort_keys=True))
    return 0 if archives["passed"] else 1


if __name__ == "__main__":
    path = Path(sys.argv[1])
    file_identity(path, 2097152)
    raise SystemExit(run(json.loads(path.read_bytes())))
