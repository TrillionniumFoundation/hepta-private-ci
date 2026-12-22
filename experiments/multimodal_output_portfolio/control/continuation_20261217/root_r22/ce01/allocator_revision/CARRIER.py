"""Bounded CE01 native qualification of fixed22e9 actual source modules."""
import hashlib, json, os, re, stat, sys, time
from pathlib import Path
START = time.monotonic()
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r21-ce01-native-v3")
RUST_BIN = Path("/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin")
MAX_INPUT = 1024 * 1024
MAX_FILE = 2 * 1024 * 1024
LOG_LIMIT = 1024 * 1024
SPOOL_LIMIT = 16 * 1024 * 1024
COMPILER_MALLOC_CONF = "abort_conf:true,confirm_conf:true,narenas:1,retain:false"
WORK_SECONDS, PUBLICATION_SECONDS = 180, 200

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
need(cfg["schema"] == "hepta.R21.CE01.native-input.v1" and cfg["root"] == str(ROOT), "fixed input")
need(cfg["source_commit"] == "22e9f7df460818ba9aaeadd0e08961ca1e81abda" and
     cfg["source_tree"] == "092e11e2f82905aa9703c3b098e97b69be7d5b0f", "fixed audited snapshot")
need(cfg["limits"] == {"work_seconds": 180, "publication_seconds": 200, "H_timeout_seconds": 210,
     "child_wall_seconds": 30, "child_cpu_soft": 60, "child_cpu_hard": 61,
     "memory_bytes": 536870912, "child_file_size": 16777216, "child_open_files": 256,
     "H_cpu_quota_percent": 100, "H_nice": 15}, "fixed accepted resource profile")
need(cfg["compiler_allocator"] == {"environment_name": "MALLOC_CONF",
     "value": COMPILER_MALLOC_CONF, "remove_from_compiler_environment": ["_RJEM_MALLOC_CONF"],
     "scope": "existing_rustc_version_and_four_compile_invocations_only",
     "require_complete_confirmation_blocks": True,
     "source_diagnosis": "7d1bd11e54e0817e217d69f69c25b7ff60795db5"}, "fixed compiler allocator contract")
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
result = {"schema": "hepta.R21.CE01.native-result.v1", "input": pin(raw_input), "commands": commands,
          "source_commit": cfg["source_commit"], "source_delivery": cfg["source_delivery"],
          "product_gate_complete": False, "old4_confirmed": False, "old6_semantic_confirmed": False,
          "after10_confirmed": False, "formatted_equal_tested": False, "ROOT_acceptance_pending": True,
          "new_model_calls": 0, "package_installs": 0, "upstream_refs_changed": False,
          "scope": "Actual CE functions only; no model CLI, datasets, network, or training"}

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

def compiler_environment():
    environment = dict(os.environ)
    environment.pop("_RJEM_MALLOC_CONF", None)
    environment["MALLOC_CONF"] = COMPILER_MALLOC_CONF
    return environment

# BEGIN EXACT JEMALLOC CONFIRMATION HELPER
"""Strict bounded linear-scan parser for the fixed jemalloc e13ca startup confirmation grammar.
Source-only helper. This module does not execute a compiler or establish native CE success.
"""
JEMALLOC_EXPECTED_CONF = "abort_conf:true,confirm_conf:true,narenas:1,retain:false"
_JEMALLOC_REQUIRED = (("abort_conf", "true"), ("confirm_conf", "true"),
                      ("narenas", "1"), ("retain", "false"))
_JEMALLOC_LABELS = (
    "string specified via --with-malloc-conf",
    "string pointed to by the global variable malloc_conf",
    '"name" of the file referenced by the symbolic link named /etc/malloc.conf',
    "value of the environment variable MALLOC_CONF",
    "string pointed to by the global variable malloc_conf_2_conf_harder",
)
_JEMALLOC_HEADER = b"<jemalloc>: malloc_conf #"
_JEMALLOC_OPTION = b"<jemalloc>: -- Set conf value: "
_JEMALLOC_KEY_FIRST = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_"
_JEMALLOC_KEY_REST = _JEMALLOC_KEY_FIRST + b"0123456789"


