"""Core-v9 frozen 24-case owned full-buffer capture R0; fresh admission."""
from pathlib import Path, PurePosixPath
import hashlib
import importlib
import importlib.metadata
import inspect
import subprocess
import types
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
LIMITS = dict(cpu_seconds=600, cpu_hard_seconds=610, wall_trigger_seconds=620,
    address_space_bytes=2147483648, single_file_bytes=67108864,
    durable_output_trigger_bytes=134217728, temporary_output_trigger_bytes=134217728,
    minimum_durable_free_bytes=536870912, minimum_temporary_free_bytes=268435456,
    durable_free_abort_bytes=134217728, temporary_free_abort_bytes=67108864,
    monitor_interval_seconds=1)
ALLOWED = frozenset(("hia_describe", "hia_read", "hia_artifact", "hia_context",
                     "hia_candidate", "hia_verify", "hia_emit", "hia_evaluate", "hia_adopt"))
METHOD_CAPS = dict(hia_describe=2, hia_read=160, hia_artifact=12, hia_context=1,
                   hia_candidate=1, hia_verify=2, hia_emit=1, hia_evaluate=1, hia_adopt=1)
SERVICE_LIMITS = dict(max_candidates=1, max_total_wall_ms=600000,
                      max_native_wall_ms=5000, max_memory_bytes="536870912")
CASE_COUNT = 24
REFERENCE_STEP_LIMIT = 10000000
STATIC_STEP_BOUND = 1290000


class BudgetStop(RuntimeError):
    pass


def identity(value):
    raw = value if type(value) is bytes else Path(value).read_bytes()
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


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_bytes(path, data):
    if type(data) is not bytes:
        raise TypeError("immutable bytes required")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix="." + path.name + ".pending-", dir=path.parent)
    primary = None
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.link(temporary, path)
        syncdir(path.parent)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.unlink(temporary); syncdir(path.parent)
        except BaseException as cleanup:
            if primary is None:
                raise
            primary.add_note("publication cleanup also failed: " + repr(cleanup))


def save(path, value):
    write_bytes(path, canonical(value) + b"\n")


def bounded_git(hepta, arguments):
    def child_limit():
        resource.setrlimit(resource.RLIMIT_FSIZE, (16384, 16384))
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        child = subprocess.Popen(["git", "--no-optional-locks", "-c", "core.fsmonitor=false",
            "-C", str(hepta), *arguments], stdout=out, stderr=err, preexec_fn=child_limit)
        try:
            code = child.wait(timeout=10)
        except BaseException as error:
            try:
                child.kill()
            except ProcessLookupError:
                pass
            except BaseException as cleanup:
                error.add_note("git kill failed: " + repr(cleanup))
            try:
                child.wait(timeout=2)
            except BaseException as cleanup:
                error.add_note("git reap unresolved: " + repr(cleanup))
            raise
        out.seek(0); err.seek(0)
        stdout, stderr = out.read(16385), err.read(16385)
    if code != 0 or len(stdout) > 16384 or stderr:
        raise RuntimeError("bounded read-only git check failed: " + str(code))
    return stdout.decode("utf-8")


def pin(hepta):
    if (bounded_git(hepta, ["rev-parse", "HEAD"]).strip()
            != "4959d90065628ef211531e7272e74d4f980d11b3"
            or bounded_git(hepta, ["status", "--porcelain", "--untracked-files=no"])):
        raise RuntimeError("unchanged exact Hepta compiler pin required")


def load_selected_modules(hepta):
    hepta = Path(hepta).resolve(strict=True)
    pin(hepta)
    for name, module in tuple(sys.modules.items()):
        if name == "hepta" or name.startswith("hepta."):
            filename = getattr(module, "__file__", None)
            if filename and not Path(filename).resolve().is_relative_to(hepta / "hepta"):
                raise RuntimeError("another Hepta source is already loaded")
    sys.path.insert(0, str(hepta))
    service = importlib.import_module("hepta.hia_agent_service")
    if Path(inspect.getfile(service)).resolve() != hepta / "hepta/hia_agent_service.py":
        raise RuntimeError("service source path differs")
    alias = "_pred_count_frame_hia_tools_" + hashlib.sha256(str(hepta).encode()).hexdigest()[:16]
    if alias in sys.modules:
        raise RuntimeError("fresh isolated client namespace required")
    package = types.ModuleType(alias)
    package.__package__ = alias
    package.__path__ = [str(hepta / "tools")]
    sys.modules[alias] = package
    client = importlib.import_module(alias + ".hia_agent_native_qualification")
    selected = Path(inspect.getfile(client)).resolve()
    if (selected != hepta / "tools/hia_agent_native_qualification.py"
            or identity(selected)["sha256"]
            != "6c3cc066fec04a9a70963c0c974c14a81af73a5dc3a21ae295cfd9dbaab05dbd"):
        raise RuntimeError("client source differs")
    return service, client


