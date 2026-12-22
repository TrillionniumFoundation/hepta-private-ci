"""Bounded actual builder ownership qualification; tiny Python children, no Rust/model."""
import hashlib, json, math, os, re, stat, sys, time
from pathlib import Path
START = time.monotonic()
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r23-builder-ownership-native-v2")
MAX_INPUT = 1024 * 1024
MAX_FILE = 2 * 1024 * 1024
LOG_LIMIT = 1024 * 1024
SPOOL_LIMIT = 16 * 1024 * 1024
WORK_SECONDS, PUBLICATION_SECONDS = 80, 95

def need(condition, message):
    if not condition:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def expected(row):
    return {key: row[key] for key in ("bytes", "sha256", "git_blob")}

def canonical(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()

def remaining():
    left = WORK_SECONDS - (time.monotonic() - START)
    need(left > 0, "fixed total work deadline")
    return left

def file_pin(path, limit=64 * 1024 * 1024):
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_size <= limit,
         "ordinary bounded file " + str(path))
    digest = hashlib.sha256()
    git_digest = hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0")
    count = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            count += len(block)
            need(count <= limit, "streamed file bound")
            digest.update(block)
            git_digest.update(block)
    after = path.lstat()
    need(count == before.st_size and
         (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable whole file")
    return {"bytes": count, "sha256": digest.hexdigest(), "git_blob": git_digest.hexdigest()}

def read_regular(path, limit=MAX_FILE):
    before = file_pin(path, limit)
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    need(len(raw) <= limit and pin(raw) == before, "complete bounded read")
    return raw

def verify(path, row):
    actual = file_pin(path)
    need(actual == expected(row), "fixed file identity " + str(path))
    return actual

def write_new(path, raw):
    need(ROOT in path.parents and len(raw) <= MAX_FILE, "private bounded output")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(read_regular(path) == raw, "whole output readback")
    return {"path": str(path.relative_to(ROOT)), **pin(raw)}

os.umask(0o077)
need(len(sys.argv) == 2, "fixed input identity argument")
raw_input = sys.stdin.buffer.read(MAX_INPUT + 1)
need(len(raw_input) <= MAX_INPUT and pin(raw_input)["sha256"] == sys.argv[1], "whole input")
cfg = json.loads(raw_input)
need(cfg["schema"] == "hepta.R23.BUILD_PROCESS_OWNERSHIP_01.native-input.v1" and cfg["root"] == str(ROOT), "fixed input")
need(cfg["source_commit"] == "22e9f7df460818ba9aaeadd0e08961ca1e81abda" and
     cfg["source_tree"] == "092e11e2f82905aa9703c3b098e97b69be7d5b0f", "fixed audited snapshot")
need(cfg["limits"] == {"work_seconds": 80, "publication_seconds": 95, "H_timeout_seconds": 100,
     "child_wall_seconds": 30, "child_cpu_soft": 60, "child_cpu_hard": 61,
     "memory_bytes": 536870912, "child_file_size": 16777216, "child_open_files": 256,
     "H_cpu_quota_percent": 100, "H_nice": 15}, "fixed accepted resource profile")
need(not ROOT.exists() and not ROOT.is_symlink(), "fresh output root")
need(ROOT.parent.is_dir() and ROOT.parent.resolve() == ROOT.parent, "ordinary task parent")
space = os.statvfs(ROOT.parent)
need(space.f_bavail * space.f_frsize >= 256 * 1024**2 and space.f_favail >= 1024,
     "private output capacity")
ROOT.mkdir(mode=0o700)
(ROOT / "tmp").mkdir(mode=0o700)
os.environ.update(TMPDIR=str(ROOT / "tmp"), PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
                  PYTHONHASHSEED="0", PATH="/usr/bin:/bin", LC_ALL="C", UV_OFFLINE="1")
for key in list(os.environ):
    if key.startswith("GIT_") or key in ("RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                                        "RUSTUP_TOOLCHAIN", "RUSTUP_HOME", "CARGO_HOME"):
        del os.environ[key]
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[key] = "1"
os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_REPLACE_OBJECTS="1",
                  GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",
                  GIT_AUTHOR_DATE="2000-01-01T00:00:00Z", GIT_COMMITTER_DATE="2000-01-01T00:00:00Z")
sys.dont_write_bytecode = True
import resource, signal, subprocess, traceback
need(sys.platform == "linux" and os.getuid() == os.geteuid() and os.geteuid() != 0, "ordinary Linux user")
need(hasattr(os, "WNOWAIT") and signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL,
     "exclusive child waiter with default SIGCHLD")
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
write_new(ROOT / "INPUT.json", raw_input)
commands, exit_code = [], 1
result = {"schema": "hepta.R23.BUILD_PROCESS_OWNERSHIP_01.native-result.v1", "input": pin(raw_input), "commands": commands,
          "source_commit": cfg["source_commit"], "source_delivery": cfg["source_delivery"],
          "product_gate_complete": False, "old2_methods_confirmed": False,
          "old2_semantic_methods_confirmed": False, "after4_methods_confirmed": False, "formatted_equal_tested": False, "ROOT_acceptance_pending": True,
          "new_model_calls": 0, "package_installs": 0, "upstream_refs_changed": False,
          "scope": "Real complete builder helpers with tiny Python child controls and explicit kernel/Popen mocks; no Rust/model, PID reuse or timeout experiment"}

def tool_state(path):
    requested = Path(path)
    resolved = requested.resolve(strict=True)
    info = resolved.stat()
    need(stat.S_ISREG(info.st_mode) and os.access(resolved, os.X_OK), "ordinary executable")
    return {"requested": str(requested), "resolved": str(resolved), "mode": stat.S_IMODE(info.st_mode),
            "uid": info.st_uid, "gid": info.st_gid, **file_pin(resolved)}

def child_limits():
    for name, soft, hard in (("RLIMIT_AS", 536870912, 536870912), ("RLIMIT_CPU", 60, 61),
                            ("RLIMIT_FSIZE", SPOOL_LIMIT, SPOOL_LIMIT), ("RLIMIT_NOFILE", 256, 256),
                            ("RLIMIT_CORE", 0, 0)):
        index = getattr(resource, name)
        old_soft, old_hard = resource.getrlimit(index)
        hard = hard if old_hard == resource.RLIM_INFINITY else min(hard, old_hard)
        soft = min(soft, hard)
        if old_soft != resource.RLIM_INFINITY:
            soft = min(soft, old_soft)
        resource.setrlimit(index, (soft, hard))

def capture(label, argv, cwd, timeout=30, environment=None):
    remaining()
    started, process, owned = time.monotonic(), None, True
    outpath, errpath = ROOT / (label + ".stdout"), ROOT / (label + ".stderr")
    row = {"label": label, "argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
           "timed_out": False, "output_limit_exceeded": False, "issue": None, "returncode": None}
    commands.append(row)
    with outpath.open("xb") as out, errpath.open("xb") as err:
        try:
            process = subprocess.Popen(argv, cwd=cwd, env=os.environ if environment is None else environment,
                stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True, preexec_fn=child_limits)
            deadline = min(START + WORK_SECONDS, started + timeout)
            while True:
                ended = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                if any(os.fstat(stream.fileno()).st_size > LOG_LIMIT for stream in (out, err)):
                    row["output_limit_exceeded"] = True
                    break
                if ended is not None:
                    break
                if time.monotonic() >= deadline:
                    row["timed_out"] = True
                    break
                time.sleep(0.01)
        except ChildProcessError as error:
            owned = False
            row["issue"] = {"type": type(error).__name__, "message": str(error)}
        except Exception as error:
            row["issue"] = {"type": type(error).__name__, "message": str(error)}
        finally:
            if process is not None and owned:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                row["returncode"] = process.wait(timeout=3)
    row["wall_seconds"] = time.monotonic() - started
    row["stdout"] = {"path": outpath.name, **file_pin(outpath, SPOOL_LIMIT)}
    row["stderr"] = {"path": errpath.name, **file_pin(errpath, SPOOL_LIMIT)}
    need(not row["issue"] and not row["timed_out"] and not row["output_limit_exceeded"],
         "complete bounded command " + label)
    remaining()
    return row["returncode"], read_regular(outpath, LOG_LIMIT), read_regular(errpath, LOG_LIMIT)

def git(*args):
    argv = ["/usr/bin/git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
            "-c", "core.autocrlf=false", "-c", "core.fsmonitor=false", "-c", "maintenance.auto=false",
            "-c", "gc.auto=0", "-c", "user.name=Hepta Native Fixture",
            "-c", "user.email=native-fixture@example.invalid", "-C", str(ROOT / "after"), *args]
    rc, out, err = capture("git_" + str(len(commands)).zfill(3), argv, ROOT, 15)
    need(rc == 0, "private fixture Git command")
    return out

def changed_paths():
    changed = git("diff", "--name-only", "--no-renames", "-z", "HEAD", "--").split(b"\0")
    new = git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0")
    return sorted(value.decode() for value in set(changed + new) if value)

def source_state(arm):
    return [{"path": row["path"], **verify(ROOT / arm / row["path"], row)}
            for row in cfg["expected_sources"][arm]]

def apply(arm, row):
    path = ROOT / arm / row["path"]
    if row["new"]:
        need(not path.exists() and not path.is_symlink(), "new path absent")
    else:
        verify(path, row["before"])
    body = row["content"].encode()
    need(pin(body) == expected(row), "fixed complete payload")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb" if row["new"] else "wb") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    verify(path, row)

def run_python(label):
    arm = "after" if label == "after" else "control"
    rc, out, err = capture("python_" + label,
        ["/usr/bin/python3", "-I", "-B", str(ROOT / "WORKER.py"), label, pin(raw_input)["sha256"]],
        ROOT / arm, 30)
    report = json.loads(read_regular(ROOT / ("python_" + label + ".RESULT.json")))
    ids = cfg["python_plans"][label]["tests"]
    need(rc == report["worker_exit_code"] == (1 if label == "old_negative" else 0),
         "actual Python exit, not launch/timeout failure")
    need(report["schema"] == "hepta.R23.BUILD_PROCESS_OWNERSHIP_01.python-worker.v1" and
         report["phase"] == label and report["arm"] == arm and
         report["input_sha256"] == pin(raw_input)["sha256"] and report["python_version"] == sys.version,
         "actual worker binding")
    need(report["requested_ids"] == ids and report["collected_ids"] == cfg["python_all_ids"] and
         report["testsRun"] == len(ids), "exact four-method collection and selected count")
    for field, relative in (("test_module_origin", cfg["python_module"]),
                            ("actual_builder_origin", cfg["builder_module"])):
        row = next(r for r in cfg["expected_sources"][arm] if r["path"] == relative)
        need(report[field] == {"path": str(ROOT / arm / relative), **expected(row)},
             "actual complete module origin")
    observation_path = ROOT / ("python_" + label + ".OBSERVATIONS.json")
    observations = json.loads(read_regular(observation_path))
    need(report["observation_record"] == {"path": observation_path.name, **file_pin(observation_path)} and
         report["lifecycle_observations"] == observations and
         observations["schema"] == "hepta.builder-ownership.lifecycle-observations.v1" and
         observations["actual_builder_origin"] == report["actual_builder_origin"] and
         observations["Rust_compiler_executions"] == observations["model_executions"] == 0,
         "whole observations and explicit no-Rust/model scope")
    events = report["events"]
    need([e["id"] for e in events if e["event"] == "start"] == ids and
         [e["id"] for e in events if e["event"] == "stop"] == ids,
         "every selected actual method entered and stopped")
    need(report["skips"] == report["expected_failures"] == report["unexpected_successes"] == 0 and
         not [e for e in events if e["event"] in ("subtest", "error")],
         "no skips, unrelated errors or substituted subtests")
    failures = [e for e in events if e["event"] == "failure"]
    if label == "old_negative":
        need(not report["wasSuccessful"] and report["successes"] == 0 and
             report["failures"] == 2 and report["errors"] == 0 and
             [e["id"] for e in failures] == ids, "exact two old semantic method failures")
        for event in failures:
            need(event["exception_type"] == "AssertionError" and
                 cfg["failure_sentinels"][event["id"]] in event["exception_message"] and
                 event["id"].rsplit(".", 1)[-1] in event["traceback"],
                 "old real function reached its specified semantic witness")
    else:
        need(report["wasSuccessful"] and report["failures"] == report["errors"] == 0 and
             report["successes"] == len(ids) and not failures and
             [e["id"] for e in events if e["event"] == "success"] == ids,
             "all selected real-function methods passed")
    compile_rows = observations["compile_calls"]
    wanted_cases = [cfg["compile_case_by_test"][test_id] for test_id in ids
                    if test_id in cfg["compile_case_by_test"]]
    need([row["case"] for row in compile_rows] == wanted_cases and
         len(compile_rows) == {"old_positive": 2, "old_negative": 1, "after": 3}[label],
         "all exact complete-helper invocations")
    need(observations["actual_child_calls"] == {"old_positive": 2, "old_negative": 0, "after": 2}[label],
         "only four real tiny Python children across three phases")
    fixtures, attempts = [], {}
    for row in compile_rows:
        case = row["case"]
        directory = Path("fixtures") / label / case
        synthetic = case == "nondefault_sigchld"
        command = ["synthetic-no-spawn"] if synthetic else [
            sys.executable, "-I", "-B", "-c",
            "print('compiler fixture')" if case == "zero_exit" else "raise SystemExit(23)"]
        need(row["command"] == command and row["source"] == str(directory) and
             row["actual_child"] is (not synthetic) and row["explicit_Popen_mock"] is synthetic,
             "exact tiny child or explicit Popen-mock scope")
        record = row["record"]
        need(type(record) is dict and len(record["commands"]) == 1, "one complete command receipt")
        attempt = record["commands"][0]
        need(attempt["argv"] == command and attempt["cwd"] == str(ROOT / directory) and
             attempt["kind"] == "compile_only" and attempt["timeout_seconds"] == 180,
             "original helper command and timeout unchanged")
        need(math.isfinite(attempt["wall_seconds"]) and attempt["wall_seconds"] >= 0 and
             math.isfinite(attempt["cpu_seconds"]) and attempt["cpu_seconds"] >= 0,
             "finite original helper accounting")
        receipt = ROOT / directory / "BUILD_RECEIPT.json"
        need(json.loads(read_regular(receipt, 65536)) == record, "parent reread whole physical actual receipt")
        rejected = synthetic and label == "after"
        files = [directory / "BUILD_RECEIPT.json"]
        if rejected:
            need(attempt["started"] is False and attempt["status"] == "not_started" and
                 attempt["exit_code_known"] is False and attempt["exit_code"] is None and
                 attempt["termination"] is None and attempt["cpu_seconds"] == 0.0 and
                 row["error_type"] == "RuntimeError" and
                 row["error_message"] == "compiler cleanup requires default SIGCHLD and exclusive child ownership",
                 "actual default-SIGCHLD guard refused before Popen")
        else:
            code = 0 if case == "zero_exit" else 23
            need(attempt["started"] is True and attempt["status"] == "returned" and
                 attempt["exit_code_known"] is True and attempt["exit_code"] == code,
                 "actual return0/23 or explicit old mock status retained")
            need((row["error_type"], row["error_message"]) ==
                 ((None, None) if code == 0 else ("RuntimeError", "native compilation failed; logs and source retained")),
                 "original helper return or nonzero error preserved")
            expected_stdout = b"compiler fixture\n" if case == "zero_exit" else b""
            for name, body in (("BUILD_STDOUT.log", expected_stdout), ("BUILD_STDERR.log", b"")):
                relative = directory / name
                need(read_regular(ROOT / relative, 65536) == body, "whole actual tiny-child log")
                files.append(relative)
            if label == "after":
                termination = attempt["termination"]
                need(termination["termination_confirmed"] is True and
                     termination["process_group_absent"] is True and
                     termination["leader_exit_code"] == code and
                     termination["process_group_id"] == attempt["pid"] == attempt["process_group_id"] and
                     termination["signals"] == ["SIGTERM", "SIGKILL"],
                     "actual normal-path owned cleanup and original exit preserved")
            else:
                need(attempt["termination"] is None, "old normal path skipped cleanup as originally implemented")
        pinned = [{"path": str(path), **file_pin(ROOT / path, 65536)} for path in files]
        need(row["files"] == pinned, "parent independently pins every retained physical helper file")
        fixtures.extend(pinned)
        attempts[case] = attempt
    stops = observations["stop_calls"]
    need(len(stops) == {"old_positive": 0, "old_negative": 1, "after": 3}[label],
         "normal and explicit mocked stop helper entries counted separately")
    for index, row in enumerate(stops):
        mocked = label == "old_negative" or index == 2
        need(row["explicit_kernel_and_child_mock"] is mocked and row["entry_returncode"] is None,
             "only explicit ownership mock or still-owned real leader")
        if mocked:
            need(row["pid"] == 424242 and row["command"] == ["synthetic-no-spawn"] and
                 row["final_returncode"] == 0, "fixed safe completed-child kernel mock")
            if label == "old_negative":
                need(row["returned"] is False and row["receipt"] is None and
                     row["error_type"] == "AssertionError" and
                     "BUILD-PROCESS-OWNERSHIP-01 mutating group signal after leader reap" in row["error_message"],
                     "old exact post-reap mutating-signal witness from safe mock")
            else:
                need(row["returned"] is True and row["error_type"] is None and row["error_message"] is None and
                     row["receipt"] == {"process_group_id": 424242, "signals": ["SIGTERM", "SIGKILL"],
                        "termination_confirmed": True, "leader_exit_code": 0, "process_group_absent": True},
                     "repaired safe mock mutates only before its unique reap")
        else:
            case = "zero_exit" if index == 0 else "nonzero_exit"
            attempt = attempts[case]
            need(type(row["pid"]) is int and row["pid"] > 1 and row["pid"] == attempt["pid"] and
                 row["command"] == attempt["argv"] and row["returned"] is True and
                 row["error_type"] is None and row["error_message"] is None and
                 row["receipt"] == attempt["termination"] and row["final_returncode"] == attempt["exit_code"],
                 "actual child cleanup receipt is independently observed once")
    actual_files = sorted(str(path.relative_to(ROOT))
                          for path in (ROOT / "fixtures" / label).rglob("*") if path.is_file())
    need(actual_files == sorted(row["path"] for row in fixtures) and
         len(fixtures) == {"old_positive": 6, "old_negative": 3, "after": 7}[label],
         "complete physical fixture inventory; pre-spawn rejection creates no child logs")
    result["fixture_files_" + label] = fixtures
    result["python_" + label] = report
    return report


try:
    remaining()
    need(len(cfg["baseline_sources"]) == 1 and len(cfg["support"]) == 5 and len(cfg["payloads"]) == 2,
         "exact builder source, two candidate/test payloads and five formatter support files")
    need(cfg["baseline_sources"][0]["path"] == cfg["builder_module"],
         "one actual complete builder source")
    for row in cfg["baseline_sources"] + cfg["support"] + cfg["payloads"]:
        path = Path(row["path"])
        need(not path.is_absolute() and ".." not in path.parts and path.as_posix() == row["path"]
             and "\\" not in row["path"], "ordinary relative source path")
        need(pin(row["content"].encode()) == expected(row), "input source pin")
    result["tools_before"] = {path: tool_state(path) for path in cfg["fixed_tools"]}
    need(result["tools_before"] == cfg["fixed_tools"], "accepted Python/Git/just/uv identities")
    need(Path(sys.executable).resolve() == Path(cfg["fixed_tools"]["/usr/bin/python3"]["resolved"]),
         "actual fixed parent interpreter")
    for i, path in enumerate(cfg["fixed_tools"]):
        rc, out, err = capture("tool_version_" + str(i), [path, "--version"], ROOT, 10)
        need(rc == 0, "existing tool version; never install or auto-download")
    original_argv = sys.orig_argv
    need(original_argv.count("-c") == 1, "one actual carrier argument")
    actual_carrier = original_argv[original_argv.index("-c") + 1].encode()
    need(pin(actual_carrier) == expected(cfg["carrier_source"]), "actual carrier self identity")
    write_new(ROOT / "CARRIER.py", actual_carrier)
    worker = cfg["worker"]["content"].encode()
    need(pin(worker) == expected(cfg["worker"]), "worker source identity")
    compile(worker, "WORKER.py", "exec", dont_inherit=True)
    write_new(ROOT / "WORKER.py", worker)
    for row in cfg["baseline_sources"] + cfg["support"]:
        write_new(ROOT / "original" / row["path"], row["content"].encode())
    for arm in ("control", "after"):
        for row in cfg["baseline_sources"]:
            write_new(ROOT / arm / row["path"], row["content"].encode())
    for row in cfg["support"]:
        write_new(ROOT / "after" / row["path"], row["content"].encode())
    git("init", "--quiet", "--template=", "--initial-branch=fixture")
    git("add", "--all")
    git("commit", "--quiet", "-m", "exact fixed22e9 builder-ownership source and formatter subset")
    result["fixture_baseline_commit"] = git("rev-parse", "HEAD").decode().strip()
    result["fixture_baseline_tree"] = git("rev-parse", "HEAD^{tree}").decode().strip()
    need(git("status", "--porcelain=v1", "--untracked-files=all") == b"", "clean private fixture baseline")
    for row in cfg["payloads"]:
        apply("after", row)
        if row["new"]:
            apply("control", row)
    result["source_before"] = {arm: source_state(arm) for arm in ("control", "after")}
    for arm in ("control", "after"):
        need(len(cfg["expected_sources"][arm]) == 2, "one complete builder plus real-function tests")
        for row in cfg["expected_sources"][arm]:
            need(row["path"].endswith(".py"), "only pinned Python sources")
            compile(read_regular(ROOT / arm / row["path"]), row["path"], "exec", dont_inherit=True)
    result["changed_before_tests"] = changed_paths()
    need(result["changed_before_tests"] == sorted(r["path"] for r in cfg["payloads"]), "exact two changes")
    run_python("old_positive")
    result["old2_methods_confirmed"] = True
    run_python("old_negative")
    result["old2_semantic_methods_confirmed"] = True
    run_python("after")
    result["after4_methods_confirmed"] = True
    phases = [result["python_" + label]["lifecycle_observations"]
              for label in ("old_positive", "old_negative", "after")]
    result["actual_compile_helper_invocations"] = sum(len(row["compile_calls"]) for row in phases)
    result["actual_stop_helper_invocations"] = sum(len(row["stop_calls"]) for row in phases)
    result["real_tiny_Python_children"] = sum(row["actual_child_calls"] for row in phases)
    result["mocked_stop_invocations"] = sum(item["explicit_kernel_and_child_mock"]
        for row in phases for item in row["stop_calls"])
    need((result["actual_compile_helper_invocations"], result["actual_stop_helper_invocations"],
          result["real_tiny_Python_children"], result["mocked_stop_invocations"]) == (6, 4, 4, 2),
         "complete helper accounting; no Rust or PID-reuse execution")
    result["after_tests"] = {arm: source_state(arm) for arm in ("control", "after")}
    need(result["after_tests"] == result["source_before"], "native tests preserve every actual source byte")
    need(changed_paths() == result["changed_before_tests"], "no test-generated source paths")
    formatter_env = {**os.environ, "PATH": str(Path(cfg["formatter_uv"]).parent) +
                     ":/usr/bin:/bin:/home/qian-qi/.cargo/bin"}
    try:
        rc, out, err = capture("required_fmt", ["/home/qian-qi/.cargo/bin/just", "fmt"],
                              ROOT / "after" / "codex-rs", 30, formatter_env)
        result["format_exit_code"] = rc
    finally:
        result["formatted_sources"] = [write_new(ROOT / "formatted" / r["path"],
            read_regular(ROOT / "after" / r["path"])) for r in cfg["payloads"]]
    need(rc == 0, "required actual just fmt exit")
    need(out.splitlines() == [b"No changed files need formatting. Use --all for a full repository check."],
         "original formatter selector explicitly excludes tools/hcsn Python; no full-Python-format claim")
    result["after_fmt"] = {arm: source_state(arm) for arm in ("control", "after")}
    need(result["after_fmt"] == result["after_tests"], "formatter preserves all tested bytes; no retest")
    need(changed_paths() == result["changed_before_tests"], "formatter preserves exact changed paths")
    result["formatted_equal_tested"] = True
    result["format_scope"] = "Actual original just fmt selected zero formatters because both changed files are tools/hcsn Python. No Python formatting success is inferred from this selector."
    for row in cfg["baseline_sources"] + cfg["support"]:
        verify(ROOT / "original" / row["path"], row)
    for row in cfg["support"]:
        verify(ROOT / "after" / row["path"], row)
    result["tools_after"] = {path: tool_state(path) for path in cfg["fixed_tools"]}
    need(result["tools_after"] == result["tools_before"], "actual tools unchanged")
    remaining()
    result["product_gate_complete"], exit_code = True, 0
except BaseException as error:
    result["error"] = {"type": type(error).__name__, "message": str(error)}
    write_new(ROOT / "carrier.stderr", traceback.format_exc().encode())
finally:
    result["wall_seconds_before_publication"] = time.monotonic() - START
    if result["wall_seconds_before_publication"] > WORK_SECONDS:
        result["product_gate_complete"], exit_code = False, 1
    result["exit_code"] = exit_code
    result["reaped_children_cpu_seconds"] = (resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime +
                                            resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime)
    result["parent_cpu_seconds"] = time.process_time()
    result_pin = write_new(ROOT / "RESULT.json", canonical(result))
    published = [p for p in ROOT.iterdir() if p.is_file() and not p.is_symlink()]
    for directory in ("original", "control", "after", "formatted", "fixtures"):
        folder = ROOT / directory
        if folder.exists():
            published += [p for p in folder.rglob("*") if p.is_file() and
                          ".git" not in p.relative_to(folder).parts]
    files = [{"path": str(p.relative_to(ROOT)), **file_pin(p, SPOOL_LIMIT)}
             for p in sorted(set(published))]
    manifest = {"schema": "hepta.R23.BUILD_PROCESS_OWNERSHIP_01.native-manifest.v1", "files": files,
        "output_total_bytes": sum(r["bytes"] for r in files),
        "publication_wall_seconds": time.monotonic() - START,
        "product_gate_complete": result["product_gate_complete"], "prepublication_only": True,
        "originals": "All fixed input sources, exact control/after files, every actual helper fixture receipt/log and phase observation/test report, formatted copies and full log files retained; private Git objects are outside the evidence manifest.",
        "capture_scope": "Linux exclusive WNOWAIT leader ownership; complete spool files retained. 1MiB polling threshold may briefly overshoot on disk up to inherited16MiB per-file hard limit; successful parent reads use cap+1.",
        "not_a_filesystem_quota_or_strong_sandbox_claim": True}
    need(len(files) <= 256 and manifest["output_total_bytes"] <= 96 * 1024**2, "bounded complete evidence")
    need(manifest["publication_wall_seconds"] <= PUBLICATION_SECONDS, "bounded publication")
    manifest_pin = write_new(ROOT / "MANIFEST.json", canonical(manifest))
    need(time.monotonic() - START <= PUBLICATION_SECONDS, "deadline after manifest fsync")
    print(json.dumps({"root": str(ROOT), "result": result_pin, "manifest": manifest_pin,
          "product_gate_complete": result["product_gate_complete"], "exit_code": exit_code},
          sort_keys=True), flush=True)
    need(time.monotonic() - START <= PUBLICATION_SECONDS, "deadline after publication flush")
raise SystemExit(exit_code)
