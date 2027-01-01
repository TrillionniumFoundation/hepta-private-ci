"""One reviewed bulk full-frame request; no execution at import time."""
from collections import Counter
from fractions import Fraction
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import platform
import resource
import shutil
import signal
import stat
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parent
LIMITS = dict(cpu_seconds=600, cpu_hard_seconds=610, wall_trigger_seconds=620,
    address_space_bytes=2147483648, single_file_bytes=33554432,
    durable_output_trigger_bytes=67108864, temporary_output_trigger_bytes=67108864,
    minimum_durable_free_bytes=536870912, minimum_temporary_free_bytes=268435456,
    durable_free_abort_bytes=134217728, temporary_free_abort_bytes=67108864,
    monitor_interval_seconds=1)
SERVICE_LIMITS = dict(max_candidates=1, max_total_wall_ms=600000,
    max_native_wall_ms=5000, max_memory_bytes="536870912")
REQUEST_KEY = "integer-bellman-bulk-frame01/1"


class BudgetStop(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    require(stat.S_ISREG(path.lstat().st_mode), "expected regular file: " + str(path))
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def free_bytes(path):
    s = os.statvfs(path)
    return s.f_bavail * s.f_frsize


def size_bytes(directory):
    total = 0
    if directory.exists():
        for path, dirs, files in os.walk(directory, followlinks=False):
            for name in files:
                try:
                    item = os.lstat(Path(path) / name)
                    if stat.S_ISREG(item.st_mode):
                        total += item.st_size
                except FileNotFoundError:
                    pass
    return total


def cpu_usage(who):
    r = resource.getrusage(who)
    return dict(user_seconds=r.ru_utime, system_seconds=r.ru_stime,
                maximum_resident_kib=r.ru_maxrss)


def safe_relative(value):
    p = PurePosixPath(value)
    require(not p.is_absolute() and ".." not in p.parts, "unsafe source-relative path")
    return p.parts


def check_sources(m, original):
    for path, want in m["frozen_sources"].items():
        require(identity(ROOT / "bridge_source" / Path(*safe_relative(path))) == want,
                "copied source differs: " + path)
    for path, want in m["materialized"].items():
        require(identity(ROOT / "frozen_request" / Path(*safe_relative(path))) == want,
                "materialized input differs: " + path)
    inventory_path = original / "evidence/SOURCE_TRACKED_MANIFEST.json"
    require(identity(inventory_path) == m["source_inventory"], "compiler inventory differs")
    inventory = json.loads(inventory_path.read_bytes())
    require(inventory["pin"] == m["hepta_pin"] and len(inventory["files"]) == 6341,
            "compiler source pin or count differs")
    hepta = original / "hepta_pin"
    for item in inventory["files"]:
        require(item["kind"] == "file", "non-file in source inventory")
        selected = hepta.joinpath(*safe_relative(item["path"]))
        require(identity(selected) == dict(bytes=item["bytes"], sha256=item["sha256"]),
                "compiler source bytes differ: " + item["path"])
    return hepta


def expected_path_map(head):
    positions = {(r["net_index"], r["remaining"]): i for i, r in enumerate(head["rows"])}
    coordinates, rows = {0: (0, 3)}, []
    for index in range(15):
        k, h = coordinates[index]
        row_id = positions[(k, h)]
        r = head["rows"][row_id]
        rows.append(dict(path_index=index, head_row_id=row_id, coordinates=[k, h],
            belief=r["belief"], q=r["q"], value=r["value"], action=r["action"],
            action_mask=r["action_mask"], head_observation_children=r["observation_children"]))
        if h:
            coordinates[2*index+1] = (k-1, h-1)
            coordinates[2*index+2] = (k+1, h-1)
    return rows


def frame_readback(request, after, frozen_paths, raw):
    """Retain normalized actual frame values; coordinates come from the frozen path map."""
    parsed = raw.parse_output(after)
    nodes = parsed["nodes"]
    require(len(nodes) == 15 and len(frozen_paths) == 15, "full frame count differs")
    result = []
    for node, expected in zip(nodes, frozen_paths):
        require(node["index"] == expected["path_index"], "frame path index differs")
        h = expected["coordinates"][1]
        denominator = request._compiled.q_w * node["scale"] * node["total"]
        def pair(value):
            return [value.numerator, value.denominator]
        qs = [pair(Fraction(node["masses"][0], node["total"])),
              pair(Fraction(node["masses"][1], node["total"])),
              pair(Fraction(node["observation"], denominator)) if h else None]
        value = pair(Fraction(node["scaled_value"], denominator))
        require(qs == expected["q"] and value == expected["value"]
                and node["action"] == expected["action"] and node["depth"] == h,
                "actual full-frame value differs from frozen head")
        require(expected["action_mask"] == [True, True, h > 0],
                "frozen unavailable-observation mask differs")
        result.append(dict(path_index=node["index"], head_row_id=expected["head_row_id"],
            coordinates_from_frozen_path_map=expected["coordinates"], raw_native_frame=node,
            normalized_actual_q=qs, normalized_actual_value=value, actual_action=node["action"],
            frozen_action_mask=expected["action_mask"], frozen_head_match=True))
    require(len({tuple(x["coordinates_from_frozen_path_map"]) for x in result}) == 10,
            "unique head coordinate count differs")
    return dict(schema="hepta.finite-bulk-full-frame-readback.v1",
        output_sha256=hashlib.sha256(after).hexdigest(), nodes=result, path_nodes=15,
        unique_head_coordinates=10, parsed_answer=parsed["answer"], parsed_counters=parsed["counters"],
        coordinates_are_host_path_mapping=True, native_abi_does_not_emit_k=True,
        expected_steps_and_success_probability_are_not_native_outputs=True)


def main():
    started = time.monotonic()
    require(len(sys.argv) == 4 and sys.argv[1] == "--execute",
            "reviewed --execute MANIFEST_SHA256 EVIDENCE_PATH required")
    manifest_path = ROOT / "FRAME_MANIFEST.private.json"
    require(identity(manifest_path)["sha256"] == sys.argv[2], "reviewed manifest differs")
    m = json.loads(manifest_path.read_bytes())
    evidence = Path(sys.argv[3]).resolve()
    temporary = ROOT / "runtime_tmp_frame_r1_01"
    original = Path(m["read_only_original_preparation"]).resolve(strict=True)
    require(hashlib.sha256(str(evidence).encode()).hexdigest() == m["evidence_location_sha256"],
            "reviewed durable evidence path differs")
    require(identity(Path(__file__)) == m["runner"] and m["limits"] == LIMITS,
            "runner or outer limits differ")
    require(m["service_limits"] == SERVICE_LIMITS and m["request_key"] == REQUEST_KEY,
            "service budget or owned request key differs")
    require(not evidence.exists() and not temporary.exists(),
            "original attempt exists: reconcile it, never replay")
    require(not any(k.startswith(("HEPTA_HIA", "HIA_")) for k in os.environ),
            "unexpected installation selector environment")
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "wrong target ABI")
    require(dict(version=platform.python_version(), binary=identity(Path(sys.executable).resolve()))
            == m["python"], "Python identity differs")
    for name, want in m["execution_tools"].items():
        selected = shutil.which(name)
        require(selected is not None and identity(Path(selected).resolve()) == want["binary"],
                "execution tool differs: " + name)
    require(free_bytes(evidence.parent) >= LIMITS["minimum_durable_free_bytes"]
            and free_bytes(ROOT) >= LIMITS["minimum_temporary_free_bytes"],
            "insufficient free space before any HIA construction")
    allowed = os.sched_getaffinity(0)
    require(bool(allowed), "no allowed CPU")
    os.sched_setaffinity(0, {min(allowed)})
    resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_seconds"], LIMITS["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["single_file_bytes"],) * 2)
    hepta = check_sources(m, original)
    frozen = ROOT / "frozen_request"
    protocol = (frozen / "PROTOCOL.json").read_bytes()
    protocol_document = json.loads(protocol)
    require(protocol_document["sources"] == m["runtime_source_closure"], "inner source closure differs")
    head = json.loads((frozen / "HEAD.json").read_bytes())
    paths = json.loads((frozen / "PATH_NODES.json").read_bytes())
    require(paths["path_nodes"] == expected_path_map(head) and paths["unique_head_rows"] == 10,
            "15-path/10-coordinate frozen mapping differs")
    expected = m["expected"]
    row = head["rows"][9]
    require(row["value"] == expected["native_value"] and row["action"] == expected["native_action"]
            and row["expected_steps"] == expected["oracle_only_expected_steps"]
            and row["success_probability"] == expected["oracle_only_success_probability"],
            "frozen oracle expectations differ")
    require(not any(x == "tools" or x.startswith("tools.") or x == "hepta"
                    or x.startswith("hepta.") for x in sys.modules), "fresh module namespace required")
    sys.path.insert(0, str(ROOT / "bridge_source"))
    from tools.hcsn.finite_observation_bulk_native_20261231.bridge import BoundRequest
    from tools.hcsn.finite_observation_bulk_native_20261231 import adapter
    from tools.hcsn.finite_observation_bulk_native_20261231.transport import admission_workload, freeze_protocol, invoke_once
    from tools.hcsn.integer_mass_bellman_native_20261231 import raw
    require(adapter.INSTALLATION == m["installation"] and adapter.IMAGE == m["expected_image"]
            and adapter.SOURCE_SHA == m["candidate_source"]["sha256"] and adapter.PIN == m["hepta_pin"],
            "new adapter constants differ")
    require((adapter.PIN_READ_LIMIT, adapter.PIN_TIMEOUT_SECONDS, adapter.PIN_REAP_SECONDS)
            == (16384, 10, 2), "bounded pin helper differs")
    request = BoundRequest((frozen / "HEAD.json").read_bytes(),
        m["materialized"]["HEAD.json"]["sha256"], 9, (0, 3), "query")
    require(freeze_protocol(request) == protocol
            and adapter.canonical(admission_workload(request)) + b"\n"
            == (frozen / "ADMISSION_WORKLOAD.json").read_bytes()
            and adapter.canonical(request.binding()) + b"\n" == (frozen / "BINDING.json").read_bytes(),
            "materialized protocol, binding or three-case workload differs")
    require(request.config == (frozen / "config.bin").read_bytes()
            and request.query == (frozen / "query.bin").read_bytes()
            and request.before == (frozen / "before.bin").read_bytes(), "packed ABI input differs")
    os.environ["GIT_NO_LAZY_FETCH"] = "1"
    os.environ["GIT_OPTIONAL_LOCKS"] = "0"
    os.environ["GIT_TERMINAL_PROMPT"] = "0"
    adapter.pin(hepta)
    evidence.mkdir(mode=0o700, exist_ok=False)
    temporary.mkdir(mode=0o700, exist_ok=False)
    os.environ["TMPDIR"] = str(temporary)
    tempfile.tempdir = str(temporary)
    work = evidence / "native_attempt_01"
    observations = dict(max_durable_bytes=0, max_temporary_bytes=0,
        lowest_durable_free=free_bytes(evidence), lowest_temporary_free=free_bytes(ROOT))

    def monitor(signum, _frame):
        durable, temps = size_bytes(evidence), size_bytes(temporary)
        df, tf = free_bytes(evidence), free_bytes(ROOT)
        observations["max_durable_bytes"] = max(observations["max_durable_bytes"], durable)
        observations["max_temporary_bytes"] = max(observations["max_temporary_bytes"], temps)
        observations["lowest_durable_free"] = min(observations["lowest_durable_free"], df)
        observations["lowest_temporary_free"] = min(observations["lowest_temporary_free"], tf)
        reason = ("signal" if signum != signal.SIGALRM else
            "wall" if time.monotonic() - started >= LIMITS["wall_trigger_seconds"] else
            "durable_output" if durable > LIMITS["durable_output_trigger_bytes"] else
            "temporary_output" if temps > LIMITS["temporary_output_trigger_bytes"] else
            "durable_free" if df < LIMITS["durable_free_abort_bytes"] else
            "temporary_free" if tf < LIMITS["temporary_free_abort_bytes"] else None)
        if reason:
            signal.setitimer(signal.ITIMER_REAL, 0)
            raise BudgetStop(reason)

    for sig in (signal.SIGALRM, signal.SIGTERM, signal.SIGXCPU, signal.SIGXFSZ):
        signal.signal(sig, monitor)
    stdout = (evidence / "stdout.txt").open("xb")
    stderr = (evidence / "stderr.txt").open("xb")
    sys.stdout.flush()
    sys.stderr.flush()
    os.dup2(stdout.fileno(), 1)
    os.dup2(stderr.fileno(), 2)
    adapter.save(evidence / "RUN_INTENT.json", dict(manifest_sha256=sys.argv[2],
        protocol=adapter.identity(protocol), pid=os.getpid(), request_key=REQUEST_KEY,
        maximum_native_calls=7, constructor_admission_calls=6, owned_calls=1,
        planned_compiler_emissions=2, maximum_reference_cases=6,
        limits=LIMITS, observations_before=observations.copy(), automatic_retry=False))
    signal.setitimer(signal.ITIMER_REAL, 1, 1)
    native = None
    successful_custody_complete = False
    try:
        monitor(signal.SIGALRM, None)
        source = adapter.SOURCE_FILE.read_bytes()
        with adapter.NativeIntegerBellmanBulkV1(hepta, work, source,
                admission_workload(request)["cases"], adapter.identity(protocol)["sha256"]) as native:
            journal_handle = native.journal
            context_document = json.loads((work / "CONTEXT_MANIFEST.json").read_bytes())
            require(all(context_document["budget"].get(k) == v for k, v in SERVICE_LIMITS.items())
                    and context_document["budget"].get("max_model_tokens") == 0,
                    "actual fresh context budget differs")
            require(native.receipt["build"]["candidate"]["sha256"]
                    == m["expected_canonical_core_sha256"], "actual canonical Core differs")
            before_owned = time.monotonic()
            checked, receipt = invoke_once(native, request, protocol)
            owned_host_call_elapsed = time.monotonic() - before_owned
            require(checked["checked_nodes"] == 15 and checked["value"] == expected["native_value"]
                    and checked["action"] == expected["native_action"]
                    and checked["q"] == [[1, 2], [1, 2], [413, 512]],
                    "actual decoded root differs from frozen oracle")
            after = (work / "calls/0001/returned_2.bin").read_bytes()
            require(adapter.identity(after) == m["expected_normal_output"],
                    "owned output differs from previously frozen numeric digest")
            decoded = frame_readback(request, after, paths["path_nodes"], raw)
            adapter.save(work / "FULL_FRAME_READBACK.json", decoded)
            build = native.receipt
            acquired = native.acquired
        closure = json.loads((work / "OWNER_CLOSED.json").read_bytes())
        adapter.validate_closed(closure)
        observation = json.loads((work / "OWNER_CLOSED_OBSERVATION.json").read_bytes())
        require(observation["exists"] is True and observation["closed"] is True
                and observation["state"] == "closed" and observation["pending_invocations"] == []
                and observation["completed_invocations"] == 1
                and observation["read_only"] is True
                and observation["native_execution_performed"] is False,
                "original owner does not confirm exactly one completed call and closure")
        require(len(observation["leases"]) == 1, "owner acquisition count differs")
        lease = observation["leases"][0]
        require(lease["request_id"] == "kernel" and lease["lease"] == acquired
                and lease["request"] == native.close_plan["kernel"] and lease["state"] == "released"
                and lease["release_result"]["released"] is True
                and lease["release_result"]["generation"] == acquired["generation"],
                "original acquisition or release identity differs")
        require(native.sequence == 1 and native.owner is None and native.service is None
                and native.journal is None and journal_handle.closed, "adapter cleanup did not return")
        strict = build["admission"]["strict_reference_and_snapshot_checks"]
        require(build["admission"]["measured_calls"] == 6 and strict["native_calls"] == 6
                and strict["reference_cases"] == 6, "actual admission counts differ")
        methods = dict(Counter(native.methods))
        require(methods.get("hia_context") == 1 and methods.get("hia_candidate") == 1
                and methods.get("hia_emit") == 1 and methods.get("hia_verify") == 2
                and methods.get("hia_evaluate") == 1 and methods.get("hia_adopt") == 1,
                "actual finite service method counts differ")
        require(build["encoding"]["checks"][0]["checker"]["method"] == "complete_native_rederivation",
                "second compiler emission not established by original encoding receipt")
        adapter.pin(hepta)
        check_sources(m, original)
        require(identity(Path(__file__)) == m["runner"]
                and identity(manifest_path)["sha256"] == sys.argv[2], "runner or manifest changed")
        adapter.save(evidence / "CLOSED.json", dict(service_close_returned=True,
            journal_closed=journal_handle.closed, owner_close=closure, owner_observation=observation,
            no_pending_invocations=True, original_lease_released=True, native_sequence=native.sequence))
        monitor(signal.SIGALRM, None)
        observations["final_durable_bytes_before_result"] = size_bytes(evidence)
        observations["final_temporary_bytes_before_result"] = size_bytes(temporary)
        result = dict(status="passed_fixed_full_frame_owner_qualification",
            manifest_sha256=sys.argv[2], protocol_sha256=adapter.identity(protocol)["sha256"],
            new_profile=adapter.PROFILE, compiler_emissions=2, reference_cases=6,
            reference_processes=2, admission_native_calls=6, admission_native_processes=2,
            owned_native_calls=1, owned_native_processes=1, total_native_calls=7,
            kernel_slot_adoptions=1, production_model_adoptions=0, methods=methods,
            checked=checked, full_frame_readback=identity(work / "FULL_FRAME_READBACK.json"),
            original_owned_receipt=identity(work / "calls/0001/RECEIPT.json"),
            build=build, closure=closure, owner_observation=observation,
            process_cpu=cpu_usage(resource.RUSAGE_SELF),
            reaped_child_cpu=cpu_usage(resource.RUSAGE_CHILDREN),
            elapsed_before_result_seconds=time.monotonic()-started,
            owned_host_invoke_and_decode_elapsed_seconds=owned_host_call_elapsed,
            owned_ffi_only_time_not_exported_by_original_receipt=True,
            resource_observations=observations,
            oracle_only=dict(expected_steps=[19, 8], success_probability=[27, 32]),
            oracle_only_not_direct_native_outputs=True,
            scope="Only this exact complete head, root query and 15 path nodes; not all ABI inputs, live observations or Agentd.",
            full_domain_equivalence=False, Cell_or_Agentd_qualification=False,
            acceptance="Require original outer exit 0, all RESULT/CLOSED/owner/buffer/frame records and no FAILURE.")
        adapter.save(evidence / "RUN_RESULT.private.json", result)
        print(json.dumps(dict(status=result["status"], native_calls=7, nodes=15,
            unique_head_coordinates=10, protocol_sha256=result["protocol_sha256"],
            owner_closed=True, original_output_bound=True)), flush=True)
        sys.stdout.flush()
        sys.stderr.flush()
        os.fsync(1)
        os.fsync(2)
        monitor(signal.SIGALRM, None)
        signal.setitimer(signal.ITIMER_REAL, 0)
        successful_custody_complete = True
        return 0
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        try:
            adapter.save(evidence / "RUN_FAILURE.private.json", dict(type=type(error).__name__,
                error=str(error), elapsed_seconds=time.monotonic()-started,
                process_cpu=cpu_usage(resource.RUSAGE_SELF),
                reaped_child_cpu=cpu_usage(resource.RUSAGE_CHILDREN),
                resource_observations=observations,
                recovery="Reconcile original build/admission/owner/call records; no automatic retry.",
                counts="Unresolved until original retained records are counted."))
        except BaseException as secondary:
            error.add_note("failure retention also failed: " + repr(secondary))
        traceback.print_exc()
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if not successful_custody_complete:
            sys.stdout.flush()
            sys.stderr.flush()
            os.fsync(1)
            os.fsync(2)


if __name__ == "__main__":
    raise SystemExit(main())