def check_numeric_panel(workload, panel, frames, m):
    if (panel.get("case_count") != CASE_COUNT or panel.get("positive_cases") != 8
            or panel.get("negative_cases") != 16 or panel.get("initial_commit_marker") != 1
            or panel.get("capsule_sha256") != m["independent_oracle_capsule"]["sha256"]
            or identity(frames) != panel["expected_output_frames"]
            or panel["workload"] != identity((ROOT / "NUMERIC_WORKLOAD.json").read_bytes())):
        raise RuntimeError("frozen numerical panel identity differs")
    if (set(workload) != {"schema", "foreign_buffer_exports", "cases", "warmup_iterations", "repetitions"}
            or workload["schema"] != "hepta.hia.agent.workload.v2"
            or workload["foreign_buffer_exports"] != [dict(function="pred_count_step_v1", max_buffer_bytes=66688)]
            or type(workload["warmup_iterations"]) is not int or workload["warmup_iterations"] != 0
            or type(workload["repetitions"]) is not int or workload["repetitions"] != 1
            or len(workload["cases"]) != CASE_COUNT or len(panel["cases"]) != CASE_COUNT):
        raise RuntimeError("numerical workload shape differs")
    expected_offset = 0
    total = 0
    for i, (case, row) in enumerate(zip(workload["cases"], panel["cases"])):
        if (case["function"] != "pred_count_step_v1" or len(case["arguments"]) != 3
                or row["index"] != i or row["id"] != m["case_ids"][i]
                or row["return_code"] != m["expected_return_codes"][i]
                or row["kind"] != ("positive_independent_oracle" if i < 8 else "negative_prewrite")):
            raise RuntimeError("case order or frozen return identity differs")
        initial = []
        for argument, descriptor in enumerate(case["arguments"]):
            if set(descriptor) != {"bytes_hex"} or type(descriptor["bytes_hex"]) is not str:
                raise RuntimeError("exact byte descriptors required")
            raw = bytes.fromhex(descriptor["bytes_hex"])
            if (raw.hex() != descriptor["bytes_hex"] or len(raw) > 66688
                    or identity(raw) != row["initial_arguments"][argument]):
                raise RuntimeError("initial bytes differ")
            initial.append(raw)
            total += len(raw)
        if len(initial[2]) < 12 or struct.unpack_from("<I", initial[2], 8)[0] != 1:
            raise RuntimeError("old output marker must be exactly one")
        if row["expected_output_offset"] != expected_offset:
            raise RuntimeError("expected output archive offset differs")
        end = expected_offset + row["expected_output"]["bytes"]
        expected = frames[expected_offset:end]
        if identity(expected) != row["expected_output"]:
            raise RuntimeError("frozen independent output frame differs")
        if i >= 8 and expected != initial[2]:
            raise RuntimeError("rejection must preserve all original output bytes")
        buffers = [dict(argument=j, kind=kind, byte_length=len(raw), sha256=identity(raw)["sha256"])
                   for j, (kind, raw) in enumerate(zip(("readbuf", "readbuf", "mutbuf"),
                                                      (initial[0], initial[1], expected)))]
        if (row["expected_buffers"] != buffers or case["expected"] !=
                dict(status="returned", values=[row["return_code"]], buffers=buffers)):
            raise RuntimeError("full expected buffer digests differ")
        expected_offset = end
    if expected_offset != len(frames) or total != panel["aggregate_external_snapshot_bytes"]:
        raise RuntimeError("panel trailing bytes or snapshot size differs")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def exact_int(value, expected):
    return type(value) is int and value == expected


def observed_counts(measurement):
    """Only report retained observations; absence of a receipt is never a zero call."""
    if measurement is None:
        return dict(reference_cases=None, native_calls=None,
                    scope="No retained complete measurement; reconcile original request.")
    references = measurement.get("reference_runs", {})
    natives = measurement.get("native_runs", {})
    return dict(reference_cases={key: len(value.get("report", {}).get("observations", []))
                                  if isinstance(value.get("report"), dict) else None
                                  for key, value in references.items()},
                native_calls={key: value.get("normal", {}).get("report", {}).get("measured_calls")
                              if isinstance(value.get("normal"), dict)
                              and isinstance(value["normal"].get("report"), dict) else None
                              for key, value in natives.items()},
                scope="Original retained per-role reports; missing/incomplete roles are unknown.")