def parse_jemalloc_confirmation(raw):
    """Accept only complete sequential five-source startup blocks with the fixed settings.

    Other compiler diagnostics are allowed outside blocks. Every allocator-prefixed
    line must match this grammar; unknown allocator warnings and partial/interleaved
    blocks fail. Full original stderr remains the caller's evidence, never this summary.
    """
    if type(raw) is not bytes or len(raw) > 1024 * 1024 or b"\0" in raw:
        raise ValueError("jemalloc_confirmation_invalid_whole_log")
    required = dict(_JEMALLOC_REQUIRED)
    effective = {}
    environment_sets = []
    source, next_source, blocks, sources, settings = 0, 1, 0, 0, 0
    for line in raw.splitlines(keepends=True):
        if b"<jemalloc>:" not in line:
            if source != 0:
                raise ValueError("jemalloc_confirmation_interrupted_startup")
            continue
        if not line.startswith(b"<jemalloc>:") or not line.endswith(b"\n"):
            raise ValueError("jemalloc_confirmation_malformed_or_truncated_line")
        body = line[:-1]
        if body.startswith(_JEMALLOC_HEADER):
            tail = body[len(_JEMALLOC_HEADER):]
            if not tail or tail[0] not in b"12345":
                raise ValueError("jemalloc_confirmation_source_order_or_label")
            ordinal = tail[0] - ord("0")
            prefix = (_JEMALLOC_HEADER + str(ordinal).encode("ascii") + b" (" +
                      _JEMALLOC_LABELS[ordinal - 1].encode("ascii") + b'): "')
            if (ordinal != next_source or not body.startswith(prefix) or len(body) <= len(prefix) or
                    not body.endswith(b'"')):
                raise ValueError("jemalloc_confirmation_source_order_or_label")
            value_raw = body[len(prefix):-1]
            if any(byte < 32 or byte > 126 for byte in value_raw):
                raise ValueError("jemalloc_confirmation_nonprintable_source")
            value = value_raw.decode("ascii")
            if ordinal == 1:
                effective = {}
                environment_sets = []
            if ordinal == 4 and value != JEMALLOC_EXPECTED_CONF:
                raise ValueError("jemalloc_confirmation_environment_source_mismatch")
            sources += 1
            if ordinal == 5:
                if value != "":
                    raise ValueError("jemalloc_confirmation_later_source_nonempty")
                if environment_sets != list(_JEMALLOC_REQUIRED) or effective != required:
                    raise ValueError("jemalloc_confirmation_effective_options_mismatch")
                blocks += 1
                source, next_source = 0, 1
            else:
                source, next_source = ordinal, ordinal + 1
            continue
        if not body.startswith(_JEMALLOC_OPTION) or source == 0:
            raise ValueError("jemalloc_confirmation_unknown_or_outside_option")
        key_raw, separator, value_raw = body[len(_JEMALLOC_OPTION):].partition(b":")
        if (not separator or not key_raw or key_raw[0] not in _JEMALLOC_KEY_FIRST or
                any(byte not in _JEMALLOC_KEY_REST for byte in key_raw) or
                any(byte < 32 or byte > 126 for byte in value_raw)):
            raise ValueError("jemalloc_confirmation_option_grammar")
        key, value = key_raw.decode("ascii"), value_raw.decode("ascii")
        if source == 4:
            index = len(environment_sets)
            if index >= len(_JEMALLOC_REQUIRED) or (key, value) != _JEMALLOC_REQUIRED[index]:
                raise ValueError("jemalloc_confirmation_environment_option_sequence")
            environment_sets.append((key, value))
        if key in required:
            effective[key] = value
        settings += 1
    if source != 0 or blocks == 0:
        raise ValueError("jemalloc_confirmation_missing_or_incomplete_startup")
    return {
        "schema": "CE01.jemalloc-confirmation.v1",
        "complete_startup_blocks": blocks,
        "source_records": sources,
        "option_records": settings,
        "required_effective_options": required,
        "every_environment_source_exact": True,
        "every_later_source_explicitly_empty": True,
        "raw_stderr_bytes": len(raw),
        "compiler_success_or_memory_fit_inferred": False,
    }
# END EXACT JEMALLOC CONFIRMATION HELPER

