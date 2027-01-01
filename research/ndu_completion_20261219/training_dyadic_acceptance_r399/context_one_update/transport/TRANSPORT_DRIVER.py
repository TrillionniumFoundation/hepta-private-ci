"""One context-NDU update with fixed inputs and post-ECHILD evidence collection."""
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
from transport_io import (ARMS, PUBLIC_NAMES, EVENT_NAMES, PRIVATE_NAMES, DYADIC_NAMES,
    collect_results, document, file_identity, identity, make_archives, read_exact,
    safe_relative, write)

AS_BYTES = 16 * 1024 ** 3
QUALIFIER = "research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/qualify_training.py"
WORK_CAPS = dict(prediction_attempts=192, prediction_completed=192,
    dense_macs=1023541248, block_events=141312, output_bytes=29982720,
    model_backward_attempts=16, model_backward_completed=16)


def materialize(packet, work):
    if len(packet["sources"]) != packet["source_count"] or not 32 <= packet["source_count"] <= 96:
        raise ValueError("bounded immutable packet members")
    before, total = {}, 0
    for name, row in sorted(packet["sources"].items()):
        safe_relative(name)
        expected = row["identity"]
        if type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= 262144:
            raise ValueError("packet member byte bound")
        decoder = zlib.decompressobj()
        raw = decoder.decompress(base64.b85decode(row["compressed_b85"]), expected["bytes"]+1)
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or identity(raw) != expected:
            raise ValueError("immutable packet member")
        total += len(raw)
        if total > 2*1024*1024:
            raise ValueError("uncompressed source packet bound")
        write(work/name, raw)
        before[name] = identity(raw)
    for name in ("TRANSPORT_DRIVER.py", "transport_io.py"):
        read_exact(Path(__file__).with_name(name), before["transport/"+name])
    freeze = work/packet["scientific_freeze_path"]
    if file_identity(freeze) != packet["scientific_freeze_identity"]:
        raise ValueError("exact final scientific freeze")
    declared = json.loads(freeze.read_bytes())
    if (declared["schema"] != "hepta.global-ndu-training-source-freeze.v1"
            or len(declared["files"]) != packet["scientific_source_count"]
            or packet["scientific_source_count"] != 37):
        raise ValueError("frozen final scientific inventory")
    seen = set()
    for row in declared["files"]:
        name = row["relative_path"]
        safe_relative(name)
        if name in seen or before["science_repo/"+name] != {k: row[k] for k in ("bytes", "sha256")}:
            raise ValueError("unique canonical scientific source binding")
        seen.add(name)
    if QUALIFIER not in seen:
        raise ValueError("frozen original training entry")
    supervisor = work/"transport/training_supervisor_540.py"
    if file_identity(supervisor) != packet["supervisor_identity"]:
        raise ValueError("explicit 540-second supervisor revision")
    return before, freeze, supervisor


def prepare_inputs(packet, work):
    formal_root = os.environ.get("HEPTA_PRIVATE_INPUT_ROOT")
    if packet["execution_route"] == "colab_private_cpu600" and not formal_root:
        raise ValueError("formal cloud private input root is required")
    root = Path(formal_root or packet["rog_private_input_directory"]).resolve()
    declarations = packet["private_inputs"]
    if len(declarations) != 14 or sum(row["bytes"] for row in declarations.values()) != 3248049:
        raise ValueError("exact fourteen original development inputs")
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
            or manifest["schema"] != "hepta.global-ndu-development64-inputs.v1"
            or manifest["files"] != {k: v for k, v in before.items() if k != "INPUT_MANIFEST.json"}):
        raise ValueError("unchanged original prepared manifest")
    return root, output, before, copies