def validate_evaluation(evaluation, receipt, measurements, costs, context, workload_ref,
                        candidate, build, receipts, workload, panel, installation, image):
    artifact = build["native_artifact"]
    require(artifact["sha256"] == image["sha256"], "artifact differs from frozen ELF")
    for value in (evaluation, receipt):
        require(value.get("outcome") == "unchanged" and value.get("report_complete") is True
                and value.get("planned_workload_complete") is True
                and value.get("termination_confirmed") is True and value.get("adopted") is False,
                "original evaluation did not complete all frozen cases")
        require(value.get("baseline_artifact") == artifact
                and value.get("candidate_artifact") == artifact, "evaluation image subject differs")
    require(receipt.get("context") == context and receipt.get("installation") == installation
            and receipt.get("build_receipt") == build["build_receipt"]
            and receipt.get("verification_receipts") == receipts
            and receipt.get("baseline_core_sha256") == candidate["sha256"]
            and receipt.get("candidate_core_sha256") == candidate["sha256"],
            "evaluation receipt context, Core or original proof binding differs")
    require(measurements.get("context") == context and measurements.get("workload") == workload_ref
            and measurements.get("baseline_artifact") == artifact
            and measurements.get("candidate_artifact") == artifact
            and measurements.get("outcome") == "unchanged"
            and measurements.get("planned_workload_complete") is True
            and exact_int(measurements.get("planned_cases"), CASE_COUNT), "measurement identity differs")
    require(costs.get("context") == context and costs.get("external_costs_complete") is False
            and costs.get("full_search_cost_complete") is False,
            "cost scope differs; caller costs must not become certified")
    require(set(measurements["reference_runs"]) == {"baseline", "candidate"}
            and set(measurements["native_runs"]) == {"baseline", "candidate"},
            "exactly two reference and two native roles required")
    require(len(measurements["observations"]) == CASE_COUNT, "case observation count differs")
    steps, summaries = {}, []
    for role in ("baseline", "candidate"):
        ref = measurements["reference_runs"][role]
        native = measurements["native_runs"][role]
        require(native.get("traps") == [], "frozen status-code cases must not trap")
        normal = native.get("normal")
        for run in (ref, normal):
            require(type(run) is dict and run.get("status") == "returned"
                    and run.get("started") is True and run.get("termination_confirmed") is True
                    and exact_int(run.get("returncode"), 0), "child did not return and terminate")
        rr, nr = ref["report"], normal["report"]
        for report in (rr, nr):
            require(report.get("complete") is True and exact_int(report.get("planned_cases"), CASE_COUNT)
                    and exact_int(report.get("completed_cases"), CASE_COUNT)
                    and exact_int(report.get("warmup"), 0)
                    and exact_int(report.get("repetitions"), 1)
                    and len(report.get("observations", [])) == CASE_COUNT,
                    "child case, warmup or repetition count differs")
        require(rr.get("native_code_executed") is False and rr.get("artifact_sha256") == candidate["sha256"],
                "reference artifact or execution mode differs")
        require(nr.get("artifact_sha256") == image["sha256"] and exact_int(nr.get("measured_calls"), CASE_COUNT),
                "native image or actual call count differs")
        role_steps = []
        snapshots = normal.get("buffer_snapshots")
        require(type(snapshots) is list and len(snapshots) == CASE_COUNT, "original post-exit snapshots missing")
        for index, (rrow, nrow, case) in enumerate(zip(rr["observations"], nr["observations"], workload["cases"])):
            for row in (rrow, nrow):
                require(row.get("status") == "returned" and row.get("values") == [panel["cases"][index]["return_code"]]
                        and type(row["values"][0]) is int, "status-code result differs")
                require(type(row.get("buffers")) is list and len(row["buffers"]) == 3,
                        "complete external byte observations missing")
            require(nrow.get("mismatch") is False and nrow["buffers"] == rrow["buffers"],
                    "Core/native full snapshot digests differ")
            require(snapshots[index] == dict(case=index, buffers=nrow["buffers"]),
                    "reported native bytes differ from original post-exit snapshots")
            ledger = rrow["ledger"]
            require(ledger.get("external_buffers") == dict(
                profile="hepta.hia.agent.borrowed-byte-snapshots.v1",
                byte_length=sum(len(bytes.fromhex(x["bytes_hex"])) for x in case["arguments"]),
                distinct_roots=3, included_in_core_heap_ledger=False),
                "original reference external-root accounting differs")
            tick = ledger.get("steps")
            require(type(tick) is int and 0 < tick <= REFERENCE_STEP_LIMIT and tick <= STATIC_STEP_BOUND
                    and ledger.get("status") == "returned"
                    and ledger.get("program_sha256") == candidate["sha256"],
                    "original reference budget or Core ledger differs")
            if index < 8:
                require(tick == panel["cases"][index]["source_derived_success_steps"],
                        "positive case differs from exact source-derived tick prediction")
            require(all(ledger["resources"].get(key) == 0 for key in
                    ("live_bytes", "live_owners", "live_local_loans", "live_chains", "live_chain_nodes")),
                    "reference retains live resources")
            role_steps.append(tick)
            for argument, (item, initial, kind) in enumerate(zip(nrow["buffers"], case["arguments"],
                                                               ("readbuf", "readbuf", "mutbuf"))):
                data = bytes.fromhex(initial["bytes_hex"])
                require(type(item.get("argument")) is int and item["argument"] == argument
                        and item.get("kind") == kind and exact_int(item.get("byte_length"), len(data)),
                        "external extent or role differs")
                require(item == panel["cases"][index]["expected_buffers"][argument],
                        "actual complete-buffer digest differs from independent oracle or original bytes")
                if kind == "readbuf" or index >= 8:
                    require(item.get("sha256") == hashlib.sha256(data).hexdigest(),
                            "readonly or rejected output bytes changed")
            observed = measurements["observations"][index]
            require(observed.get("index") == index and observed.get("function") == case["function"]
                    and observed.get("arguments") == case["arguments"]
                    and observed.get(role + "_vm") == rrow and observed.get(role + "_native") == nrow,
                    "combined observation differs from original child report")
        steps[role] = role_steps
        summaries.append(dict(role=role,reference_completed_cases=CASE_COUNT,native_measured_calls=CASE_COUNT,
                              reference_wall_ns=ref["wall_ns"],native_wall_ns=normal["wall_ns"]))
    require(steps["baseline"] == steps["candidate"], "same Core has differing deterministic tick observations")
    return dict(reference_cases=2*CASE_COUNT,reference_processes=2,
                native_calls=2*CASE_COUNT,native_processes=2,
                reference_steps=steps,roles=summaries,
                return_codes=[row["return_code"] for row in panel["cases"]],
                all_three_external_buffer_digests_agree=True,
                positive_output_digests_match_independent_oracle=True,
                rejected_all_buffers_unchanged=True,
                rejected_preexisting_marker_one_preserved=True,
                decoded_native_frame_capture=False,slot_owner=False,adopted=False,
                full_domain_equivalence=False,
                scope="Eight positive independent expected frame digests and sixteen frozen pre-write refusals only; no complete returned frame bytes or business owner is acquired.")


