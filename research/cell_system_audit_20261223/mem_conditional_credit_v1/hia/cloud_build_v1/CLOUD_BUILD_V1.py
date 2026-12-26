"""One fixed Colab direct-quarter build; separate exact root GO is mandatory."""
import sys
sys.dont_write_bytecode = True
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import subprocess
import tarfile
import time
import traceback

SOURCE_SHA = "25326d9b008939fc615848ed321fe169b742fe6d87c823da6bd82beda255c51e"
RENDER_SHA = "5e8769b8729dbd8707cb2f020e6705b01637175187e1abcf0e404cde59604ad4"
PREPARED_SHA = "f90bda06e2956520699ba27b90486bd5b0e8a96c495cb754094c522b1fada0d8"
STATIC_DRAFT_NOT_EXECUTABLE = False
INPUTS = {
    "CANDIDATE_SOURCE_V1.tar.gz": (40118, "c53d463c96fc179eb2a2ac32e116226d05c3d27f171ae009eeab1bf069516ba3"),
    "ORIGINAL_B3_EXPORT_V1.tar.gz": (1300028, "3db886342f6abce2814e07096ed75eaaae4ca59e7aeed27088ec2b71cc84221c"),
    "RENDER_ARTIFACT_V1.tar.gz": (20108, "e3d3fdd3bdb1f9a82c346d4ee6d414a251bb1d7d9120cc18827c11f2d49723ac"),
}
WALL_SECONDS = 300
PARTS = 8


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def put(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def document(path, value):
    put(path, (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())


def extract(raw, root, count, maximum):
    root.mkdir(mode=0o700)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        rows = archive.getmembers()
        require(len(rows) == count and len({x.name for x in rows}) == count, "archive inventory")
        require(sum(x.size for x in rows) <= maximum, "archive expansion")
        for row in rows:
            name = Path(row.name)
            require(row.isfile() and not name.is_absolute() and ".." not in name.parts
                    and "__pycache__" not in name.parts and name.suffix != ".pyc"
                    and 0 <= row.size <= 4194304, "archive member extent/type/no stale bytecode")
            path = root / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            body = archive.extractfile(row).read()
            require(len(body) == row.size, "archive extent")
            put(path, body)


def command(argv, evidence, label, timeout, deadline):
    remaining = (deadline - time.perf_counter_ns()) / 1000000000 - 30
    require(remaining > 0, "original wrapper deadline has no command budget")
    timeout = min(timeout, remaining)
    begin = time.perf_counter_ns()
    document(evidence / (label + ".BEGIN.json"),
             {"argv": [str(x) for x in argv], "cwd": str(evidence),
              "timeout_seconds": timeout, "automatic_retry": False,
              "inherits_original_process_group": True})
    answer = {"exit_code": None, "timed_out": False}
    with (evidence / (label + ".stdout")).open("xb") as stdout, (evidence / (label + ".stderr")).open("xb") as stderr:
        try:
            proc = subprocess.run(argv, cwd=evidence, stdout=stdout, stderr=stderr,
                                  timeout=timeout, check=False)
            answer["exit_code"] = proc.returncode
        except subprocess.TimeoutExpired:
            answer["timed_out"] = True
        finally:
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
    answer["wall_ns"] = time.perf_counter_ns() - begin
    for stream in ("stdout", "stderr"):
        path = evidence / (label + "." + stream)
        answer[stream] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    document(evidence / (label + ".RETURN.json"), answer)
    require(not answer["timed_out"] and answer["exit_code"] == 0, label + " failed; no retry")
    return answer


def package(evidence, work):
    members = {}
    for path in sorted(evidence.rglob("*")):
        require(not path.is_symlink(), "evidence symlink")
        if path.is_file():
            members[str(path.relative_to(evidence))] = path.read_bytes()
    require(len(members) <= 4096 and sum(map(len, members.values())) <= 33554432, "raw evidence envelope")
    memory = io.BytesIO()
    with gzip.GzipFile(fileobj=memory, mode="wb", mtime=0, filename="") as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            for name, raw in sorted(members.items()):
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(raw), 0o600, 0
                archive.addfile(info, io.BytesIO(raw))
    raw = memory.getvalue()
    require(PARTS <= len(raw) <= 33554432, "archive exceeds eight inherited file-size extents")
    parts = []
    for index in range(PARTS):
        block = raw[len(raw) * index // PARTS:len(raw) * (index + 1) // PARTS]
        name = f"MEM_DIRECT_QUARTER_BUILD_RAW.part{index:03}"
        require(0 < len(block) <= 4194304, "artifact part extent")
        put(work / name, block)
        parts.append({"path": name, "bytes": len(block), "sha256": hashlib.sha256(block).hexdigest()})
    require(b"".join((work / x["path"]).read_bytes() for x in parts) == raw, "part reconstruction differs")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "parts": parts,
            "members": [{"path": name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
                        for name, body in sorted(members.items())]}


def confirmed_compiler_return(build):
    """Only a complete identity-bound original record establishes one return."""
    try:
        value = json.loads((build / "COMPILER.stdout").read_bytes())
        data = (build / "compiler.output.bin").read_bytes()
        full = value.get("result_u64") if type(value) is dict else None
        return (type(value) is dict and value.get("status") == "returned"
                and type(full) is int and 0 <= full < (1 << 64)
                and type(value.get("abi_status")) is int and value["abi_status"] == full >> 32
                and type(value.get("core_u32")) is int and value["core_u32"] == (full & 0xffffffff)
                and value.get("image_sha256") == "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
                and value.get("source_sha256") == PREPARED_SHA
                and sha(build / "prepared.hepta") == PREPARED_SHA
                and value.get("source_unchanged") is True
                and value.get("output_capacity") == 1048576 and value.get("workspace_bytes") == 1048576
                and len(data) == 1048576 and value.get("output_sha256") == hashlib.sha256(data).hexdigest())
    except (ValueError, OSError):
        return False


def main():
    started, own_cpu = time.perf_counter_ns(), time.process_time_ns()
    deadline = started + WALL_SECONDS * 1000000000
    child0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    os.umask(0o077)
    work = Path.cwd().resolve()
    evidence = work / "mem_direct_quarter_build_evidence"
    evidence.mkdir(mode=0o700)
    build_attempted = False
    report = {"schema": "hepta.mem.direct-quarter.cloud-build.v1", "wrapper_revision": 1, "status": "FAIL",
              "source_manifest_sha256": SOURCE_SHA, "render_receipt_sha256": RENDER_SHA,
              "resource_profile": "private-ml-cpu600-as16g-art96m-v1",
              "wrapper_wall_seconds": WALL_SECONDS, "automatic_retry": False,
              "application_f0_calls": 0, "new_core_generation": 0,
              "training_runs": 0, "model_calls": 0, "data_reads": 0}
    try:
        require(not STATIC_DRAFT_NOT_EXECUTABLE, "static unbound draft cannot execute")
        require(type(RENDER_SHA) is str and len(RENDER_SHA) == 64
                and type(PREPARED_SHA) is str and len(PREPARED_SHA) == 64,
                "actual rendered identity is not bound")
        require(sys.flags.optimize == 0 and sys.platform == "linux" and platform.machine() == "x86_64",
                "unoptimized Linux x86_64 required")
        tools = {}
        for name, selected in (("python", sys.executable), ("ld", shutil.which("ld")),
                               ("readelf", shutil.which("readelf")), ("objdump", shutil.which("objdump"))):
            require(selected is not None, "missing installed tool: " + name)
            path = Path(selected).resolve()
            tools[name] = {"path": str(path), "bytes": path.stat().st_size, "sha256": sha(path)}
        overrides = sorted(k for k in os.environ if k.startswith(("RUST", "CARGO_"))
                           or k in ("LD_PRELOAD", "LD_LIBRARY_PATH", "CC", "CXX", "AR",
                                    "CFLAGS", "CXXFLAGS", "LDFLAGS"))
        limits = {name: list(resource.getrlimit(getattr(resource, "RLIMIT_" + name)))
                  for name in ("CPU", "AS", "STACK", "FSIZE", "NOFILE", "CORE")}
        observation = {"tools": tools, "limits": limits, "python": sys.version,
                       "platform": platform.platform(), "affinity": sorted(os.sched_getaffinity(0)),
                       "nice": os.getpriority(os.PRIO_PROCESS, 0), "override_environment_keys_only": overrides,
                       "limits_modified_by_this_wrapper": False, "aggregate_cgroup_claim": False}
        document(evidence / "TOOL_OBSERVATION.json", observation)
        require(not overrides, "unreviewed build/loader overrides")
        require(limits["FSIZE"] == [4194304, 4194304] and limits["CORE"] == [0, 0],
                "specific CPU600 file/core limits differ")
        require(all(0 < x <= (16 << 30) for x in limits["AS"])
                and 0 < limits["CPU"][0] <= 550 and 0 < limits["CPU"][1] <= 560
                and all(32 <= x <= 64 for x in limits["NOFILE"])
                and len(observation["affinity"]) == 1 and observation["nice"] >= 15,
                "specific CPU600 observed resource profile differs")
        inputs = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
        require({p.name for p in inputs.iterdir()} == set(INPUTS) | {"ROOT_BUILD_GO_V1.json"},
                "exact four private inputs")
        originals = evidence / "original_inputs"
        originals.mkdir()
        contents = {}
        for name, (size, expected) in INPUTS.items():
            path = inputs / name
            raw = path.read_bytes()
            require(not path.is_symlink() and len(raw) == size and hashlib.sha256(raw).hexdigest() == expected,
                    "private original input differs: " + name)
            contents[name] = raw
            put(originals / name, raw)
        go = (inputs / "ROOT_BUILD_GO_V1.json").read_bytes()
        require(len(go) <= 16384, "root GO extent")
        approval = json.loads(go)
        require(approval["decision"] == "GO"
                and approval["request_id"] == "cell-fcf2-mem-direct-quarter-build-v1"
                and approval["wrapper_sha256"] == sha(Path(__file__))
                and approval["source_manifest_sha256"] == SOURCE_SHA
                and approval["render_receipt_sha256"] == RENDER_SHA
                and approval["stage"] == "build" and approval["compiler_f0_max"] == 1
                and approval["application_f0_max"] == 0, "root GO scope differs")
        put(originals / "ROOT_BUILD_GO_V1.json", go)
        report["root_go_sha256"] = hashlib.sha256(go).hexdigest()
        candidate, compiler, rendered = evidence / "candidate", evidence / "compiler", evidence / "rendered"
        extract(contents["CANDIDATE_SOURCE_V1.tar.gz"], candidate, 24, 2097152)
        extract(contents["ORIGINAL_B3_EXPORT_V1.tar.gz"], compiler, 256, 6291456)
        extract(contents["RENDER_ARTIFACT_V1.tar.gz"], rendered, 5, 2097152)
        manifest = candidate / "SOURCE_MANIFEST_V1.json"
        require(sha(manifest) == SOURCE_SHA and sha(rendered / "BUILD_RESULT.json") == RENDER_SHA,
                "source/render manifest differs")
        require(sha(rendered / "prepared.hepta") == PREPARED_SHA, "prepared Core differs")
        put(evidence / "CLOUD_WRAPPER.py", Path(__file__).read_bytes())
        cache_prefix = evidence / "empty-build-pycache-prefix"
        require(not cache_prefix.exists(), "fresh private import cache prefix")
        build = evidence / "build"
        argv = [tools["python"]["path"], "-I", "-S", "-B", "-X",
                "pycache_prefix=" + str(cache_prefix), str(candidate / "source/build_direct.py"),
                "--stage", "build", "--source-manifest", str(manifest),
                "--source-manifest-sha256", SOURCE_SHA,
                "--compiler-root", str(compiler / "compiler_source"),
                "--bootstrap", str(compiler / "compiler_bootstrap_round3/B3.image.bin"),
                "--recovery-receipt", str(compiler / "compiler_bootstrap_round3/RECOVERY_BUILD_RESULT.json"),
                "--render-directory", str(rendered), "--render-receipt-sha256", RENDER_SHA,
                "--linker", tools["ld"]["path"], "--linker-sha256", tools["ld"]["sha256"],
                "--output", str(build)]
        build_attempted = True
        command(argv, evidence, "BUILD", 120, deadline)
        result = json.loads((build / "BUILD_RESULT.json").read_bytes())
        require(result["status"] == "PASS" and result["source_manifest_sha256"] == SOURCE_SHA
                and result["compiler_f0_call_interval"] == [1, 1] and result["application_f0_calls"] == 0,
                "fixed build did not pass")
        library = Path(result["result"]["library"]["path"])
        require(library.is_relative_to(build) and not library.is_symlink()
                and sha(library) == result["result"]["library"]["sha256"], "actual library differs")
        library_bytes = library.read_bytes()
        require(library_bytes[:6] == b"\x7fELF\x02\x01"
                and int.from_bytes(library_bytes[16:18], "little") == 3
                and int.from_bytes(library_bytes[18:20], "little") == 62, "ELF64 x86_64 shared library required")
        command([tools["readelf"]["path"], "--wide", "--dynamic", str(library)],
                evidence, "READELF_DYNAMIC", 15, deadline)
        require("(NEEDED)" not in (evidence / "READELF_DYNAMIC.stdout").read_text(), "unexpected linked dependency")
        command([tools["objdump"]["path"], "-d", "--wide", str(build / "direct_quarter.o")],
                evidence, "OBJECT_DISASSEMBLY", 15, deadline)
        document(evidence / "FRAME_REVIEW_INPUT.json", {
            "status": "RECORDED_PENDING_ROOT_FRAME_AND_MAXIMUM_STACK_REVIEW",
            "object_sha256": sha(build / "direct_quarter.o"), "library_sha256": sha(library),
            "program_sha256": sha(rendered / "program.json"),
            "disassembly_sha256": sha(evidence / "OBJECT_DISASSEMBLY.stdout"),
            "objdump": tools["objdump"], "application_execution_authorized": False})
        require(all(sha(x["path"]) == x["sha256"] for x in tools.values()), "tool identity changed")
        require(all(sha(inputs / name) == expected for name, (_, expected) in INPUTS.items()), "input identity changed")
        require((inputs / "ROOT_BUILD_GO_V1.json").read_bytes() == go, "root GO changed")
        require(time.perf_counter_ns() < deadline, "original build wrapper deadline exceeded")
        report.update(status="PASS", build_result_sha256=sha(build / "BUILD_RESULT.json"),
                      library=result["result"]["library"], frame_gate="PENDING_READ_ONLY_REVIEW")
    except BaseException:
        report["error"] = traceback.format_exc()
    finally:
        child1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        build = evidence / "build"
        # A killed builder may leave a not-yet-marked B3 descendant. Absence is not zero.
        interval = [0, 1] if build_attempted or (build / "COMPILER_BEFORE_CALL").exists() else [0, 0]
        confirmed = confirmed_compiler_return(build)
        if confirmed:
            interval = [1, 1]
        report["build_command_attempted"] = build_attempted
        report["compiler_return_record_verified"] = confirmed
        report["abnormal_build_descendant_quiescence_claimed"] = False
        report.update(compiler_f0_call_interval=interval,
                      wall_ns_before_archive=time.perf_counter_ns() - started,
                      coordinator_cpu_ns_before_archive=time.process_time_ns() - own_cpu,
                      children_cpu_seconds=child1.ru_utime + child1.ru_stime - child0.ru_utime - child0.ru_stime,
                      coordinator_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                      child_max_individual_peak_rss_bytes=child1.ru_maxrss * 1024,
                      rss_scope="separate process peaks, not an exact simultaneous process-tree peak",
                      termination_scope="normal commands are waited; cancellation/timeout is not evidence of zero calls")
        document(evidence / "WRAPPER_RESULT_BEFORE_ARCHIVE.json", report)
        try:
            report["archive_scope"] = ("complete ended normal build originals" if report["status"] == "PASS"
                                       else "observed failure prefix only; descendant reconciliation remains external")
            archive = package(evidence, work)
            document(work / "MEM_DIRECT_QUARTER_BUILD_ARCHIVE.json", archive)
            report["archive"] = {key: archive[key] for key in ("bytes", "sha256", "parts")}
        except BaseException:
            report["status"] = "FAIL"
            report["packaging_error"] = traceback.format_exc()
        report["wall_ns_through_archive"] = time.perf_counter_ns() - started
        report["coordinator_cpu_ns_through_archive"] = time.process_time_ns() - own_cpu
        if time.perf_counter_ns() >= deadline:
            report["status"] = "FAIL"
            report["deadline_error"] = "original wrapper deadline exceeded"
        document(work / "MEM_DIRECT_QUARTER_BUILD_RESULT.json", report)
        observed = time.perf_counter_ns()
        timely = observed < deadline
        terminal = {"status": "PASS" if report["status"] == "PASS" and timely else "FAIL",
                    "original_deadline_ns": deadline, "observed_monotonic_ns": observed,
                    "result_sha256": sha(work / "MEM_DIRECT_QUARTER_BUILD_RESULT.json"),
                    "scope": "one post-report sample; terminal write/print/exit tail requires the authoritative cloud terminal"}
        document(work / "MEM_DIRECT_QUARTER_BUILD_TERMINAL.json", terminal)
        print(json.dumps({"status": terminal["status"], "compiler_f0_call_interval": interval,
                          "application_f0": 0, "result_sha256": terminal["result_sha256"]}), flush=True)
    return 0 if terminal["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