def resources(route):
    if route not in ("rog", "colab_private_cpu600"):
        raise ValueError("explicit reviewed execution route")
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise RuntimeError("no allowed CPU")
    os.sched_setaffinity(0, allowed[:1])
    inherited = resource.getrlimit(resource.RLIMIT_AS)
    if any(v != resource.RLIM_INFINITY and v < AS_BYTES for v in inherited):
        raise RuntimeError("inherited AS below declared sixteen-GiB contract")
    resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
    observation = None
    try:
        locations = [line.split("::",1)[1] for line in Path("/proc/self/cgroup").read_text().splitlines()
                     if line.startswith("0::")]
        if len(locations) == 1:
            cgroup = Path("/sys/fs/cgroup")/locations[0].lstrip("/")
            observation = dict(path=str(cgroup), memory_max=(cgroup/"memory.max").read_text().strip(),
                cpu_max=(cgroup/"cpu.max").read_text().strip(), own_pid=os.getpid(),
                own_pid_present=str(os.getpid()) in (cgroup/"cgroup.procs").read_text().split())
    except (OSError, ValueError) as error:
        observation = dict(error_type=type(error).__name__, error=str(error)[:512])
    return dict(affinity=sorted(os.sched_getaffinity(0)), per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        cgroup_observation=observation, execution_route=route,
        requested_H_memory_max_bytes=2147483648 if route == "rog" else None,
        aggregate_enforcement_not_inferred_from_request_or_AS=True,
        internal_activity_seconds=450, whole_scientific_tree_seconds=540, external_task_seconds=600,
        requested_torch_threads=1, requested_torch_interop_threads=1)


def read_report(path, maximum=4*1024*1024):
    file_identity(path, maximum)
    return json.loads(path.read_bytes())


def count_contract(report):
    if type(report) is not dict or type(report.get("actual_work")) is not dict:
        return False
    actual = report["actual_work"]
    if set(actual) != set(WORK_CAPS) or any(type(actual[k]) is not int or not 0 <= actual[k] <= cap
            for k, cap in WORK_CAPS.items()):
        return False
    if (actual["prediction_completed"] > actual["prediction_attempts"]
            or actual["model_backward_completed"] > actual["model_backward_attempts"]):
        return False
    for key, maximum in (("implicit_forward_attempts",22),("implicit_backward_attempts",5),
                         ("scalar_iterations",1760),("recorded_accepted_updates",1)):
        if type(report.get(key)) is not int or not 0 <= report[key] <= maximum:
            return False
    return report.get("native_calls") == 0

def successful_short_artifacts(report, public, private):
    """Join the new finite menu to exact retained bytes after ECHILD; no Tensor loads."""
    failures, checked = [], {}
    try:
        if (report.get("status") != "PASSED_SINGLE_CONTEXT_UPDATE"
                or report.get("execution_complete") is not True
                or report.get("declared_arms") != ["context_ndu"]
                or report.get("maximum_updates_per_arm") != 1
                or report.get("maximum_candidates_per_update") != 6
                or report.get("original_four_by_six_executed") is not False
                or report.get("physical_fees_in_objective") is not False
                or report.get("recorded_accepted_updates") != 1):
            raise ValueError("single-update report contract")
        arms = report["arms"]
        if (len(arms) != 1 or arms[0]["arm"] != "context_ndu"
                or arms[0]["accepted_updates"] != 1 or len(arms[0]["updates"]) != 1):
            raise ValueError("one real reported context update")
        trials = arms[0]["updates"][0]["trials"]
        if (type(trials) is not list or not 1 <= len(trials) <= 6
                or any(row["trial"] != j for j, row in enumerate(trials))
                or any(row["accepted"] is not False for row in trials[:-1])
                or trials[-1]["accepted"] is not True
                or trials[-1]["exact_observed_improvement"] is not True):
            raise ValueError("actual ordered six-proposal prefix")
        witnesses = {}
        for j, row in enumerate(trials):
            name = DYADIC_NAMES[j]
            ref = row["dyadic_witness"]
            expected = {key: ref[key] for key in ("bytes", "sha256")}
            if (ref != dict(file=name, **expected)
                    or file_identity(public["results/"+name],65536) != expected):
                raise ValueError("exact retained trial witness")
            witnesses[name] = expected
        present = {name.removeprefix("results/") for name in public
                   if name.startswith("results/DYADIC.")}
        if present != set(witnesses):
            raise ValueError("exact witness prefix inventory")
        declared = report["evidence"]["private_files"]
        if set(declared) != set(PRIVATE_NAMES):
            raise ValueError("declared exact fifteen private artifacts")
        private_pins = {}
        for name in PRIVATE_NAMES:
            expected = declared[name]
            if (type(expected) is not dict or set(expected) != {"bytes", "sha256"}
                    or file_identity(private["tensors"]["private/"+name], 4*1024*1024) != expected):
                raise ValueError("actual retained private artifact identity")
            private_pins[name] = expected
        one = arms[0]["updates"][0]
        if one["accepted"] is not True or one["status"] != "ACCEPTED":
            raise ValueError("single committed update report")
        for split in ("validation", "test"):
            initial, final = arms[0]["initial"][split], arms[0]["final"][split]
            if (initial["private_inputs"] != final["private_inputs"]
                    or set(initial["private_inputs"]) != {"image", "speech"}):
                raise ValueError("heldout target/mask/source receipt changed")
            for phase, evaluation in (("INITIAL", initial), ("FINAL", final)):
                if (set(evaluation["private_predictions"]) != {"image", "speech"}
                        or type(evaluation["generation"]) is not str
                        or len(evaluation["generation"]) != 64):
                    raise ValueError("heldout generation and prediction inventory")
                for kind in ("image", "speech"):
                    name = phase+".context_ndu."+kind+"."+split+".pt"
                    if evaluation["private_predictions"][kind] != dict(file=name, **declared[name]):
                        raise ValueError("before/after prediction artifact receipt")
            for kind in ("image", "speech"):
                name = "HELDOUT_INPUT.context_ndu."+kind+"."+split+".pt"
                if initial["private_inputs"][kind]["artifact"] != dict(file=name, **declared[name]):
                    raise ValueError("heldout target/mask artifact receipt")
        checked = dict(trial_witnesses=witnesses, private_artifacts=private_pins,
            accepted_updates=1, candidate_trials=len(trials),
            heldout_forward_calls_added_by_owner=0, tensor_loads=0,
            artifact_bytes_checked=True, tensor_payload_contents_parsed=False)
    except BaseException as exc:
        failures.append(dict(type=type(exc).__name__,message=str(exc)[:1024]))
    return dict(passed=not failures, failures=failures, checked=checked)


