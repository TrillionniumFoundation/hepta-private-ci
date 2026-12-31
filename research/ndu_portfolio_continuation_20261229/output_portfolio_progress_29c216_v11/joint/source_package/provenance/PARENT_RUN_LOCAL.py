"""Explicit local fallback: new gamma-one target, two real child processes; no H, cloud or network API."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import resource
import selectors
import signal
import socket
import stat
import subprocess
import sys
import time
import traceback
import zipfile
import dc_role_io as I

LOCAL_ROOT = Path("/workspace/library-files/hepta_private_ci_29c216_restored/q4_duration_compute_local_v1")
MATH_ZIP = {"bytes": 367673, "sha256": "819b7b203c66ad595185a7abb1062d5ee9b7809f026cf9a7195aa491ea87433d"}
INPUT_ZIP = {"bytes": 23633, "sha256": "296d078d85409bf2f55014ce77512660d18e284fbb20a53056506081ffeeb4fc"}
FLAGS = ("exact_sources_and_inputs_reviewed", "mechanical_reader_binding_authorized",
         "full_preservation_and_resources_reviewed", "explicit_local_profile_reviewed")
ROLE_META = {"REQUEST.json", "BINDING.original.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
             "INPUTS_BEFORE.json", "INPUTS_AFTER.json", "INPUT_JOIN.json", "SPEC.json",
             "RESULT.json", "PROCESS.json"}
OWNED = None


def kill_owned():
    if OWNED is not None:
        try:
            os.killpg(OWNED.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


class OwnerClock(I.Clock):
    def __init__(self):
        # These globals are private to this owner interpreter. Fresh children
        # import a new interpreter: producer120/60/180, reader180/60/240.
        I.WORK, I.CLOSE, I.ABSOLUTE = 500, 60, 560
        # A child cannot raise an inherited hard CPU limit. The owner keeps
        # its own 90s soft bound, but permits the reader's declared hard180s.
        I.CPU_LIMITS = (90, 180)
        super().__init__()

    def hard(self, _sig, _frame):
        try:
            kill_owned()
        finally:
            os._exit(124)


class Writer:
    def __init__(self, root):
        self.root = root
        self.state = (0, frozenset(), {})
        self.fds = {}
        self.dirs = {root}

    def directory(self, p):
        if p in self.dirs:
            return
        self.directory(p.parent); p.mkdir(mode=0o700); I.sync(p.parent); self.dirs.add(p)

    def append(self, name, raw, cap):
        I.need(type(name) is str and len(name.encode()) <= 256 and len(name.split("/")) <= 4
               and all(x not in ("", ".", "..") for x in name.split("/"))
               and "\\" not in name and "\0" not in name and type(raw) is bytes, "Fixed output name/bytes")
        total, names, sizes = self.state
        size = sizes.get(name, 0) + len(raw)
        I.need(size <= cap <= 3 << 20 and total + len(raw) <= 8 << 20
               and len(names | {name}) <= 160, "Owner nonrefundable 8MiB/160-name cap")
        self.state = (total + len(raw), names | {name}, {**sizes, name: size})
        p = self.root / name
        if name not in self.fds:
            self.directory(p.parent)
            self.fds[name] = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        view = memoryview(raw)
        while view:
            n = os.write(self.fds[name], view); I.need(n > 0, "Complete owner write"); view = view[n:]
        os.fsync(self.fds[name]); I.sync(p.parent)

    def put(self, name, raw, cap=256 << 10):
        I.need(name not in self.state[1], "Create-only owner original")
        self.append(name, raw, cap)
        os.close(self.fds.pop(name))
        I.need(I.read(self.root / name, cap)[0] == raw, "Whole owner readback")
        return I.pin(raw)

    def json(self, name, value):
        return self.put(name, I.encode(value))

    def finish(self):
        for fd in self.fds.values():
            os.fsync(fd); os.close(fd)
        self.fds.clear()


def package(raw, expected_manifest=None, maximum=64):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        I.need(0 < len(infos) <= maximum and len(infos) == len(set(z.namelist()))
               and not z.comment and sum(x.file_size for x in infos) <= 2 << 20, "Bounded complete stored ZIP")
        out = {}
        for x in infos:
            name = x.filename
            I.need(not x.is_dir() and stat.S_ISREG(x.external_attr >> 16) and not x.extra
                   and x.compress_type == zipfile.ZIP_STORED and not x.flag_bits & 1
                   and not name.startswith("/") and "\\" not in name and len(name.encode()) <= 256
                   and all(p not in ("", ".", "..") for p in name.split("/"))
                   and x.file_size <= 1 << 20, "Ordinary original ZIP member")
            out[name] = z.read(x)
            I.need(len(out[name]) == x.file_size, "Full member EOF/CRC")
    if expected_manifest is not None:
        mf = out["SOURCE_MANIFEST.json"]
        I.need(I.pin(mf)["sha256"] == expected_manifest, "Exact package source manifest")
        manifest = I.parse(mf)
        I.need(set(out) == set(manifest["files"]) | {"SOURCE_MANIFEST.json"}, "Complete source closure")
        for n, p in manifest["files"].items():
            I.need(I.same(I.pin(out[n]), p), "Every frozen source byte")
    return out


def child(writer, clock, role, argv):
    global OWNED
    start = time.monotonic_ns(); limit = 180 if role == "producer" else 240
    end = start + limit * 10**9
    normal = {"role": role, "argv": argv, "cwd": str(writer.root), "shell": False,
              "new_session": True, "timeout_seconds": limit, "term_to_kill_seconds": 5,
              "runtime_kind": "root_local_process", "math_manifest_sha256": I.MATH_MF}
    writer.json("raw/meta/" + role + ".NORMAL.json", normal)
    streams = {s: {"seen": 0, "stored": 0, "eof": False} for s in ("stdout", "stderr")}
    for s in streams:
        writer.append("raw/logs/" + role + "." + s, b"", 512 << 10)
    life = {"schema": "ndu.q4.duration-compute-child-lifecycle.v1", "normal": normal,
            "started_ns": start, "ended_ns": None, "pid": None, "returncode": None,
            "term_sent": False, "kill_sent": False, "streams": streams, "error": None,
            "complete": False, "h_scheduler_observation_claimed": False}
    sel = selectors.DefaultSelector(); proc = None
    try:
        proc = subprocess.Popen(argv, cwd=writer.root, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True,
                                start_new_session=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1",
                                "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        OWNED = proc; life["pid"] = proc.pid
        for name, stream in (("stdout", proc.stdout), ("stderr", proc.stderr)):
            os.set_blocking(stream.fileno(), False); sel.register(stream, selectors.EVENT_READ, name)
        while sel.get_map() or proc.poll() is None:
            now = time.monotonic_ns()
            if now >= end and not life["term_sent"]:
                life["term_sent"] = True
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            if now >= end + 5 * 10**9:
                life["kill_sent"] = True; kill_owned()
                if proc.poll() is None:
                    proc.wait(timeout=1)
            for key, _ in sel.select(0.05):
                name = key.data; body = os.read(key.fileobj.fileno(), 65536)
                if not body:
                    streams[name]["eof"] = True; sel.unregister(key.fileobj); key.fileobj.close()
                else:
                    streams[name]["seen"] += len(body)
                    writer.append("raw/logs/" + role + "." + name, body, 512 << 10)
                    streams[name]["stored"] += len(body)
        life["returncode"] = proc.wait(timeout=1)
        life["complete"] = all(x["eof"] and x["seen"] == x["stored"] for x in streams.values())
    except BaseException as exc:
        clock.close()
        life["error"] = {"type": type(exc).__name__, "message": str(exc)}; kill_owned()
        if proc is not None:
            try:
                life["returncode"] = proc.wait(timeout=1)
            except Exception as wait_error:
                life["wait_error"] = type(wait_error).__name__
        raise
    finally:
        sel.close()
        if proc is not None:
            for stream in (proc.stdout, proc.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
            if proc.poll() is not None:
                OWNED = None
        life["ended_ns"] = time.monotonic_ns()
        for name in streams:
            streams[name]["pin"] = I.pin(I.read(writer.root / ("raw/logs/" + role + "." + name), 512 << 10)[0])
        writer.json("raw/meta/" + role + ".LIFECYCLE.json", life)
    return life


def role_gate(writer, role, binding, life, carrier_before, math_before, inputs_before):
    I.need(life["complete"] is True and I.same(life["returncode"], 0)
           and life["term_sent"] is False and life["kill_sent"] is False and life["error"] is None,
           "Actual successful complete child, not a prefix")
    root = writer.root / "raw" / role
    rows = I.inventory(root)
    get = lambda n: I.read(root / n, 256 << 10)[0]
    index, receipt, result, process = (I.parse(get(n)) for n in ("INDEX.json", "RECEIPT.json", "RESULT.json", "PROCESS.json"))
    I.need(set(index) == {"schema", "files", "reserved_before_index"}
           and index["schema"] == "ndu.q4.duration-compute-role-index.v1"
           and set(index["files"]) | {"INDEX.json", "RECEIPT.json"} == set(rows), "Exact role index")
    for name, p in index["files"].items():
        I.need(I.same(rows[name]["pin"], p), "Every original role pin")
    I.need(I.same(receipt, {"schema": "ndu.q4.duration-compute-role-receipt.v1", "task": I.TASK,
            "role": role, "passed": True, "carrier_manifest_sha256": binding["carrier_manifest_sha256"],
            "math_manifest_sha256": I.MATH_MF, "index": rows["INDEX.json"]["pin"],
            "process": rows["PROCESS.json"]["pin"], "result": rows["RESULT.json"]["pin"],
            "external_exit_and_full_logs_required": True}), "Complete receipt identity")
    for when in ("BEFORE", "AFTER"):
        I.need(I.same(I.parse(get("SOURCE_" + when + ".json")), {"carrier": carrier_before, "mathematics": math_before})
               and I.same(I.parse(get("INPUTS_" + when + ".json")), inputs_before), "Actual sources/inputs unchanged")
    I.need(get("BINDING.original.json") == I.encode(binding), "Actual original role binding")
    stdout = I.read(writer.root / ("raw/logs/" + role + ".stdout"), 512 << 10)[0]
    stderr = I.read(writer.root / ("raw/logs/" + role + ".stderr"), 512 << 10)[0]
    for stream_name, raw in (("stdout", stdout), ("stderr", stderr)):
        I.need(I.same(life["streams"][stream_name], {"seen": len(raw), "stored": len(raw),
               "eof": True, "pin": I.pin(raw)}), "Complete actual child stream and EOF")
    I.need(I.same(I.parse(stdout), receipt) and stderr == b"", "Both full child streams qualify receipt")
    request = I.parse(get("REQUEST.json"))
    I.need(type(life["pid"]) is int and life["pid"] > 0 and
           type(request["started_ns"]) is int and
           life["started_ns"] <= request["started_ns"] <= life["ended_ns"], "Actual child identity interval")
    I.need(I.same(request, {"schema": "ndu.q4.duration-compute-role-request.v1", "role": role,
           "argv": life["normal"]["argv"][6:], "cwd": str(writer.root),
           "python_executable": life["normal"]["argv"][0], "binding": I.pin(I.encode(binding)),
           "source_manifest_sha256": binding["carrier_manifest_sha256"],
           "math_manifest_sha256": I.MATH_MF, "pid": life["pid"],
           "started_ns": request["started_ns"]}) and I.same(process["pid"], life["pid"])
           and I.same(process["started_ns"], request["started_ns"]), "Actual process/argv/request joins")
    I.need(process["status"] == "COMPLETE" and process["preservation_errors"] == []
           and process["runtime_kind"] == "root_local_process" and process["role"] == role
           and process["carrier_manifest_sha256"] == binding["carrier_manifest_sha256"]
           and process["math_manifest_sha256"] == I.MATH_MF and process["first_work_alarm"] is None,
           "Role completed before work timeout")
    expected_limits = {"cpu": [90, 120] if role == "producer" else [150, 180], "as": [768 << 20] * 2, "fsize": [4 << 20] * 2, "nofile": [64, 64]}
    for name, limits in expected_limits.items():
        I.need(I.same(process["resource_observation"][name], limits), "Actual tighter child limits")
    I.need(len(process["resource_observation"]["affinity"]) == 1
           and type(process["resource_observation"]["nice"]) is int
           and process["resource_observation"]["nice"] >= 15, "One CPU and niceness")
    I.need(result["passed"] is True and result["math_manifest_sha256"] == I.MATH_MF
           and result["root_actual_admission"] is None, "Actual role result, not root approval")
    expected_names = ROLE_META | {"INDEX.json", "RECEIPT.json"}
    if role == "producer":
        logical = I.parse(get("LOGICAL_INDEX.json")); expected_names.add("LOGICAL_INDEX.json")
        I.need(len(logical["files"]) == 109, "Full 109 logical math originals")
        for name, row in logical["files"].items():
            I.load_logical(root, logical, name)
            expected_names.update(p["file"] for p in row["parts"])
        I.need(result["schema"] == "ndu.q4.duration-compute-producer-result.v1"
               and I.same(result["fresh_graph_calls"], 13) and I.same(result["point_calls"], 3328)
               and I.same(result["root_constructions"], 3432) and I.same(result["complete_negatives"], 16) and result["parameter_state_committed"] is False,
               "Exact new producer scope")
    else:
        expected_names |= {"PRODUCER_ORIGINALS.json", "INDEPENDENT_REVIEW.json", "NEGATIVE_REVIEW.json", "PARAMETER_STATE_COMMIT.json"}
        I.need(result["schema"] == "ndu.q4.duration-compute-reader-result.v1"
               and I.same(result["total_square_pairs"], 3432)
               and I.same(result["complete_negatives_rejected"], 16) and I.same(result["new_root_constructions"], 0)
               and result["producer_mathematics_imported"] is False, "Independent saved role")
        for key, name in (("independent_review", "INDEPENDENT_REVIEW.json"),
                          ("negative_review", "NEGATIVE_REVIEW.json"),
                          ("parameter_state_commit", "PARAMETER_STATE_COMMIT.json")):
            I.need(I.same(result[key], rows[name]["pin"]), "Complete independent result body")
    I.need(set(rows) == expected_names, "Exact role namespace")
    return {"role": role, "path": str(root), "inventory": rows,
            **{k: rows[n]["pin"] for k, n in (("index", "INDEX.json"), ("receipt", "RECEIPT.json"),
                                               ("process", "PROCESS.json"), ("result", "RESULT.json"))},
            "lifecycle": I.pin(I.read(writer.root / ("raw/meta/" + role + ".LIFECYCLE.json"), 256 << 10)[0]),
            "stdout": I.pin(stdout), "stderr": I.pin(stderr)}


def main():
    clock, writer, before, inputs_before = None, None, None, None
    passed, errors, gates = False, [], {}
    try:
        clock = OwnerClock.__new__(OwnerClock); OwnerClock.__init__(clock)
        parser = argparse.ArgumentParser()
        for name in ("out", "source-sha", "source-zip", "review", "review-sha"):
            parser.add_argument("--" + name, required=True)
        args = parser.parse_args()
        source_root = Path(__file__).resolve().parent
        out, source_zip, review_path = (I.canonical(x) for x in (args.out, args.source_zip, args.review))
        I.need(out == LOCAL_ROOT / "actual_v1" and review_path == LOCAL_ROOT / "ROOT_PLAN.json"
               and not out.exists(), "One create-only local namespace")
        I.disjoint(out, source_root)
        I.need(out not in source_zip.parents and out not in review_path.parents, "Inputs are outside output")
        before = I.source_snapshot(source_root, args.source_sha)
        archive_raw, archive_token = I.read(source_zip, 1 << 20)
        review_raw, review_token = I.read(review_path, 65536)
        plan = I.parse(review_raw)
        expected = {"schema": "ndu.q4.duration-compute-local-root-plan.v1", "task": I.TASK,
                    "runtime_kind": "root_local_process", "approved": True,
                    "flags": {k: True for k in FLAGS}, "carrier_manifest_sha256": args.source_sha,
                    "carrier_source_archive": I.pin(archive_raw),
                    "entry": before["RUN_LOCAL.py"]["pin"],
                    "math_manifest_sha256": I.MATH_MF, "math_source_archive": MATH_ZIP,
                    "parent_inputs_archive": INPUT_ZIP, "output_directory": str(out), "future_actual": None}
        I.need(I.same(plan, expected) and I.pin(review_raw)["sha256"] == args.review_sha,
               "Complete actual local root review before any output write")
        source = package(archive_raw, args.source_sha)
        I.need(set(source) == set(before) and all(I.same(I.pin(b), before[n]["pin"])
               for n, b in source.items()), "Current executed source equals complete archive")
        math_raw, parent_raw = source["provenance/MATH_SOURCE.zip"], source["provenance/INPUTS.zip"]
        I.need(I.same(I.pin(math_raw), MATH_ZIP) and I.same(I.pin(parent_raw), INPUT_ZIP),
               "Frozen numerical package and compact parent inputs")
        mathematics = package(math_raw, I.MATH_MF)
        parents = package(parent_raw, None, 2)
        I.need(len(mathematics) == 30 and len(parents) == 2 and
               all("/" not in n for n in mathematics) and all("/" not in n for n in parents),
               "Complete flat immutable parents")
        inputs_before = {"archive": {"path": str(source_zip), "pin": I.pin(archive_raw), "token": archive_token},
                         "review": {"path": str(review_path), "pin": I.pin(review_raw), "token": review_token}}
        out.mkdir(mode=0o700); I.sync(out.parent)
        writer = Writer(out)
        for name, body in source.items():
            writer.put("carrier_source/" + name, body, 1 << 20)
        writer.put("raw/inputs/CARRIER_SOURCE.zip", archive_raw, 1 << 20)
        writer.put("raw/inputs/ROOT_PLAN.json", review_raw)
        for name, body in mathematics.items():
            writer.put("raw/math_source/" + name, body)
        for name, body in parents.items():
            writer.put("raw/parent_inputs/" + name, body)
        proc_stat = Path("/proc/self/stat").read_text()
        tail = proc_stat[proc_stat.rfind(")") + 2:].split()
        identity = {"hostname": socket.gethostname(), "pid": os.getpid(),
                    "start_ticks": int(tail[19]),
                    "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                    "pid_namespace": os.readlink("/proc/self/ns/pid")}
        writer.json("raw/meta/OWNER_REQUEST.json", {"schema": "ndu.q4.duration-compute-owner-request.v1",
                    "task": I.TASK, "runtime_kind": "root_local_process", "argv": sys.argv,
                    "cwd": str(Path.cwd()), "python_executable": sys.executable, "local_identity": identity,
                    "self_reported_identity_requires_external_exec_join": True,
                    "started_ns": clock.started, "source_manifest_sha256": args.source_sha,
                    "root_plan": I.pin(review_raw), "h_or_cloud_actual_claimed": False})
        writer.json("raw/meta/OWNER_SOURCE_BEFORE.json", before)
        writer.json("raw/meta/OWNER_INPUTS_BEFORE.json", inputs_before)
        carrier_root, math_root, parents_root = out / "carrier_source", out / "raw/math_source", out / "raw/parent_inputs"
        carrier_before = I.source_snapshot(carrier_root, args.source_sha)
        math_before = I.source_snapshot(math_root, I.MATH_MF)
        parent_before = I.inventory(parents_root, 256 << 10, 1 << 20, 2)
        writer.json("raw/meta/INSTALLED_SOURCE_BEFORE.json", {"carrier": carrier_before, "mathematics": math_before})
        for role in ("producer", "reader"):
            clock.guard(); clock.phase = role
            parent_binding = None
            if role == "reader":
                pg = gates["producer"]
                parent_binding = {k: pg[k] for k in ("path", "index", "receipt", "process", "result",
                                                     "lifecycle", "stdout", "stderr")}
            binding = {"schema": "ndu.q4.duration-compute-role-binding.v1", "task": I.TASK, "role": role,
                       "carrier_manifest_sha256": args.source_sha, "math_manifest_sha256": I.MATH_MF,
                       "math_root": str(math_root), "inputs_root": str(parents_root),
                       "out": str(out / "raw" / role), "root_plan": I.pin(review_raw), "producer": parent_binding}
            binding_raw = I.encode(binding)
            binding_name = "raw/meta/" + role.upper() + "_BINDING.json"
            writer.put(binding_name, binding_raw)
            argv = [sys.executable, "-E", "-s", "-S", "-B", "-u", str(carrier_root / "DURATION_CHILD.py"),
                    "--role", role, "--binding", str(out / binding_name),
                    "--binding-sha", I.pin(binding_raw)["sha256"]]
            life = child(writer, clock, role, argv)
            gates[role] = role_gate(writer, role, binding, life, carrier_before, math_before, parent_before)
            writer.json("raw/meta/" + role.upper() + "_MECHANICAL_GATE.json", gates[role])
        I.need(gates["producer"]["path"] != gates["reader"]["path"], "Distinct role output namespaces")
        ppid = I.parse(I.read(out / "raw/meta/producer.LIFECYCLE.json", 256 << 10)[0])["pid"]
        rpid = I.parse(I.read(out / "raw/meta/reader.LIFECYCLE.json", 256 << 10)[0])["pid"]
        I.need(type(ppid) is int and type(rpid) is int and ppid != rpid, "Two actual distinct processes")
        I.need(I.read(out / "raw/producer/SPEC.json", 256 << 10)[0] ==
               I.read(out / "raw/reader/SPEC.json", 256 << 10)[0]
               and I.read(out / "raw/producer/INPUT_JOIN.json", 256 << 10)[0] ==
               I.read(out / "raw/reader/INPUT_JOIN.json", 256 << 10)[0], "Same complete independent inputs")
        ps = I.parse(I.read(out / "raw/reader/PRODUCER_ORIGINALS.json", 256 << 10)[0])
        I.need(ps["path"] == gates["producer"]["path"] and
               I.same(ps["before"], gates["producer"]["inventory"]) and
               I.same(ps["after"], gates["producer"]["inventory"]), "Whole producer actually read by reader")
        passed = True
    except BaseException as exc:
        if clock is None or not hasattr(clock, "signals"):
            kill_owned(); os._exit(124)
        clock.close(); kill_owned()
        errors.append({"stage": "work", "type": type(exc).__name__, "message": str(exc)})
        if writer is not None:
            try:
                writer.put("raw/meta/OWNER_ERROR.original.txt", traceback.format_exc().encode())
            except BaseException as preservation:
                errors.append({"stage": "error_preservation", "type": type(preservation).__name__,
                               "message": str(preservation)})
    finally:
        if clock is not None and hasattr(clock, "signals"):
            clock.close()
        kill_owned()
        if writer is not None:
            try:
                after = I.source_snapshot(source_root, args.source_sha)
                archive_after, archive_after_token = I.read(source_zip, 1 << 20)
                review_after, review_after_token = I.read(review_path, 65536)
                source_input_after = {"archive": {"path": str(source_zip),
                    "pin": I.pin(archive_after), "token": archive_after_token},
                    "review": {"path": str(review_path), "pin": I.pin(review_after),
                               "token": review_after_token}}
                writer.json("raw/meta/OWNER_SOURCE_AFTER.json", after)
                writer.json("raw/meta/OWNER_INPUTS_AFTER.json", source_input_after)
                I.need(I.same(before, after) and I.same(inputs_before, source_input_after),
                       "Every actual owner source/input original unchanged")
                if (out / "carrier_source/SOURCE_MANIFEST.json").is_file() and (out / "raw/math_source/SOURCE_MANIFEST.json").is_file():
                    installed_after = {"carrier": I.source_snapshot(out / "carrier_source", args.source_sha),
                                       "mathematics": I.source_snapshot(out / "raw/math_source", I.MATH_MF)}
                    writer.json("raw/meta/INSTALLED_SOURCE_AFTER.json", installed_after)
                    if passed:
                        I.need(I.same(installed_after, {"carrier": carrier_before, "mathematics": math_before}),
                               "Complete installed source unchanged")
            except BaseException as exc:
                passed = False
                errors.append({"stage": "source_after", "type": type(exc).__name__, "message": str(exc)})
            try:
                writer.json("raw/meta/OWNER_PROCESS.json", {"schema": "ndu.q4.duration-compute-owner-process.v1",
                    "task": I.TASK, "runtime_kind": "root_local_process", "passed": passed and not errors,
                    "source_manifest_sha256": args.source_sha, "math_manifest_sha256": I.MATH_MF,
                    "started_ns": clock.started, "elapsed_ns": time.monotonic_ns() - clock.started,
                    "close_deadline_ns": clock.state[1], "alarm": clock.alarm,
                    "work_seconds": 500, "close_seconds": 60, "absolute_seconds": 560,
                    "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                    "as": list(resource.getrlimit(resource.RLIMIT_AS)),
                    "errors": errors, "roles": gates,
                    "mechanical_rule_preapproved_not_future_human_observation": True,
                    "h_or_cloud_qualification": None, "root_actual_admission": None})
                writer.finish()
                whole = I.inventory(out, 3 << 20, 272 << 20, 416)
                body = {"schema": "ndu.q4.duration-compute-local-whole.v1", "task": I.TASK,
                        "runtime_kind": "root_local_process", "passed": passed and not errors,
                        "files": whole, "total_bytes": sum(x["pin"]["bytes"] for x in whole.values()),
                        "complete_prefix_preserved": True, "root_actual_admission": None}
                manifest_pin = writer.json("FINAL_OUTPUT_MANIFEST.json", body)
                receipt = {"schema": "ndu.q4.duration-compute-local-receipt.v1", "task": I.TASK,
                           "runtime_kind": "root_local_process", "passed": passed and not errors,
                           "source_manifest_sha256": args.source_sha, "math_manifest_sha256": I.MATH_MF,
                           "manifest": manifest_pin, "owner_process": whole["raw/meta/OWNER_PROCESS.json"]["pin"],
                           "external_exec_and_full_logs_required": True, "root_actual_admission": None}
                writer.json("RECEIPT.json", receipt); writer.finish()
                print(I.encode(receipt).decode(), end="", flush=True)
            except BaseException as exc:
                passed = False
                print("Owner close preservation failed: " + type(exc).__name__, file=sys.stderr, flush=True)
        if not passed or errors:
            print(I.encode({"passed": False, "errors": errors, "actual": None}).decode(),
                  end="", file=sys.stderr, flush=True)
    return 0 if passed and not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