def check_claim(result, claim, candidate, context, installation):
    checks = result.get("checks")
    if (type(checks) is not list or len(checks) != 1
            or checks[0].get("claim") != claim or checks[0].get("status") != "proved"
            or result.get("candidate") != candidate or result.get("adopted") is not False):
        raise RuntimeError("exact original proof claim differs: " + claim)
    row = checks[0]
    if (row["subject"].get("context") != context
            or row["subject"].get("candidate") != candidate
            or row["subject"].get("candidate_core_sha256") != candidate["sha256"]
            or row["checker"].get("installation") != installation
            or row.get("execution_authority_granted") is not False
            or row.get("global_safety_proved") is not False):
        raise RuntimeError("original proof binding or scope differs")



def verify_python_dependencies(manifest):
    path = ROOT / "PYTHON_DEPENDENCY_INVENTORY.private.json"
    if identity(path) != manifest["python_dependencies"]["inventory"]:
        raise RuntimeError("Python dependency inventory identity differs")
    inventory = json.loads(path.read_bytes())
    if inventory["python"] != manifest["python"]:
        raise RuntimeError("Python dependency runtime differs")
    for observed in inventory["distributions"]:
        distribution = importlib.metadata.distribution(observed["name"])
        metadata = distribution.read_text("METADATA") or distribution.read_text("PKG-INFO") or ""
        if (distribution.version != observed["version"]
                or list(distribution.requires or []) != observed["requires"]
                or hashlib.sha256(metadata.encode()).hexdigest() != observed["metadata_sha256"]):
            raise RuntimeError("Python distribution metadata changed: " + observed["name"])
    for row in inventory["files"]:
        selected = Path(row["path"])
        if row["present"]:
            if not selected.is_file() or identity(selected) != dict(bytes=row["bytes"], sha256=row["sha256"]):
                raise RuntimeError("Python dependency changed: " + row["path"])
        elif selected.exists():
            raise RuntimeError("previously absent Python dependency appeared: " + row["path"])
    return dict(distributions=inventory["distributions"], files=len(inventory["files"]),
                inventory=manifest["python_dependencies"]["inventory"],
                scope=inventory["scope"])


def verify_storage(manifest, evidence, temporary):
    selected = manifest["storage"]
    if (temporary.parent != Path("/tmp") or temporary.parent.is_symlink()
            or hashlib.sha256(str(temporary).encode()).hexdigest() != selected["temporary_path_sha256"]):
        raise RuntimeError("frozen tmpfs path differs")
    matches = []
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        left, right = line.split(" - ", 1)
        fields = left.split()
        if fields[4] == "/tmp":
            matches.append(dict(device=fields[2], filesystem=right.split()[0]))
    observed = dict(mount=matches, st_dev=temporary.parent.stat().st_dev)
    if observed != selected["temporary_parent_identity"] or matches != [dict(device=selected["temporary_device"], filesystem="tmpfs")]:
        raise RuntimeError("frozen tmpfs filesystem differs")
    if evidence.parent.stat().st_dev == temporary.parent.stat().st_dev:
        raise RuntimeError("durable evidence must not share the volatile filesystem")
    for item in manifest["archive_runtime_sources"]:
        path = Path(item["path"])
        if not stat.S_ISREG(path.lstat().st_mode) or identity(path) != dict(bytes=item["bytes"], sha256=item["sha256"]):
            raise RuntimeError("archive runtime source differs")
    return observed


def archive_capture(capture, evidence, filename, *, successful_close):
    # This copies already-closed original bytes. It neither opens a HIA owner
    # nor upgrades tmpfs into a crash-persistent journal.
    import io
    import zipfile
    members = {}
    snapshots = {}
    total = 0
    for path in sorted(capture.rglob("*")):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise RuntimeError("capture has a nonregular or aliased file")
        name = path.relative_to(capture).as_posix()
        if len(members) >= 512 or total + info.st_size > 96 * 1024 * 1024:
            raise RuntimeError("closed capture exceeds frozen custody bound")
        raw = path.read_bytes()
        after = path.lstat()
        stamp = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
        if stamp != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise RuntimeError("capture changed while reading")
        total += len(raw)
        members["capture/" + name] = raw
        snapshots[name] = dict(identity=identity(raw), stamp=stamp)
    # The live tool journal remains on the durable filesystem throughout.
    for name in ("RUN_INTENT.json", "TOOL_CALLS.jsonl", "EVALUATION_INTENT.private.json", "OWNED_CALLS.private.jsonl"):
        path = evidence / name
        if path.exists():
            raw = path.read_bytes()
            if total + len(raw) > 96 * 1024 * 1024:
                raise RuntimeError("closed capture plus durable journal exceeds bound")
            members["durable/" + name] = raw
            total += len(raw)
    index = dict(schema="hepta.pred-count.closed-capture.v1",
        successful_service_close=successful_close,
        temporary_state_restart_qualification=False,
        files=[dict(path=name, **identity(raw)) for name, raw in sorted(members.items())])
    members["CAPTURE_MANIFEST.json"] = canonical(index) + b"\n"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
        for name, raw in sorted(members.items()):
            bundle.writestr(name, raw)
    raw = buffer.getvalue()
    if len(raw) > 64 * 1024 * 1024:
        raise RuntimeError("closed archive exceeds file limit")
    write_bytes(evidence / filename, raw)
    retained = (evidence / filename).read_bytes()
    if retained != raw:
        raise RuntimeError("durable closed archive differs")
    with zipfile.ZipFile(io.BytesIO(retained), "r") as bundle:
        if bundle.testzip() is not None or set(bundle.namelist()) != set(members):
            raise RuntimeError("durable closed archive CRC/member mismatch")
        for name, expected in members.items():
            if bundle.read(name) != expected:
                raise RuntimeError("durable closed archive member differs")
    final_names = set()
    for path in capture.rglob("*"):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        name = path.relative_to(capture).as_posix()
        final_names.add(name)
        previous = snapshots.get(name)
        if (previous is None or not stat.S_ISREG(info.st_mode)
                or (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns) != previous["stamp"]
                or identity(path) != previous["identity"]):
            raise RuntimeError("closed capture changed before acceptance")
    if final_names != set(snapshots):
        raise RuntimeError("closed capture namespace changed")
    return dict(file=filename, **identity(retained), members=len(members),
        hashed_members=len(index["files"]), all_member_bytes_read_back=True,
        successful_service_close=successful_close, temporary_state_restart_qualification=False)