def run(packet):
    began = time.monotonic()
    os.umask(0o077)
    if packet["schema"] != "hepta.context-one-update-training-transport-packet.v1":
        raise ValueError("fixed training packet schema")
    work = Path.cwd()/"context_one_update_work"
    work.mkdir(mode=0o700, exist_ok=False)
    phases, phase = {}, time.monotonic()
    observed = resources(packet["execution_route"])
    document(work/"RESOURCES.json", observed)
    before, freeze, supervisor = materialize(packet, work)
    input_root, inputs, input_before, copied = prepare_inputs(packet, work)
    phases["resources_materialization_and_inputs_seconds"] = time.monotonic()-phase
    logs, results, child_cwd = work/"logs", work/"results", work/"scientific_cwd"
    logs.mkdir(mode=0o700)
    child_cwd.mkdir(mode=0o700)
    expected = packet["expected_environment"]
    if expected["torch"] not in ("2.9.1+cpu", "2.14.1+cpu") or expected["cuda"] is not None:
        raise ValueError("explicit reviewed CPU environment")
    argv = [str(work/"science_repo"/QUALIFIER), "--repo", str(work/"science_repo"),
        "--inputs", str(inputs), "--input-manifest-sha256", packet["input_manifest_sha256"],
        "--source-freeze", str(freeze), "--freeze-sha256", packet["scientific_freeze_identity"]["sha256"],
        "--expected-torch", expected["torch"], "--expected-python", expected["python"], "--output", str(results)]
    child_config, child_receipt = work/"CHILD_COMMAND.json", work/"CHILD_PREFLIGHT.json"
    document(child_config, dict(schema="hepta.global-ndu-training-child-command.v1",
        argv=argv, receipt=str(child_receipt), expected_environment=expected))
    command = [sys.executable, "-B", str(work/"transport/SCIENCE_CHILD.py"), str(child_config)]
    config, supervision_path = work/"SUPERVISOR_COMMAND.json", work/"SUPERVISOR_RECEIPT.json"
    document(config, dict(schema="hepta.completion-supervisor-command.v1", argv=command,
        deadline_seconds=540, stdout=str(logs/"training.stdout.log"), stderr=str(logs/"training.stderr.log")))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
        OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
    env.pop("PYTHONPATH",None)
    phase = time.monotonic()
    process = code = error = None
    with (logs/"supervisor.stdout.log").open("xb") as stdout, (logs/"supervisor.stderr.log").open("xb") as stderr:
        try:
            process = subprocess.Popen([sys.executable,"-B",str(supervisor),"--config",str(config),
                "--receipt",str(supervision_path)], stdout=stdout, stderr=stderr, env=env,
                cwd=str(child_cwd), start_new_session=True)
            code = process.wait(timeout=548)
        except BaseException as exc:
            error = dict(type=type(exc).__name__, message=str(exc)[:1024], traceback=traceback.format_exc()[-4096:])
            if process is not None and process.poll() is None:
                try:
                    process.terminate()
                    try:
                        code = process.wait(timeout=7)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        code = process.wait(timeout=2)
                except BaseException as cleanup_error:
                    error["cleanup_error"] = dict(type=type(cleanup_error).__name__,message=str(cleanup_error)[:512])
    phases["supervision_inclusive_seconds"] = time.monotonic()-phase
    supervision = None
    if supervision_path.is_file() and supervision_path.stat().st_size <= 65536:
        supervision = json.loads(supervision_path.read_bytes())
    quiet = isinstance(supervision,dict) and supervision.get("complete_tree_quiescent") is True
    receipt = dict(schema="hepta.context-one-update-training-transport-run.v1", passed=False,
        scientific_argv=argv, command=command, scientific_cwd=str(child_cwd),
        supervision=supervision, supervisor_returncode=code, transport_error=error,
        whole_tree_quiescent_before_artifact_io=quiet, resources=observed,
        source_before=before, input_before=input_before, host_phases=phases,
        expected_environment=expected, no_automatic_scientific_retry=True,
        unknown_failed_work_not_inferred_zero=True,
        training_updates_are_actual_reported_values_not_wrapper_constants=True,
        external_delivery_acknowledged=False)
    if not quiet:
        document(work/"QUIESCENCE_FAILURE_RECEIPT.json",receipt)
        raise RuntimeError("ECHILD unproved: refuse artifact/log hash I/O")
    phase = time.monotonic()
    after, input_after, provided_after, preservation = {}, {}, {}, []
    for name, pin in before.items():
        try:
            after[name] = identity(read_exact(work/name,pin,262144))
        except BaseException as exc:
            preservation.append(dict(scope="source",path=name,error=str(exc)[:512]))
    for name in ("TRANSPORT_DRIVER.py","transport_io.py"):
        try:
            read_exact(Path(__file__).with_name(name), before["transport/"+name])
        except BaseException as exc:
            preservation.append(dict(scope="executed_transport",path=name,error=str(exc)[:512]))
    for name, pin in input_before.items():
        for scope, path, target in (("copied",copied[name],input_after),("provided",input_root/name,provided_after)):
            try:
                target[name] = identity(read_exact(path,pin))
            except BaseException as exc:
                preservation.append(dict(scope=scope,path=name,error=str(exc)[:512]))
    public, private, inventory_errors = collect_results(results)
    preflight = report = None
    try:
        if child_receipt.exists():
            preflight = read_report(child_receipt,65536)
        if "results/RESULT.json" in public:
            report = read_report(public["results/RESULT.json"])
    except BaseException as exc:
        inventory_errors.append(dict(scope="result_or_preflight",error=str(exc)[:512]))
    child_ok = (type(preflight) is dict and preflight.get("passed") is True
        and preflight.get("scientific_entry_attempts") == 1
        and preflight.get("torch") == expected["torch"] and preflight.get("python_version") == expected["python"]
        and preflight.get("torch_cuda") is None and len(preflight.get("affinity",[])) == 1
        and preflight.get("address_space") == [AS_BYTES]*2)
    scientific_passed = type(report) is dict and report.get("passed") is True
    schema_ok = type(report) is dict and report.get("schema") == "hepta.global-ndu-training-context-one-update.v1"
    names = {name.removeprefix("results/") for name in public}
    normal_public = set(PUBLIC_NAMES).issubset(names) and "EVENTS.000.jsonl" in names
    normal_private = set(private["tensors"]) == {"private/"+n for n in PRIVATE_NAMES} and not private["pending"] and not private["unlisted"]
    complete_arms = False
    if schema_ok:
        arms = report.get("arms",[])
        complete_arms = (len(arms) == 1 and [r.get("arm") for r in arms] == list(ARMS)
            and all(r.get("completed") is True for r in arms)
            and len(arms[0].get("updates", [])) == 1
            and len(arms[0]["updates"][0].get("trials", [])) <= 6)
    actual_caps = count_contract(report)
    short_artifacts = (successful_short_artifacts(report, public, private)
        if scientific_passed and schema_ok else None)
    entry_code = supervision.get("scientific_exit_code")
    code_consistent = entry_code == (0 if scientific_passed else 1)
    supervision_ok = (not supervision.get("scientific_timeout") and not supervision.get("leader_left_descendants")
        and not supervision.get("adopted_descendants") and supervision.get("error") is None)
    transport_ok = (error is None and child_ok and supervision_ok and schema_ok and code_consistent
        and before == after and input_before == input_after == provided_after
        and not preservation and not inventory_errors and actual_caps
        and (not scientific_passed or (normal_public and normal_private and complete_arms
            and short_artifacts is not None and short_artifacts["passed"])))
    receipt.update(source_after=after,sources_unchanged=before==after,
        input_after=input_after,provided_input_after=provided_after,
        inputs_unchanged=input_before==input_after==provided_after,child_preflight=preflight,
        preservation_errors=preservation,inventory_errors=inventory_errors,
        scientific_passed=scientific_passed,scientific_status=report.get("status") if schema_ok else None,
        execution_complete=report.get("execution_complete") if schema_ok else None,
        actual_work=report.get("actual_work") if schema_ok else None,
        accepted_updates=report.get("recorded_accepted_updates") if schema_ok else None,
        actual_caps_satisfied=actual_caps,child_preflight_passed=child_ok,
        normal_public_inventory_complete=normal_public,normal_private_inventory_complete=normal_private,
        complete_fixed_arms=complete_arms,short_artifact_admission=short_artifacts,public_names=sorted(names),
        private_names={key:sorted(value) for key,value in private.items()},
        transport_invariants_passed=transport_ok,passed=scientific_passed and transport_ok and code==0)
    phases["post_quiescence_identity_inventory_seconds"] = time.monotonic()-phase
    receipt["driver_seconds_before_receipt"] = time.monotonic()-began
    document(work/"RUN_RECEIPT.json",receipt)
    public.update({"sources/"+name:work/name for name in before})
    for name in ("RESOURCES.json","CHILD_COMMAND.json","CHILD_PREFLIGHT.json","SUPERVISOR_COMMAND.json","SUPERVISOR_RECEIPT.json","RUN_RECEIPT.json"):
        if (work/name).is_file():
            public[name] = work/name
    bootstrap = child_cwd/"TRAINING_BOOTSTRAP_FAILURE.json"
    if bootstrap.is_file() and not bootstrap.is_symlink():
        public["bootstrap/TRAINING_BOOTSTRAP_FAILURE.json"] = bootstrap
    for name in ("training.stdout.log","training.stderr.log","supervisor.stdout.log","supervisor.stderr.log"):
        if (logs/name).is_file() and not (logs/name).is_symlink():
            public["logs/"+name] = logs/name
    artifacts = make_archives(work,public,private,copied,scientific_passed,transport_ok,phases,began)
    print(json.dumps(dict(passed=artifacts["passed"],scientific_passed=scientific_passed,
        transport_invariants_passed=transport_ok,actual_work=receipt["actual_work"],
        accepted_updates=receipt["accepted_updates"],whole_tree_quiescent=True,
        driver_seconds=time.monotonic()-began,
        artifact_manifest=str(work/"artifacts/training_artifact_manifest.json")),sort_keys=True))
    return 0 if artifacts["passed"] else 1


if __name__ == "__main__":
    try:
        path = Path(sys.argv[1])
        file_identity(path,2*1024*1024)
        raise SystemExit(run(json.loads(path.read_bytes())))
    except SystemExit:
        raise
    except BaseException as error:
        failure = dict(schema="hepta.context-one-update-training-transport-failure.v1",
            error_type=type(error).__name__,error=str(error)[:1024],traceback=traceback.format_exc()[-8192:],
            scientific_retry_performed=False,scientific_completion_not_inferred=True)
        try:
            document(Path.cwd()/"TRAINING_TRANSPORT_FAILURE.json",failure)
        except BaseException:
            pass
        raise