def qualify_allocator_parser(actual_carrier):
    helper = cfg["allocator_parser"]["content"].encode()
    need(pin(helper) == expected(cfg["allocator_parser"]) and
         pin(helper)["git_blob"] == "0a5fc28b1db8a9a2e6c138f3f0912f0710747dc1" and
         actual_carrier.count(helper) == 1, "exact inline allocator helper")
    need(COMPILER_MALLOC_CONF == JEMALLOC_EXPECTED_CONF, "same fixed allocator literal")
    write_new(ROOT / "JEMALLOC_CONFIRMATION.py", helper)
    raw = cfg["allocator_fixtures"]["content"].encode()
    need(pin(raw) == expected(cfg["allocator_fixtures"]) and
         pin(raw)["git_blob"] == "c74d1dee2189ed04891674e6187d4e0cc3263f49",
         "exact complete allocator fixtures")
    write_new(ROOT / "JEMALLOC_CONFIRMATION_FIXTURES.json", raw)
    fixture = json.loads(raw)
    need(fixture["schema"] == "CE01.jemalloc-confirmation-fixtures.v1" and
         fixture["source_pin"] == pin(helper) and fixture["literal_MALLOC_CONF"] == COMPILER_MALLOC_CONF,
         "fixture source and literal binding")
    cases = fixture["cases"]
    need(len(cases) == fixture["case_count"] == 35 and
         len({case["name"] for case in cases}) == 35 and
         fixture["positive_count"] == 4 and fixture["negative_count"] == 31,
         "all fixed allocator cases")
    rows, accepted, rejected = [], 0, 0
    for case in cases:
        remaining()
        kind = case["input_kind"]
        if kind == "ascii_text":
            value = case["raw_text"].encode("ascii")
        elif kind == "python_str":
            value = case["raw_text"]
            need(type(value) is str, "actual str rejection input")
        else:
            need(kind == "repeat_ascii" and case["character"] == "x" and
                 case["repeat"] == 1048577, "fixed over-limit fixture")
            value = case["character"].encode("ascii") * case["repeat"]
        if "input_pin" in case:
            need(type(value) is bytes and pin(value) == case["input_pin"], "whole fixture input identity")
        record = {"name": case["name"], "input_kind": kind, "expected_pass": case["expected_pass"]}
        try:
            observed = parse_jemalloc_confirmation(value)
        except ValueError as error:
            need(case["expected_pass"] is False, "positive allocator fixture rejected")
            rejected += 1
            record.update(passed=True, rejected_with="ValueError", message=str(error))
        else:
            need(case["expected_pass"] is True, "negative allocator fixture accepted")
            required = {"abort_conf": "true", "confirm_conf": "true", "narenas": "1", "retain": "false"}
            need(observed == {"schema": "CE01.jemalloc-confirmation.v1",
                 "complete_startup_blocks": case["expected_blocks"],
                 "source_records": 5 * case["expected_blocks"], "option_records": case["expected_options"],
                 "required_effective_options": required, "every_environment_source_exact": True,
                 "every_later_source_explicitly_empty": True, "raw_stderr_bytes": len(value),
                 "compiler_success_or_memory_fit_inferred": False}, "complete positive parser summary")
            accepted += 1
            record.update(passed=True, summary=observed)
        rows.append(record)
    need((accepted, rejected) == (4, 31), "four positive and thirty-one negative allocator fixtures")
    report = {"schema": "CE01.jemalloc-native-parser-fixture-qualification.v1",
              "source": pin(helper), "fixtures": pin(raw), "cases": len(rows),
              "positive_passes": accepted, "negative_ValueError_rejections": rejected,
              "all_passed": True, "CE_methods_counted": 0, "compiler_fit_proven": False, "rows": rows}
    result["allocator_parser_fixture_qualification"] = report
    write_new(ROOT / "ALLOCATOR_PARSER_FIXTURES.RESULT.json", canonical(report))

def record_compiler_configuration(label, stderr):
    record = parse_jemalloc_confirmation(stderr)
    result.setdefault("compiler_allocator_confirmations", []).append(
        {"label": label, "stderr": {"path": label + ".stderr", **pin(stderr)}, **record})