def main():
    started = time.monotonic()
    if len(sys.argv) != 4 or sys.argv[1] != "--execute":
        raise SystemExit("reviewed --execute MANIFEST_SHA256 EVIDENCE_PATH required")
    manifest_path = ROOT / "COUNT_FRAME_MANIFEST.private.json"
    if identity(manifest_path)["sha256"] != sys.argv[2]:
        raise SystemExit("reviewed manifest differs")
    m = json.loads(manifest_path.read_bytes())
    evidence = Path(sys.argv[3]).resolve()
    temporary = Path(m["storage"]["temporary_path"])
    original = Path(m["read_only_original_preparation"]).resolve(strict=True)
    prior = Path(m["read_only_prior_build_evidence"]).resolve(strict=True)
    for name, expected in m["prior_build_files"].items():
        if identity(prior / name) != expected:
            raise SystemExit("retained prior build evidence changed: " + name)
    if hashlib.sha256(str(evidence).encode()).hexdigest() != m["evidence_location_sha256"]:
        raise SystemExit("reviewed evidence path differs")
    if m["runner"] != identity(Path(__file__)) or m["limits"] != LIMITS:
        raise SystemExit("runner or budget differs")
    if m["allowed_methods"] != sorted(ALLOWED) or m["method_caps"] != METHOD_CAPS:
        raise SystemExit("numeric method boundary differs")
    if (m["service_context_budget"] != SERVICE_LIMITS or m["planned_case_count"] != CASE_COUNT
            or m["reference_steps_per_case"] != REFERENCE_STEP_LIMIT
            or m["source_derived_step_bound"] != STATIC_STEP_BOUND):
        raise SystemExit("frozen numerical context/count/step limits differ")
    if evidence.exists() or temporary.exists():
        raise SystemExit("prior attempt exists; reconcile it, never replay")
    storage_observation = verify_storage(m, evidence, temporary)
    cache_prefix = ROOT / "pycache_never_written"
    if not sys.dont_write_bytecode or sys.pycache_prefix != str(cache_prefix) or cache_prefix.exists():
        raise SystemExit("fresh cache-free Python source lookup required")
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
            or free_bytes(temporary.parent) < LIMITS["minimum_temporary_free_bytes"]):
        raise SystemExit("insufficient space before any HIA construction")
    allowed = os.sched_getaffinity(0)
    if not allowed:
        raise SystemExit("no allowed CPU")
    os.sched_setaffinity(0, {min(allowed)})
    resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_seconds"], LIMITS["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["single_file_bytes"],) * 2)
    source = ROOT / "count_step_v1.hia"
    if identity(source) != m["candidate_source"]:
        raise SystemExit("candidate source differs")
    for path, want in m["frozen_files"].items():
        if identity(ROOT / path) != want:
            raise SystemExit("frozen numeric dependency differs: " + path)
    inventory_path = ROOT / "COMPILER_SOURCE_INVENTORY.json"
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
    dependency_observation = verify_python_dependencies(m)
    workload_bytes = (ROOT / "NUMERIC_WORKLOAD.json").read_bytes()
    workload = json.loads(workload_bytes)
    panel = json.loads((ROOT / "NUMERIC_PANEL.json").read_bytes())
    expected_frames = (ROOT / "EXPECTED_OUTPUT_FRAMES.bin").read_bytes()
    check_numeric_panel(workload, panel, expected_frames, m)
    os.environ["GIT_NO_LAZY_FETCH"] = "1"
    os.environ["GIT_OPTIONAL_LOCKS"] = "0"
    os.environ["GIT_TERMINAL_PROMPT"] = "0"
    pin(hepta)
    evidence.mkdir(mode=0o700, exist_ok=False)
    temporary.mkdir(mode=0o700, exist_ok=False)
    if temporary.stat().st_uid != os.geteuid() or stat.S_IMODE(temporary.stat().st_mode) != 0o700:
        raise RuntimeError("temporary directory owner or mode differs")
    capture = temporary / "capture"
    capture.mkdir(mode=0o700, exist_ok=False)
    os.environ["TMPDIR"] = str(temporary)
    tempfile.tempdir = str(temporary)
    observations = dict(max_durable_bytes=0, max_temporary_bytes=0,
        lowest_durable_free=free_bytes(evidence), lowest_temporary_free=free_bytes(temporary.parent))

    def monitor(signum, _frame):
        durable, temps = size_bytes(evidence), size_bytes(temporary)
        df, tf = free_bytes(evidence), free_bytes(temporary.parent)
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
    save(evidence / "RUN_INTENT.json", dict(manifest_sha256=sys.argv[2],
        source=identity(source), pid=os.getpid(), limits=LIMITS,
        planned_compiler_emissions=2, maximum_CoreVM_calls=2*CASE_COUNT, maximum_native_calls=3*CASE_COUNT,
        maximum_reference_processes=2, maximum_native_processes=2+CASE_COUNT,
        maximum_admission_native_calls=2*CASE_COUNT, maximum_owned_calls=CASE_COUNT,
        maximum_adoptions=1, maximum_code_owners=1, maximum_acquisitions=1, automatic_retry=False,
        workload=identity(workload_bytes), panel=identity(ROOT / "NUMERIC_PANEL.json")))
    signal.setitimer(signal.ITIMER_REAL, 1, 1)
    service = journal = owner_journal = None
    capture_owner = None
    owner_cleanup_started = False
    owner_custody = full_frames = None
    construction_attempted = False
    measurement = None
    evaluation = None
    methods = []
    closure = dict(service_constructed=False, service_close_attempted=False,
                   service_close_returned=False, journal_close_attempted=False,
                   journal_closed=False, owner_constructed=False,
                   owner_close_attempted=False, owner_close_returned=False,
                   owned_journal_close_attempted=False, owned_journal_closed=False)
    successful_custody_complete = False
    closed_capture = None

    def close_resources():
        nonlocal service, journal, owner_journal, owner_cleanup_started, owner_custody
        errors = []
        if capture_owner is not None and not owner_cleanup_started:
            owner_cleanup_started = True
            closure["owner_constructed"] = capture_owner.owner_returned
            closure["owner_close_attempted"] = capture_owner.owner_attempted
            try:
                owner_custody = capture_owner.close()
                closure["owner_close_returned"] = True
            except BaseException as error:
                errors.append("original owner: " + repr(error))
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
        if owner_journal is not None:
            closing_journal, owner_journal = owner_journal, None
            closure["owned_journal_close_attempted"] = True
            try:
                closing_journal.flush(); os.fsync(closing_journal.fileno())
            except BaseException as error:
                errors.append("owned journal flush/fsync: " + repr(error))
            try:
                closing_journal.close()
                closure["owned_journal_closed"] = closing_journal.closed
            except BaseException as error:
                errors.append("owned journal close: " + repr(error))
        if errors:
            raise RuntimeError("frame cleanup unresolved: " + "; ".join(errors))

    try:
        monitor(signal.SIGALRM, None)
        # Local helper is hash-frozen before import and imports only stdlib.
        import importlib.util
        helper_path = ROOT / "owned_count_capture.py"
        spec = importlib.util.spec_from_file_location("_pred_count_frozen_capture_r0", helper_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("frozen owner helper loader missing")
        if spec.name in sys.modules:
            raise RuntimeError("fresh owner helper namespace required")
        helper = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = helper
        spec.loader.exec_module(helper)
        if Path(inspect.getfile(helper.FrozenCountCapture)).resolve() != helper_path:
            raise RuntimeError("owner helper module path differs")
        service_module, client_module = load_selected_modules(hepta)
        construction_attempted = True
        service = service_module.HIAAgentService(capture / "state", artifact_roots=(str(capture),))
        closure["service_constructed"] = True
        if service.identities != m["installation"]:
            raise RuntimeError("installed HIA identity differs")
        journal = (evidence / "TOOL_CALLS.jsonl").open("xb")
        owner_journal = (evidence / "OWNED_CALLS.private.jsonl").open("xb")

        def owned_event(phase, value):
            owner_journal.write(canonical(dict(phase=phase, value=value)) + b"\n")
            owner_journal.flush(); os.fsync(owner_journal.fileno())

        def observe(value):
            journal.write(canonical(value) + b"\n")
            journal.flush(); os.fsync(journal.fileno())

        def guarded(method, arguments):
            monitor(signal.SIGALRM, None)
            if method not in ALLOWED:
                raise RuntimeError("not a numerical-evaluation method: " + method)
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
                path = capture / "imports" / (identity(raw)["sha256"] + ".utf8")
                write_bytes(path, raw)
                return self.client.result("hia_artifact", self.arguments(context=False,
                    artifact_profile=self.profiles["artifact"], source=dict(kind="path", path=str(path.resolve(strict=True)),
                    expected_sha256=identity(raw)["sha256"], max_bytes=len(raw))))["artifact"]

        client = client_module.ToolClient(guarded, validate=True, journal=observe)
        session = FileSession(client, prefix="pred-count-v9-frame-r0")
        write_bytes(capture / "SOURCE.hia", source.read_bytes())
        write_bytes(capture / "NUMERIC_WORKLOAD.json", workload_bytes)
        write_bytes(capture / "NUMERIC_PANEL.json", (ROOT / "NUMERIC_PANEL.json").read_bytes())
        write_bytes(capture / "EXPECTED_OUTPUT_FRAMES.bin", expected_frames)
        context_started_before_freeze = time.monotonic()
        context_result = session.freeze(workload, budget=SERVICE_LIMITS)
        save(capture / "CONTEXT_CREATED.private.json", context_result)
        context_bytes = session.read(context_result["manifest"])
        write_bytes(capture / "CONTEXT_MANIFEST.private.json", context_bytes)
        context_document = json.loads(context_bytes)
        if context_document["workload"]["sha256"] != identity(client_module.json_bytes(workload))["sha256"]:
            raise RuntimeError("actual context workload differs")
        if (any(context_document["budget"].get(k) != v for k, v in SERVICE_LIMITS.items())
                or context_document["budget"].get("max_model_tokens") != 0
                or context_document.get("foreign_buffer_exports") != [["pred_count_step_v1", 66688]]
                or context_document.get("context_is_execution_authority") is not False):
            raise RuntimeError("actual context budget, export or authority differs")
        candidate = session.import_program(source.read_text(), format="hia-asm.v1")
        save(capture / "PARSED.json", candidate)
        core_bytes = session.read(candidate)
        core = json.loads(core_bytes)
        if (core.get("schema") != "hepta.hia.program.v9"
                or core.get("module") != "pred_observation_counts_v1"
                or sorted(x["name"] for x in core["functions"]) != m["function_inventory"]):
            raise RuntimeError("official parsed Core identity differs")
        write_bytes(capture / "CANONICAL_CORE.json", core_bytes)
        if identity(core_bytes) != m["expected_canonical_core"]:
            raise RuntimeError("new canonical Core differs from prior official build")
        checked = session.verify(candidate)
        save(capture / "VERIFIED.json", checked)
        check_claim(checked, "core_admission", candidate, session.context, m["installation"])
        write_bytes(capture / "CORE_VERIFICATION_RECEIPT.private.json", session.read(checked["verification_receipt"]))
        build = session.emit(candidate, receipts=[checked["verification_receipt"]])
        save(capture / "EMITTED.json", build)
        if build.get("candidate") != candidate or build.get("adopted") is not False or build.get("native_execution_observed") is not False:
            raise RuntimeError("emit unexpectedly executed/adopted or changed its subject")
        write_bytes(capture / "BUILD_RECEIPT.private.json", session.read(build["build_receipt"]))
        encoding = session.encoding(candidate, build)
        save(capture / "ENCODING.json", encoding)
        check_claim(encoding, "encoding_check", candidate, session.context, m["installation"])
        subject = encoding["checks"][0]["subject"]
        if subject.get("native_artifact") != build["native_artifact"] or subject.get("build_receipt") != build["build_receipt"]:
            raise RuntimeError("encoding proof image/build differs")
        write_bytes(capture / "ENCODING_RECEIPT.private.json", session.read(encoding["verification_receipt"]))
        image = session.read(build["native_artifact"])
        if (image[:6] != b"\x7fELF\x02\x01" or len(image) < 64
                or struct.unpack_from("<HH", image, 16) != (3, 62)):
            raise RuntimeError("compiler did not return x86_64 little-endian ELF shared image")
        write_bytes(capture / "pred_count_step_v1.so", image)
        if identity(image) != m["expected_image"]:
            raise RuntimeError("new emission differs from frozen official build")
        if methods.count("hia_emit") != 1 or methods.count("hia_verify") != 2:
            raise RuntimeError("actual compiler/verification count differs")
        receipts = [checked["verification_receipt"], encoding["verification_receipt"]]
        save(evidence / "EVALUATION_INTENT.private.json", dict(context=session.context,
            candidate=candidate, build=build, verification_receipts=receipts,
            workload=context_document["workload"], panel_sha256=m["panel"]["sha256"],
            maximum_CoreVM_calls=2*CASE_COUNT, maximum_native_calls=2*CASE_COUNT,
            automatic_retry=False, adoption=False, owner=False))
        evaluation = session.evaluate(build, build, receipts=receipts)
        save(capture / "EVALUATION.private.json", evaluation)
        retained = {}
        for name in ("evaluation_receipt", "measurements", "full_cost_ledger"):
            data = session.read(evaluation[name])
            write_bytes(capture / (name + ".private.json"), data)
            retained[name] = json.loads(data)
        evaluated_receipt, measurement, cost_ledger = (retained[name] for name in
            ("evaluation_receipt", "measurements", "full_cost_ledger"))
        numerical = validate_evaluation(evaluation, evaluated_receipt, measurement, cost_ledger,
            session.context, context_document["workload"], candidate, build, receipts,
            workload, panel, m["installation"], m["expected_image"])
        save(capture / "NUMERICAL_CHECKS.json", numerical)
        if methods.count("hia_evaluate") != 1:
            raise RuntimeError("actual evaluation count differs")
        capture_owner = helper.FrozenCountCapture(service=service, session=session,
            capture=capture, manifest_sha256=sys.argv[2], source=m["candidate_source"],
            image=m["expected_image"], panel_identity=m["panel"], workload_identity=m["workload"],
            workload=workload, panel=panel, expected_frames=expected_frames,
            context_deadline=context_started_before_freeze + SERVICE_LIMITS["max_total_wall_ms"] / 1000,
            native_call_ms=SERVICE_LIMITS["max_native_wall_ms"],
            save=save, write_bytes=write_bytes, identity=identity, require=require,
            monitor=lambda: monitor(signal.SIGALRM, None), durable_event=owned_event)
        capture_owner.start(candidate=candidate, build=build, evaluation=evaluation, receipts=receipts)
        full_frames = capture_owner.run()
        if methods.count("hia_adopt") != 1 or full_frames.get("owned_calls_with_confirmed_return") != CASE_COUNT:
            raise RuntimeError("original adoption or owned actual-call count differs")
        pin(hepta)
        if identity(source) != m["candidate_source"]:
            raise RuntimeError("candidate source changed during compilation")
        for path, want in m["frozen_files"].items():
            if identity(ROOT / path) != want:
                raise RuntimeError("frozen numeric dependency changed: " + path)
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
        if verify_python_dependencies(m) != dependency_observation or cache_prefix.exists():
            raise RuntimeError("runtime dependencies or cache-free source lookup changed")
        if verify_storage(m, evidence, temporary) != storage_observation:
            raise RuntimeError("storage or archive runtime changed")
        for name, expected in m["prior_build_files"].items():
            if identity(prior / name) != expected:
                raise RuntimeError("retained prior build evidence changed: " + name)
        close_resources()
        if (not closure["service_close_returned"] or not closure["journal_closed"]
                or not closure["owner_constructed"] or not closure["owner_close_returned"]
                or not closure["owned_journal_closed"] or owner_custody is None
                or owner_custody.get("retained_buffers_reread_after_close") != 3 * CASE_COUNT
                or owner_custody["read_only_observation"].get("completed_invocations") != CASE_COUNT):
            raise RuntimeError("original owner, service or journal close not confirmed")
        save(capture / "CLOSED.json", closure)
        monitor(signal.SIGALRM, None)
        closed_capture = archive_capture(capture, evidence, "CLOSED_CAPTURE.zip", successful_close=True)
        save(evidence / "CLOSED.json", closure)
        monitor(signal.SIGALRM, None)
        result = dict(status="passed_frozen_count_owned_full_frames", manifest_sha256=sys.argv[2], source=identity(source),
            new_image=identity(image), canonical_core=identity(core_bytes),
            closed_capture=closed_capture, storage_observation=storage_observation,
            temporary_state_restart_qualified=False,
            python_dependency_observation=dependency_observation, cache_free_source_lookup=True,
            source_git_blob=m["candidate_source_git_blob"], context=context_result,
            numerical_workload_executed=True, installation=m["installation"],
            numerical=numerical, evaluation=evaluation, independent_oracle_capsule=m["independent_oracle_capsule"],
            parsed=candidate, verified=checked, emitted=build, encoding=encoding,
            methods=methods, compiler_emissions=2, CoreVM_calls=numerical["reference_cases"],
            CoreVM_processes=numerical["reference_processes"],
            admission_native_calls=numerical["native_calls"], admission_native_processes=numerical["native_processes"],
            owned_native_calls=full_frames["total_owned_native_calls"], owned_native_processes=CASE_COUNT,
            native_calls=numerical["native_calls"] + full_frames["total_owned_native_calls"],
            native_processes=numerical["native_processes"] + CASE_COUNT,
            full_frames=full_frames, original_owner_custody=owner_custody,
            hia_evaluate_calls=1, hia_adopt_calls=1, owner_constructed=True,
            original_acquisitions=1, original_releases=1, closure=closure,
            elapsed_before_result_seconds=time.monotonic()-started,
            resource_observations=observations,
            process_cpu=resource.getrusage(resource.RUSAGE_SELF)[:2],
            reaped_child_cpu=resource.getrusage(resource.RUSAGE_CHILDREN)[:2],
            acceptance="outer exit0 AND complete RESULT and CLOSED AND no FAILURE; RESULT alone is insufficient",
            scope="Only these 24 original owned captures: all 72 complete buffers and 8 x 8320 positive u64 slots against frozen independent bytes, with 16 pre-write refusals. HIA code/buffer lifetime only; no arbitrary alias ABI, current PRED/Agentd business owner, observation-history, Beta or model qualification.")
        save(evidence / "RUN_RESULT.private.json", result)
        print(json.dumps(dict(status="passed_frozen_count_owned_full_frames", image=result["new_image"],
            CoreVM_calls=numerical["reference_cases"], admission_native_calls=numerical["native_calls"],
            owned_native_calls=full_frames["total_owned_native_calls"], actual_buffers=3*CASE_COUNT)), flush=True)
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
        if closed_capture is None:
            try:
                closed_capture = archive_capture(capture, evidence, "FAILED_CAPTURE.zip", successful_close=False)
            except BaseException as custody_error:
                error.add_note("failed capture custody unresolved: " + repr(custody_error))
        try:
            save(evidence / "RUN_FAILURE.private.json", dict(type=type(error).__name__, error=str(error),
                notes=getattr(error, "__notes__", []), methods=methods, construction_attempted=construction_attempted,
                closure=closure, closed_capture=closed_capture,
                elapsed_seconds=time.monotonic()-started, resource_observations=observations,
                observed_execution_counts=(observed_counts(measurement) if "hia_evaluate" in methods
                    else dict(CoreVM_calls=0, native_calls=0, scope="original evaluate not called")),
                evaluation_attempted="hia_evaluate" in methods,
                adoption_attempted="hia_adopt" in methods,
                owned_capture_counts=(capture_owner.observed_counts() if capture_owner is not None
                    else dict(owner_construction_attempted=False, owned_invocation_attempts=0)),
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
