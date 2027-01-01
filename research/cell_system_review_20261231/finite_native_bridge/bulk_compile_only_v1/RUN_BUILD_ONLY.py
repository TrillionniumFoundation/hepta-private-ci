"""One reviewed compile-only request. No evaluation, adoption, VM or native call."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import platform
import resource
import shutil
import signal
import stat
import struct
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parent
LIMITS = dict(cpu_seconds=120, cpu_hard_seconds=130, wall_trigger_seconds=150,
    address_space_bytes=2147483648, single_file_bytes=33554432,
    durable_output_trigger_bytes=67108864, temporary_output_trigger_bytes=67108864,
    minimum_durable_free_bytes=536870912, minimum_temporary_free_bytes=268435456,
    durable_free_abort_bytes=134217728, temporary_free_abort_bytes=67108864,
    monitor_interval_seconds=1)
ALLOWED = frozenset(("hia_describe", "hia_read", "hia_artifact", "hia_context",
                     "hia_candidate", "hia_verify", "hia_emit"))
METHOD_CAPS = dict(hia_describe=2, hia_read=12, hia_artifact=12, hia_context=1,
                   hia_candidate=1, hia_verify=2, hia_emit=1)


class BudgetStop(RuntimeError):
    pass


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def free_bytes(path):
    value = os.statvfs(path)
    return value.f_bavail * value.f_frsize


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


def main():
    started = time.monotonic()
    if len(sys.argv) != 4 or sys.argv[1] != "--execute":
        raise SystemExit("reviewed --execute MANIFEST_SHA256 EVIDENCE_PATH required")
    manifest_path = ROOT / "BUILD_ONLY_MANIFEST.private.json"
    if identity(manifest_path)["sha256"] != sys.argv[2]:
        raise SystemExit("reviewed manifest differs")
    m = json.loads(manifest_path.read_bytes())
    evidence = Path(sys.argv[3]).resolve()
    temporary = ROOT / "runtime_tmp_build_01"
    original = Path(m["read_only_original_preparation"]).resolve(strict=True)
    if hashlib.sha256(str(evidence).encode()).hexdigest() != m["evidence_location_sha256"]:
        raise SystemExit("reviewed evidence path differs")
    if m["runner"] != identity(Path(__file__)) or m["limits"] != LIMITS:
        raise SystemExit("runner or budget differs")
    if m["allowed_methods"] != sorted(ALLOWED) or m["method_caps"] != METHOD_CAPS:
        raise SystemExit("compile-only method boundary differs")
    if evidence.exists() or temporary.exists():
        raise SystemExit("prior attempt exists; reconcile it, never replay")
    if any(k.startswith(("HEPTA_HIA", "HIA_")) for k in os.environ):
        raise SystemExit("unexpected installation selector environment")
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise SystemExit("wrong target architecture")
    if dict(version=platform.python_version(), binary=identity(Path(sys.executable).resolve())) != m["python"]:
        raise SystemExit("Python identity differs")
    for name, want in m["execution_tools"].items():
        selected = shutil.which(name)
        if selected is None or identity(Path(selected).resolve()) != want["binary"]:
            raise SystemExit("execution tool differs: " + name)
    if (free_bytes(evidence.parent) < LIMITS["minimum_durable_free_bytes"]
            or free_bytes(ROOT) < LIMITS["minimum_temporary_free_bytes"]):
        raise SystemExit("insufficient space before any HIA construction")
    allowed = os.sched_getaffinity(0)
    if not allowed:
        raise SystemExit("no allowed CPU")
    os.sched_setaffinity(0, {min(allowed)})
    resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_seconds"], LIMITS["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["single_file_bytes"],) * 2)
    source = ROOT / "integer_mass_bellman_bulk_v1.hepta"
    if identity(source) != m["candidate_source"]:
        raise SystemExit("candidate source differs")
    for path, want in m["original_source_closure"].items():
        if identity(original / "bridge_source" / path) != want:
            raise SystemExit("original helper source differs: " + path)
    for path, want in m["frozen_inputs"].items():
        if identity(original / "frozen_request" / path) != want:
            raise SystemExit("frozen input differs: " + path)
    inventory_path = original / "evidence/SOURCE_TRACKED_MANIFEST.json"
    if identity(inventory_path) != m["source_inventory"]:
        raise SystemExit("compiler source inventory differs")
    inventory = json.loads(inventory_path.read_bytes())
    hepta = original / "hepta_pin"
    if inventory["pin"] != m["hepta_pin"] or len(inventory["files"]) != 6341:
        raise SystemExit("compiler source pin or inventory count differs")
    for item in inventory["files"]:
        relative = PurePosixPath(item["path"])
        if relative.is_absolute() or ".." in relative.parts or item["kind"] != "file":
            raise SystemExit("unsafe or changed source inventory entry")
        selected = hepta.joinpath(*relative.parts)
        if not stat.S_ISREG(selected.lstat().st_mode) or identity(selected) != dict(bytes=item["bytes"], sha256=item["sha256"]):
            raise SystemExit("installed compiler source byte mismatch: " + item["path"])
    workload_bytes = (original / "frozen_request/ADMISSION_WORKLOAD.json").read_bytes()
    workload = json.loads(workload_bytes)
    if (len(workload["cases"]) != 3 or workload["warmup_iterations"] != 0
            or workload["repetitions"] != 1
            or workload["foreign_buffer_exports"] != [dict(function="integer_mass_bellman", max_buffer_bytes=262144)]):
        raise SystemExit("frozen future workload structure differs")
    sys.path.insert(0, str(original / "bridge_source"))
    from tools.hcsn.integer_mass_bellman_native_20261231 import adapter
    os.environ["GIT_NO_LAZY_FETCH"] = "1"
    os.environ["GIT_OPTIONAL_LOCKS"] = "0"
    os.environ["GIT_TERMINAL_PROMPT"] = "0"
    adapter.pin(hepta)
    evidence.mkdir(mode=0o700, exist_ok=False)
    temporary.mkdir(mode=0o700, exist_ok=False)
    os.environ["TMPDIR"] = str(temporary)
    tempfile.tempdir = str(temporary)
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
    sys.stdout.flush(); sys.stderr.flush()
    os.dup2(stdout.fileno(), 1); os.dup2(stderr.fileno(), 2)
    adapter.save(evidence / "RUN_INTENT.json", dict(manifest_sha256=sys.argv[2],
        source=identity(source), pid=os.getpid(), limits=LIMITS,
        planned_compiler_emissions=2, maximum_CoreVM_calls=0, maximum_native_calls=0,
        no_evaluation_or_adoption=True, automatic_retry=False))
    signal.setitimer(signal.ITIMER_REAL, 1, 1)
    service = journal = None
    construction_attempted = False
    methods = []
    closure = dict(service_constructed=False, service_close_attempted=False,
                   service_close_returned=False, journal_close_attempted=False,
                   journal_closed=False, owner_constructed=False)
    successful_custody_complete = False

    def close_resources():
        nonlocal service, journal
        errors = []
        if service is not None:
            closing_service, service = service, None
            closure["service_close_attempted"] = True
            try:
                closing_service.close()
                closure["service_close_returned"] = True
            except BaseException as error:
                errors.append("service: " + repr(error))
        if journal is not None:
            closing_journal, journal = journal, None
            closure["journal_close_attempted"] = True
            try:
                closing_journal.flush(); os.fsync(closing_journal.fileno())
            except BaseException as error:
                errors.append("journal flush/fsync: " + repr(error))
            try:
                closing_journal.close()
                closure["journal_closed"] = closing_journal.closed
            except BaseException as error:
                errors.append("journal close: " + repr(error))
        if errors:
            raise RuntimeError("compile-only cleanup unresolved: " + "; ".join(errors))

    try:
        monitor(signal.SIGALRM, None)
        service_module, client_module = adapter.load_selected_modules(hepta)
        construction_attempted = True
        service = service_module.HIAAgentService(evidence / "state", artifact_roots=(str(evidence),))
        closure["service_constructed"] = True
        if service.identities != m["installation"]:
            raise RuntimeError("installed HIA identity differs")
        journal = (evidence / "TOOL_CALLS.jsonl").open("xb")

        def observe(value):
            journal.write(adapter.canonical(value) + b"\n")
            journal.flush(); os.fsync(journal.fileno())

        def guarded(method, arguments):
            monitor(signal.SIGALRM, None)
            if method not in ALLOWED:
                raise RuntimeError("not a compile-only method: " + method)
            if methods.count(method) >= METHOD_CAPS[method]:
                raise RuntimeError("frozen method count exhausted: " + method)
            methods.append(method)
            result = service.call(method, arguments)
            monitor(signal.SIGALRM, None)
            return result

        class FileSession(client_module.Session):
            def artifact(self, content):
                text = content if isinstance(content, str) else client_module.json_bytes(content).decode()
                raw = text.encode()
                if len(raw) <= 65536:
                    return super().artifact(content)
                if len(raw) > 8388608:
                    raise ValueError("frozen path artifact byte budget exceeded")
                path = evidence / "imports" / (adapter.identity(raw)["sha256"] + ".utf8")
                adapter.write_bytes(path, raw)
                return self.client.result("hia_artifact", self.arguments(context=False,
                    artifact_profile=self.profiles["artifact"], source=dict(kind="path", path=str(path.resolve(strict=True)),
                    expected_sha256=adapter.identity(raw)["sha256"], max_bytes=len(raw))))["artifact"]

        client = client_module.ToolClient(guarded, validate=True, journal=observe)
        session = FileSession(client, prefix="integer-bellman-bulk-build01")
        adapter.write_bytes(evidence / "SOURCE.hepta", source.read_bytes())
        adapter.write_bytes(evidence / "FROZEN_FUTURE_WORKLOAD.json", workload_bytes)
        session.freeze(workload, budget=dict(max_candidates=1, max_total_wall_ms=120000, max_native_wall_ms=5000))
        candidate = session.import_program(source.read_text(), format="hia-asm.v1")
        adapter.save(evidence / "PARSED.json", candidate)
        checked = session.verify(candidate)
        adapter.save(evidence / "VERIFIED.json", checked)
        if not checked["checks"] or any(x["status"] != "proved" for x in checked["checks"]):
            raise RuntimeError("candidate core admission not proved")
        build = session.emit(candidate, receipts=[checked["verification_receipt"]])
        adapter.save(evidence / "EMITTED.json", build)
        encoding = session.encoding(candidate, build)
        adapter.save(evidence / "ENCODING.json", encoding)
        if not encoding["checks"] or any(x["status"] != "proved" for x in encoding["checks"]):
            raise RuntimeError("candidate encoding not proved")
        image = session.read(build["native_artifact"])
        if (image[:6] != b"\x7fELF\x02\x01" or len(image) < 64
                or struct.unpack_from("<HH", image, 16) != (3, 62)):
            raise RuntimeError("compiler did not return x86_64 little-endian ELF shared image")
        adapter.write_bytes(evidence / "integer_mass_bellman_bulk_v1.so", image)
        if methods.count("hia_emit") != 1 or methods.count("hia_verify") != 2:
            raise RuntimeError("actual compiler/verification count differs")
        adapter.pin(hepta)
        if identity(source) != m["candidate_source"]:
            raise RuntimeError("candidate source changed during compilation")
        for path, want in m["original_source_closure"].items():
            if identity(original / "bridge_source" / path) != want:
                raise RuntimeError("original helper changed during compilation: " + path)
        for item in inventory["files"]:
            selected = hepta.joinpath(*PurePosixPath(item["path"]).parts)
            if not stat.S_ISREG(selected.lstat().st_mode) or identity(selected) != dict(bytes=item["bytes"], sha256=item["sha256"]):
                raise RuntimeError("compiler source changed during compilation: " + item["path"])
        if dict(version=platform.python_version(), binary=identity(Path(sys.executable).resolve())) != m["python"]:
            raise RuntimeError("Python identity changed during compilation")
        for name, want in m["execution_tools"].items():
            selected = shutil.which(name)
            if selected is None or identity(Path(selected).resolve()) != want["binary"]:
                raise RuntimeError("execution tool changed during compilation: " + name)
        close_resources()
        if not closure["service_close_returned"] or not closure["journal_closed"]:
            raise RuntimeError("compile-only close not confirmed")
        adapter.save(evidence / "CLOSED.json", closure)
        monitor(signal.SIGALRM, None)
        result = dict(status="passed_compile_only", manifest_sha256=sys.argv[2], source=identity(source),
            new_image=adapter.identity(image), installation=m["installation"],
            parsed=candidate, verified=checked, emitted=build, encoding=encoding,
            methods=methods, compiler_emissions=2, CoreVM_calls=0, native_calls=0,
            hia_evaluate_calls=0, hia_adopt_calls=0, owner_constructed=False, closure=closure,
            elapsed_before_result_seconds=time.monotonic()-started,
            resource_observations=observations,
            process_cpu=resource.getrusage(resource.RUSAGE_SELF)[:2],
            reaped_child_cpu=resource.getrusage(resource.RUSAGE_CHILDREN)[:2],
            acceptance="outer exit0 AND complete RESULT and CLOSED AND no FAILURE; RESULT alone is insufficient",
            scope="Compiler/encoding artifact only. No reference/native/kernel/profile/Agentd qualification.")
        adapter.save(evidence / "RUN_RESULT.private.json", result)
        print(json.dumps(dict(status="passed_compile_only", image=result["new_image"], CoreVM_calls=0, native_calls=0)), flush=True)
        sys.stdout.flush(); sys.stderr.flush(); os.fsync(1); os.fsync(2)
        monitor(signal.SIGALRM, None)
        signal.setitimer(signal.ITIMER_REAL, 0)
        successful_custody_complete = True
        return 0
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        try:
            close_resources()
        except BaseException as cleanup:
            error.add_note("cleanup also failed: " + repr(cleanup))
        try:
            adapter.save(evidence / "RUN_FAILURE.private.json", dict(type=type(error).__name__, error=str(error),
                notes=getattr(error, "__notes__", []), methods=methods, construction_attempted=construction_attempted,
                closure=closure, elapsed_seconds=time.monotonic()-started, resource_observations=observations,
                CoreVM_calls=0, native_calls=0,
                compiler_emissions="reconcile original emit/encoding records; do not assume completed on error",
                recovery="no automatic retry; reconcile this original request"))
        except BaseException as secondary:
            error.add_note("failure retention also failed: " + repr(secondary))
        traceback.print_exc()
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if not successful_custody_complete:
            sys.stdout.flush(); sys.stderr.flush(); os.fsync(1); os.fsync(2)


if __name__ == "__main__":
    raise SystemExit(main())