def compile_rust(arm, suite):
    binary = ROOT / "bin" / (arm + "-" + suite["name"])
    binary.parent.mkdir(mode=0o700, exist_ok=True)
    argv = [str(RUST_BIN / "rustc"), "--edition=2021", "--test", "-C", "debuginfo=0",
            "-C", "opt-level=0", "-C", "codegen-units=1", "-C", "linker=/usr/bin/cc",
            "-C", "link-arg=-Wl,--threads=1",
            str(ROOT / arm / suite["source"]), "-o", str(binary)]
    label = "compile_" + arm + "_" + suite["name"]
    rc, out, err = capture(label, argv, ROOT / arm, 30, compiler_environment())
    record_compiler_configuration(label, err)
    need(rc == 0, "actual Rust test crate compile")
    before = file_pin(binary, SPOOL_LIMIT)
    rc, out, err = capture("list_" + arm + "_" + suite["name"],
                          [str(binary), "--list", "--format", "terse"], ROOT / arm, 10)
    ids = re.findall(r"^(.+): test$", out.decode(), flags=re.MULTILINE)
    need(rc == 0 and sorted(ids) == sorted(suite["tests"]) and len(ids) == len(set(ids)),
         "exact named real Rust test collection")
    result.setdefault("rust_binaries", []).append({"arm": arm, "suite": suite["name"],
        "path": str(binary.relative_to(ROOT)), **before, "collected_ids": ids})
    return binary

def run_rust(arm, spec, binaries, ordinal):
    label = "rust_" + arm + "_" + str(ordinal).zfill(2)
    rc, out, err = capture(label, [str(binaries[spec["suite"]]), "--exact", spec["id"],
                          "--nocapture", "--test-threads=1", "--color", "never"], ROOT / arm, 10)
    text = out.decode()
    matches = re.findall(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; "
                         r"(\d+) ignored; (\d+) measured; (\d+) filtered out;", text, flags=re.MULTILINE)
    need(len(matches) == 1, "one real Rust harness summary")
    status, passed, failed, ignored, measured, filtered = matches[0]
    counts = tuple(map(int, (passed, failed, ignored, measured)))
    negative = arm == "control" and spec["negative"]
    need(rc == (101 if negative else 0) and counts == ((0, 1, 0, 0) if negative else (1, 0, 0, 0)),
         "actual Rust exit and exactly one non-skipped named test")
    need(re.search(r"^test " + re.escape(spec["id"]) + r" \.\.\. " +
                   ("FAILED" if negative else "ok") + r"$", text, flags=re.MULTILINE) is not None,
         "actual selected Rust test line")
    if negative:
        witness = err.decode()
        need(spec["sentinel"] in witness and "panicked at" in witness and spec["id"] in witness,
             "old Rust counterexample has required semantic panic")
    record = {"arm": arm, "id": spec["id"], "suite": spec["suite"], "label": label,
              "negative": negative, "actual_exit_code": rc, "summary": matches[0],
              "sentinel_confirmed": negative}
    result.setdefault("rust_tests", []).append(record)
    return record

def run_python(label):
    arm = "after" if label == "after" else "control"
    rc, out, err = capture("python_" + label,
        ["/usr/bin/python3", "-I", "-B", str(ROOT / "WORKER.py"), label, pin(raw_input)["sha256"]],
        ROOT / arm, 15)
    report = json.loads(read_regular(ROOT / ("python_" + label + ".RESULT.json")))
    ids = cfg["python_plans"][label]["tests"]
    need(rc == report["worker_exit_code"] == (1 if label == "old_negative" else 0), "actual Python exit")
    need(report["phase"] == label and report["arm"] == arm and report["input_sha256"] ==
         pin(raw_input)["sha256"] and report["python_version"] == sys.version, "Python worker binding")
    need(report["requested_ids"] == ids and report["collected_ids"] == cfg["python_all_ids"]
         and report["testsRun"] == len(ids), "exact Python collection and count")
    events = report["events"]
    need([e["id"] for e in events if e["event"] == "start"] == ids and
         [e["id"] for e in events if e["event"] == "stop"] == ids, "all Python tests entered and stopped")
    need(report["skips"] == report["expected_failures"] == report["unexpected_successes"] == 0,
         "no skipped or expected failures")
    subtests = [e for e in events if e["event"] == "subtest"]
    if label == "old_negative":
        failures = [e for e in events if e["event"] == "failure"]
        need(not report["wasSuccessful"] and report["successes"] == 0 and report["failures"] == 2
             and report["errors"] == 4 and not [e for e in events if e["event"] == "error"],
             "two assertion failures and only four expected saved-metric subtest errors")
        need([e["id"] for e in failures] == ids[:2], "exact Audit failure IDs")
        for event, sentinel in zip(failures, cfg["python_failure_sentinels"], strict=True):
            need(event["exception_type"] == "AssertionError" and sentinel in event["exception_message"],
                 "Audit CE semantic assertion")
        need(len(subtests) == 4 and [e["parameters"] for e in subtests] ==
             [{"shift": value} for value in cfg["shifts"]], "four exact finite shifts")
        for event in subtests:
            need(event["id"] == ids[2] and not event["successful"] and
                 event["exception_type"] == "ValueError" and event["exception_message"] == "saved CE mismatch"
                 and "feedback_parent.py" in event["traceback"] and "_saved_metrics" in event["traceback"],
                 "old saved-metric call reached exact semantic mismatch")
    else:
        need(report["wasSuccessful"] and report["failures"] == report["errors"] == 0 and
             report["successes"] == len(ids), "all selected actual Python tests passed")
        need([e["id"] for e in events if e["event"] == "success"] == ids, "all exact success IDs")
        need(len(subtests) == (4 if label == "after" else 0) and
             all(e["successful"] for e in subtests), "complete successful saved-metric subtests")
    result["python_" + label] = report
    return report

