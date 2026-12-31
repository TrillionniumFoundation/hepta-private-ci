"""One owner for official CPU600 or explicit local execution; two separate bounded math processes."""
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
import jp_role_io as I

LOCAL_ROOT = Path("/workspace/library-files/hepta_private_ci_29c216_restored/q4_joint_policy_parameter_local_v3")
MATH_ZIP = {"bytes": 650066, "sha256": "effdbee3d772f6094810cbf4ba9dddf2efaf3bf489d6e2aa315afbc2700b98e5"}
INPUT_ZIP = {"bytes": 24633, "sha256": "77854a8b3eab91c84536bec991b24cba6f02bcac9ce5b37ca7d9c7a2ef583f22"}
MATH_MEMBERS = 39
FLAGS = ("exact_sources_and_inputs_reviewed", "mechanical_reader_binding_authorized",
         "full_preservation_and_resources_reviewed", "explicit_runtime_profile_reviewed")
ROLE_META = {"REQUEST.json", "BINDING.original.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
             "INPUTS_BEFORE.json", "INPUTS_AFTER.json", "INPUT_JOIN.json", "SPEC.json",
             "RESULT.json", "PROCESS.json"}
OWNED = None
RUNTIME_KIND = "root_local_process"


def kill_owned():
    if OWNED is not None:
        try:
            os.killpg(OWNED.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


class OwnerClock(I.Clock):
    def __init__(self, started_ns=None):
        # Same clock as the verified official bootstrap when running in Colab.
        I.WORK, I.CLOSE, I.ABSOLUTE = 550, 20, 570
        I.CPU_LIMITS = (90, 240)
        super().__init__(started_ns)
        self.signals.add(signal.SIGTERM)
        signal.signal(signal.SIGTERM, self.work)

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
        I.need(size <= cap <= 3 << 20 and total + len(raw) <= 16 << 20
               and len(names | {name}) <= 192, "Owner nonrefundable 16MiB/192-name cap")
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
    start = time.monotonic_ns(); limit = 240 if role == "producer" else 300
    end = start + limit * 10**9
    normal = {"role": role, "argv": argv, "cwd": str(writer.root), "shell": False,
              "new_session": True, "timeout_seconds": limit, "term_to_kill_seconds": 5,
              "runtime_kind": RUNTIME_KIND, "math_manifest_sha256": I.MATH_MF}
    writer.json("raw/meta/" + role + ".NORMAL.json", normal)
    streams = {s: {"seen": 0, "stored": 0, "eof": False} for s in ("stdout", "stderr")}
    for s in streams:
        writer.append("raw/logs/" + role + "." + s, b"", 512 << 10)
    life = {"schema": "ndu.q4.joint-policy-parameter-child-lifecycle.v1", "normal": normal,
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
           and index["schema"] == "ndu.q4.joint-policy-parameter-role-index.v1"
           and set(index["files"]) | {"INDEX.json", "RECEIPT.json"} == set(rows), "Exact role index")
    for name, p in index["files"].items():
        I.need(I.same(rows[name]["pin"], p), "Every original role pin")
    I.need(I.same(receipt, {"schema": "ndu.q4.joint-policy-parameter-role-receipt.v1", "task": I.TASK,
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
    I.need(I.same(request, {"schema": "ndu.q4.joint-policy-parameter-role-request.v1", "role": role,
           "argv": life["normal"]["argv"][6:], "cwd": str(writer.root),
           "python_executable": life["normal"]["argv"][0], "binding": I.pin(I.encode(binding)),
           "source_manifest_sha256": binding["carrier_manifest_sha256"],
           "math_manifest_sha256": I.MATH_MF, "pid": life["pid"],
           "started_ns": request["started_ns"]}) and I.same(process["pid"], life["pid"])
           and I.same(process["started_ns"], request["started_ns"]), "Actual process/argv/request joins")
    I.need(process["status"] == "COMPLETE" and process["preservation_errors"] == []
           and process["runtime_kind"] == RUNTIME_KIND and process["role"] == role
           and process["carrier_manifest_sha256"] == binding["carrier_manifest_sha256"]
           and process["math_manifest_sha256"] == I.MATH_MF and process["first_work_alarm"] is None,
           "Role completed before work timeout")
    expected_limits = {"cpu": [150, 180] if role == "producer" else [210, 240], "as": [768 << 20] * 2, "fsize": [4 << 20] * 2, "nofile": [64, 64]}
    for name, limits in expected_limits.items():
        I.need(I.same(process["resource_observation"][name], limits), "Actual tighter child limits")
    I.need(len(process["resource_observation"]["affinity"]) == 1
           and type(process["resource_observation"]["nice"]) is int
           and process["resource_observation"]["nice"] >= 15, "One CPU and niceness")
    I.need(result["passed"] is True and result["math_manifest_sha256"] == I.MATH_MF
           and result["root_actual_admission"] is None, "Actual role result, not root approval")
    expected_names = ROLE_META | {"INDEX.json", "RECEIPT.json"}
    if role == "producer":
        import JOINT_CHILD as Entry
        logical = I.parse(get("LOGICAL_INDEX.json")); expected_names.add("LOGICAL_INDEX.json")
        I.need(set(logical["files"]) == Entry.MATH_NAMES, "Full 119 logical math originals")
        for name, row in logical["files"].items():
            I.load_logical(root, logical, name)
            expected_names.update(p["file"] for p in row["parts"])
        summary = I.parse(I.load_logical(root, logical, "SUMMARY.json"))
        expected = Entry.producer_result(rows["LOGICAL_INDEX.json"]["pin"],
            logical["files"]["SUMMARY.json"]["pin"], 5616 + summary["direction_root_constructions"],
            summary["selection_status"])
        I.need(I.same(result, expected), "Exact complete new producer scope")
    else:
        expected_names |= {"PRODUCER_ORIGINALS.json", "INDEPENDENT_REVIEW.json", "NEGATIVE_REVIEW.json", "JOINT_STATE_COMMIT.json"}
        review = I.parse(get("INDEPENDENT_REVIEW.json"))
        negative = I.parse(get("NEGATIVE_REVIEW.json"))
        commit = I.parse(get("JOINT_STATE_COMMIT.json"))
        roots = review["total_square_pairs"]
        I.need(type(roots) is int and 5616 <= roots <= 8320 and (roots - 5616) % 4 == 0
            and review["schema"] == "ndu.q4.joint-independent-review.v1"
            and I.same(review["complete_graphs"], 13) and I.same(review["value_tables"], 27)
            and I.same(review["frozen_policy_direction_pairs"], 13)
            and I.same(review["logical_positive_files"], 102)
            and I.same(review["new_root_constructions"], 0)
            and I.same(review["builder_or_producer_imports"], 0), "Complete independent saved review")
        I.need(negative["all_full_non_noop_rejected"] is True
            and negative["exact_code_and_path_preregistered"] is True and I.same(negative["count"], 16)
            and len(negative["cases"]) == 16 and I.same(negative["new_root_constructions"], 0)
            and negative["producer_negative_module_imported"] is False, "All full independent negatives")
        for item in negative["cases"]:
            I.need(item["rejected"] is True and I.same(item["expected"], item["observed"]),
                   "Preregistered exact negative code/path")
        expected = {"schema": "ndu.q4.joint-policy-parameter-reader-result.v1", "passed": True,
            "math_manifest_sha256": I.MATH_MF, "complete_math_files": 119, "complete_graphs": 13,
            "full_nodes": 7332, "value_tables": 27, "total_square_pairs": roots,
            "complete_negatives_rejected": 16, "new_root_constructions": 0,
            "producer_mathematics_imported": False,
            "independent_review": rows["INDEPENDENT_REVIEW.json"]["pin"],
            "negative_review": rows["NEGATIVE_REVIEW.json"]["pin"],
            "joint_state_commit": rows["JOINT_STATE_COMMIT.json"]["pin"],
            "joint_state_status": commit["status"], "selection_status": review["selection_status"],
            "parameter_status": review["parameter_status"], "root_actual_admission": None}
        I.need(I.same(result, expected), "Exact independent result, scope and complete saved commit")
    I.need(set(rows) == expected_names, "Exact role namespace")
    return {"role": role, "path": str(root), "inventory": rows,
            **{k: rows[n]["pin"] for k, n in (("index", "INDEX.json"), ("receipt", "RECEIPT.json"),
                                               ("process", "PROCESS.json"), ("result", "RESULT.json"))},
            "lifecycle": I.pin(I.read(writer.root / ("raw/meta/" + role + ".LIFECYCLE.json"), 256 << 10)[0]),
            "stdout": I.pin(stdout), "stderr": I.pin(stderr)}


def main(cloud_context=None):
    global RUNTIME_KIND
    RUNTIME_KIND = "colab_private_cpu600" if cloud_context is not None else "root_local_process"
    clock, writer, before, inputs_before = None, None, None, None
    platform_before, out = None, None
    passed, errors, gates = False, [], {}
    try:
        inherited = cloud_context["started_ns"] if cloud_context is not None else None
        clock = OwnerClock.__new__(OwnerClock); OwnerClock.__init__(clock, inherited)
        source_root = Path(__file__).resolve().parent
        if cloud_context is None:
            parser = argparse.ArgumentParser()
            for name in ("out", "source-sha", "source-zip", "review", "review-sha"):
                parser.add_argument("--" + name, required=True)
            args = parser.parse_args()
            out, source_zip, review_path = (I.canonical(x) for x in (args.out, args.source_zip, args.review))
            I.need(out == LOCAL_ROOT / "actual_v1" and review_path == LOCAL_ROOT / "ROOT_PLAN.json",
                   "One explicit local namespace")
        else:
            I.need(type(cloud_context) is dict and set(cloud_context) ==
                   {"started_ns", "work", "source_sha", "source_zip", "review", "review_sha"},
                   "Complete bootstrap request")
            work = I.canonical(cloud_context["work"])
            I.need(work == Path.cwd() and str(work).startswith("/content/"), "Official cloud work directory")
            private = I.canonical(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
            I.need(private.parent == work.parent, "Official sibling private input directory")
            args = argparse.Namespace(source_sha=cloud_context["source_sha"],
                     review_sha=cloud_context["review_sha"])
            source_zip, review_path = I.canonical(cloud_context["source_zip"]), I.canonical(cloud_context["review"])
            I.need(source_zip == private / "CARRIER_SOURCE.zip" and review_path == private / "ROOT_PLAN.json",
                   "Exact official private paths")
            out = work / "experiment"
        I.need(not out.exists(), "Create-only output before any write")
        I.disjoint(out, source_root)
        I.disjoint(out, source_zip); I.disjoint(out, review_path)
        before = I.source_snapshot(source_root, args.source_sha)
        archive_raw, archive_token = I.read(source_zip, 3 << 20)
        review_raw, review_token = I.read(review_path, 65536)
        plan = I.parse(review_raw)
        cloud = cloud_context is not None
        expected = {"schema": "ndu.q4.joint-policy-parameter-local-root-plan.v1", "task": I.TASK,
                    "runtime_kind": RUNTIME_KIND, "approved": True,
                    "flags": {k: True for k in FLAGS}, "carrier_manifest_sha256": args.source_sha,
                    "carrier_source_archive": I.pin(archive_raw),
                    "entry": before["COLAB_ENTRY.py" if cloud else "RUN_OWNER.py"]["pin"],
                    "math_manifest_sha256": I.MATH_MF, "math_source_archive": MATH_ZIP,
                    "parent_inputs_archive": INPUT_ZIP, "output_directory": "work/experiment" if cloud else str(out),
                    "provider": "colab" if cloud else None, "account": "qiqian" if cloud else None,
                    "resource_profile": "private-ml-cpu600-as16g-art96m-v1" if cloud else None,
                    "future_actual": None}
        I.need(I.same(plan, expected) and I.pin(review_raw)["sha256"] == args.review_sha,
               "Complete actual root review before any output write")
        source = package(archive_raw, args.source_sha)
        I.need(set(source) == set(before) and all(I.same(I.pin(b), before[n]["pin"])
               for n, b in source.items()), "Current executed source equals complete archive")
        math_raw, parent_raw = source["provenance/MATH_SOURCE.zip"], source["provenance/INPUTS.zip"]
        I.need(I.same(I.pin(math_raw), MATH_ZIP) and I.same(I.pin(parent_raw), INPUT_ZIP),
               "Frozen numerical package and complete fixed inputs")
        mathematics = package(math_raw, I.MATH_MF)
        parents = package(parent_raw, None, 3)
        I.need(len(mathematics) == MATH_MEMBERS and len(parents) == 3
               and all(len(n.split("/")) <= 2 for n in mathematics)
               and set(parents) == {"JOINT_INPUT.json", "FIXED_INPUTS.json", "PHYSICAL_INPUT.original.json"}
               and all(parents[n] == mathematics[n] for n in parents), "Complete immutable math/input closure")
        if cloud:
            import jp_platform
            platform_before = jp_platform.observe(work, source_root, plan, archive_raw, review_raw)
        inputs_before = {"archive": {"path": str(source_zip), "pin": I.pin(archive_raw), "token": archive_token},
                         "review": {"path": str(review_path), "pin": I.pin(review_raw), "token": review_token}}
        out.mkdir(mode=0o700); I.sync(out.parent)
        writer = Writer(out)
        if platform_before is not None:
            writer.json("raw/meta/PLATFORM_BEFORE.json", platform_before)
            writer.put("raw/meta/PLATFORM_INPUT.before.original.json",
                       I.read(work / "hepta-input-attestation.json", 65536)[0])
            writer.put("raw/meta/PLATFORM_RESOURCE.original.json",
                       I.read(work / "hepta-process-resources.json", 65536)[0])
        for name, body in source.items():
            writer.put("carrier_source/" + name, body, 1 << 20)
        writer.put("raw/inputs/CARRIER_SOURCE.zip", archive_raw, 3 << 20)
        writer.put("raw/inputs/ROOT_PLAN.json", review_raw)
        for name, body in mathematics.items():
            writer.put("raw/math_source/" + name, body, 1 << 20)
        for name, body in parents.items():
            writer.put("raw/parent_inputs/" + name, body)
        proc_stat = Path("/proc/self/stat").read_text()
        tail = proc_stat[proc_stat.rfind(")") + 2:].split()
        identity = {"hostname": socket.gethostname(), "pid": os.getpid(),
                    "start_ticks": int(tail[19]),
                    "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                    "pid_namespace": os.readlink("/proc/self/ns/pid")}
        writer.json("raw/meta/OWNER_REQUEST.json", {"schema": "ndu.q4.joint-policy-parameter-owner-request.v1",
                    "task": I.TASK, "runtime_kind": RUNTIME_KIND, "argv": sys.argv,
                    "cwd": str(Path.cwd()), "python_executable": sys.executable, "local_identity": identity,
                    "self_reported_identity_requires_external_exec_join": True,
                    "started_ns": clock.started, "source_manifest_sha256": args.source_sha,
                    "root_plan": I.pin(review_raw), "h_or_cloud_actual_claimed": False})
        writer.json("raw/meta/OWNER_SOURCE_BEFORE.json", before)
        writer.json("raw/meta/OWNER_INPUTS_BEFORE.json", inputs_before)
        carrier_root, math_root, parents_root = out / "carrier_source", out / "raw/math_source", out / "raw/parent_inputs"
        carrier_before = I.source_snapshot(carrier_root, args.source_sha)
        math_before = I.source_snapshot(math_root, I.MATH_MF)
        parent_before = I.inventory(parents_root, 256 << 10, 1 << 20, 3)
        writer.json("raw/meta/INSTALLED_SOURCE_BEFORE.json", {"carrier": carrier_before, "mathematics": math_before})
        for role in ("producer", "reader"):
            clock.guard(); clock.phase = role
            parent_binding = None
            if role == "reader":
                pg = gates["producer"]
                parent_binding = {k: pg[k] for k in ("path", "index", "receipt", "process", "result",
                                                     "lifecycle", "stdout", "stderr")}
            binding = {"schema": "ndu.q4.joint-policy-parameter-role-binding.v1", "task": I.TASK, "role": role,
                       "carrier_manifest_sha256": args.source_sha, "math_manifest_sha256": I.MATH_MF,
                       "math_root": str(math_root), "inputs_root": str(parents_root),
                       "out": str(out / "raw" / role), "root_plan": I.pin(review_raw), "producer": parent_binding,
                       "runtime_kind": RUNTIME_KIND}
            binding_raw = I.encode(binding)
            binding_name = "raw/meta/" + role.upper() + "_BINDING.json"
            writer.put(binding_name, binding_raw)
            argv = [sys.executable, "-E", "-s", "-S", "-B", "-u", str(carrier_root / "JOINT_CHILD.py"),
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
                if platform_before is not None:
                    platform_after = jp_platform.observe(work, source_root, plan, archive_raw, review_raw)
                    writer.json("raw/meta/PLATFORM_AFTER.json", platform_after)
                    I.need(I.same(platform_before, platform_after), "Original platform observations stable during owner")
                after = I.source_snapshot(source_root, args.source_sha)
                archive_after, archive_after_token = I.read(source_zip, 3 << 20)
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
                writer.json("raw/meta/OWNER_PROCESS.json", {"schema": "ndu.q4.joint-policy-parameter-owner-process.v1",
                    "task": I.TASK, "runtime_kind": RUNTIME_KIND, "passed": passed and not errors,
                    "source_manifest_sha256": args.source_sha, "math_manifest_sha256": I.MATH_MF,
                    "started_ns": clock.started, "elapsed_ns": time.monotonic_ns() - clock.started,
                    "close_deadline_ns": clock.state[1], "alarm": clock.alarm,
                    "work_seconds": 550, "close_seconds": 20, "absolute_seconds": 570,
                    "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                    "as": list(resource.getrlimit(resource.RLIMIT_AS)),
                    "errors": errors, "roles": gates,
                    "mechanical_rule_preapproved_not_future_human_observation": True,
                    "h_or_cloud_qualification": None, "root_actual_admission": None})
                writer.finish()
                whole = I.inventory(out, 3 << 20, 66 << 20, 640)
                body = {"schema": "ndu.q4.joint-policy-parameter-local-whole.v1", "task": I.TASK,
                        "runtime_kind": RUNTIME_KIND, "passed": passed and not errors,
                        "files": whole, "total_bytes": sum(x["pin"]["bytes"] for x in whole.values()),
                        "complete_prefix_preserved": True, "root_actual_admission": None}
                manifest_pin = writer.json("FINAL_OUTPUT_MANIFEST.json", body)
                receipt = {"schema": "ndu.q4.joint-policy-parameter-local-receipt.v1", "task": I.TASK,
                           "runtime_kind": RUNTIME_KIND, "passed": passed and not errors,
                           "source_manifest_sha256": args.source_sha, "math_manifest_sha256": I.MATH_MF,
                           "manifest": manifest_pin, "owner_process": whole["raw/meta/OWNER_PROCESS.json"]["pin"],
                           "external_exec_and_full_logs_required": True, "root_actual_admission": None}
                writer.json("RECEIPT.json", receipt); writer.finish()
                if cloud_context is None:
                    print(I.encode(receipt).decode(), end="", flush=True)
            except BaseException as exc:
                passed = False
                print("Owner close preservation failed: " + type(exc).__name__, file=sys.stderr, flush=True)
        if not passed or errors:
            print(I.encode({"passed": False, "errors": errors, "actual": None}).decode(),
                  end="", file=sys.stderr, flush=True)
    exit_code = 0 if passed and not errors else 1
    if cloud_context is not None:
        return {"exit_code": exit_code, "out": str(out) if writer is not None else None,
                "clock": clock, "errors": errors, "passed": passed and not errors}
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