try:
    remaining()
    need(len(cfg["baseline_sources"]) == 19 and len(cfg["support"]) == 5 and len(cfg["payloads"]) == 8,
         "exact minimal source/support/payload counts")
    for row in cfg["baseline_sources"] + cfg["support"] + cfg["payloads"]:
        path = Path(row["path"])
        need(not path.is_absolute() and ".." not in path.parts and path.as_posix() == row["path"]
             and "\\" not in row["path"], "ordinary relative source path")
        need(pin(row["content"].encode()) == expected(row), "input source pin")
    result["tools_before"] = {path: tool_state(path) for path in cfg["fixed_tools"]}
    need(result["tools_before"] == cfg["fixed_tools"], "accepted Python/Git/just/uv identities")
    need(Path(sys.executable).resolve() == Path(cfg["fixed_tools"]["/usr/bin/python3"]["resolved"]),
         "actual fixed parent interpreter")
    additional = [str(RUST_BIN / "rustc"), str(RUST_BIN / "rustfmt"), "/usr/bin/cc"]
    result["compile_tools_before"] = {path: tool_state(path) for path in additional}
    need(all(result["compile_tools_before"][str(RUST_BIN / name)]["resolved"] == str(RUST_BIN / name)
             for name in ("rustc", "rustfmt")), "installed direct compiler and formatter, no rustup shim")
    original_argv = sys.orig_argv
    need(original_argv.count("-c") == 1, "one actual carrier argument")
    actual_carrier = original_argv[original_argv.index("-c") + 1].encode()
    need(pin(actual_carrier) == expected(cfg["carrier_source"]), "actual carrier self identity")
    write_new(ROOT / "CARRIER.py", actual_carrier)
    qualify_allocator_parser(actual_carrier)
    for i, path in enumerate(list(cfg["fixed_tools"]) + additional):
        compiler = path == str(RUST_BIN / "rustc")
        rc, out, err = capture("tool_version_" + str(i), [path, "--version"], ROOT, 10,
                              compiler_environment() if compiler else None)
        if compiler:
            record_compiler_configuration("tool_version_" + str(i), err)
        need(rc == 0, "existing tool version; never install or auto-download")
        if path == str(RUST_BIN / "rustc"):
            need(out.startswith(b"rustc 1.96.0 "), "pinned repository compiler release")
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
    git("commit", "--quiet", "-m", "exact fixed22e9 CE dependency and formatter subset")
    result["fixture_baseline_commit"] = git("rev-parse", "HEAD").decode().strip()
    result["fixture_baseline_tree"] = git("rev-parse", "HEAD^{tree}").decode().strip()
    need(git("status", "--porcelain=v1", "--untracked-files=all") == b"", "clean private fixture baseline")
    for row in cfg["payloads"]:
        apply("after", row)
        if row["new"]:
            apply("control", row)
    hook = cfg["control_test_hook"]
    old_target = next(r for r in cfg["baseline_sources"] if r["path"] == hook["path"])
    need(hook["content"] == old_target["content"] + cfg["test_hook_suffix"],
         "old actual target function body unchanged; test wiring suffix only")
    apply("control", hook)
    result["source_before"] = {arm: source_state(arm) for arm in ("control", "after")}
    for arm in ("control", "after"):
        for row in cfg["expected_sources"][arm]:
            if row["path"].endswith(".py"):
                compile(read_regular(ROOT / arm / row["path"]), row["path"], "exec", dont_inherit=True)
    result["changed_before_tests"] = changed_paths()
    need(result["changed_before_tests"] == sorted(r["path"] for r in cfg["payloads"]), "exact eight changes")
    compiled = {arm: {s["name"]: compile_rust(arm, s) for s in cfg["rust_suites"]}
                for arm in ("control", "after")}
    expected_confirmations = ["tool_version_" + str(len(cfg["fixed_tools"]))] + [
        "compile_" + arm + "_" + suite["name"]
        for arm in ("control", "after") for suite in cfg["rust_suites"]]
    need([row["label"] for row in result["compiler_allocator_confirmations"]] == expected_confirmations
         and len(expected_confirmations) == 5, "all five complete compiler allocator admissions")
    positives = [s for s in cfg["rust_tests"] if not s["negative"]]
    negatives = [s for s in cfg["rust_tests"] if s["negative"]]
    need(len(positives) == 2 and len(negatives) == 3, "frozen Rust2/3 methods")
    for i, spec in enumerate(positives):
        run_rust("control", spec, compiled["control"], i)
    run_python("old_positive")
    result["old4_confirmed"] = True
    for i, spec in enumerate(negatives, 2):
        run_rust("control", spec, compiled["control"], i)
    run_python("old_negative")
    result["old6_semantic_confirmed"] = True
    for i, spec in enumerate(cfg["rust_tests"]):
        run_rust("after", spec, compiled["after"], i)
    run_python("after")
    result["after10_confirmed"] = True
    result["after_tests"] = {arm: source_state(arm) for arm in ("control", "after")}
    need(result["after_tests"] == result["source_before"], "native tests preserve actual source bytes")
    need(changed_paths() == result["changed_before_tests"], "no test-generated source paths")
    formatter_env = {**os.environ, "PATH": str(RUST_BIN) + os.pathsep +
                     str(Path(cfg["formatter_uv"]).parent) + ":/usr/bin:/bin:/home/qian-qi/.cargo/bin"}
    try:
        rc, out, err = capture("required_fmt", ["/home/qian-qi/.cargo/bin/just", "fmt"],
                              ROOT / "after" / "codex-rs", 30, formatter_env)
        result["format_exit_code"] = rc
    finally:
        result["formatted_sources"] = [write_new(ROOT / "formatted" / r["path"],
            read_regular(ROOT / "after" / r["path"])) for r in cfg["payloads"]]
    need(rc == 0, "required actual just fmt exit")
    result["after_fmt"] = {arm: source_state(arm) for arm in ("control", "after")}
    need(result["after_fmt"] == result["after_tests"], "formatter preserves all tested bytes; no retest")
    need(changed_paths() == result["changed_before_tests"], "formatter preserves exact changed paths")
    result["formatted_equal_tested"] = True
    result["format_scope"] = "Actual default just fmt selects the four changed Rust paths; tools Python is outside configured Python formatter scope."
    for row in cfg["baseline_sources"] + cfg["support"]:
        verify(ROOT / "original" / row["path"], row)
    for row in cfg["support"]:
        verify(ROOT / "after" / row["path"], row)
    for record in result["rust_binaries"]:
        verify(ROOT / record["path"], record)
    result["tools_after"] = {path: tool_state(path) for path in cfg["fixed_tools"]}
    result["compile_tools_after"] = {path: tool_state(path) for path in additional}
    need(result["tools_after"] == result["tools_before"] and
         result["compile_tools_after"] == result["compile_tools_before"], "actual tools unchanged")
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
    for directory in ("original", "control", "after", "formatted", "bin"):
        folder = ROOT / directory
        if folder.exists():
            published += [p for p in folder.rglob("*") if p.is_file() and
                          ".git" not in p.relative_to(folder).parts]
    files = [{"path": str(p.relative_to(ROOT)), **file_pin(p, SPOOL_LIMIT)}
             for p in sorted(set(published))]
    manifest = {"schema": "hepta.R21.CE01.native-manifest.v1", "files": files,
        "output_total_bytes": sum(r["bytes"] for r in files),
        "publication_wall_seconds": time.monotonic() - START,
        "product_gate_complete": result["product_gate_complete"], "prepublication_only": True,
        "originals": "All fixed input sources, exact control/after files, binaries, test reports, and full log files retained; private Git objects and compiler temporaries are outside the evidence manifest.",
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
