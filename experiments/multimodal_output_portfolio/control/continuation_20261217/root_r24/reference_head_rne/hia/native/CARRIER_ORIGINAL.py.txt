"""Bounded independent portable-source HIA build and reference-head qualification."""
import base64, hashlib, json, os, re, stat, sys, time, zipfile
from pathlib import Path
START = time.monotonic()
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-hia-reference-head-native-v1")
RUST_BIN = Path("/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin")
SCOPE = "tools/research/hia_reference_head_rne_v1"
MAX_INPUT = 1024 * 1024
MAX_FILE = 2 * 1024 * 1024
LOG_LIMIT = 1024 * 1024
SPOOL_LIMIT = 16 * 1024 * 1024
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
def decode_payload(row):
    encoded = row["content"].encode()
    if row["encoding"] == "utf-8":
        body = encoded
    else:
        need(row["encoding"] == "base64" and pin(encoded) == expected(row["encoded_pin"]),
             "exact encoded input")
        body = base64.b64decode(encoded.rstrip(b"\n"), validate=True)
        need(base64.b64encode(body) + b"\n" == encoded, "canonical base64 input")
    need(len(body) <= MAX_FILE and pin(body) == expected(row), "whole decoded payload")
    return body

def source_state(arm):
    return [{"path": row["path"], **verify(ROOT / arm / row["path"], row)}
            for row in cfg["files"]]

def preserve_zip(files):
    archive = ROOT / "EVIDENCE.zip"
    need(not archive.exists() and not archive.is_symlink(), "fresh evidence archive")
    with archive.open("xb") as raw:
        with zipfile.ZipFile(raw, mode="w", compression=zipfile.ZIP_STORED,
                             allowZip64=False) as package:
            for row in files:
                need(time.monotonic() - START < PUBLICATION_SECONDS, "archive publication deadline")
                path = ROOT / row["path"]
                verify(path, row)
                info = zipfile.ZipInfo(row["path"], date_time=(2000, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_STORED
                info.external_attr = (stat.S_IFREG | 0o600) << 16
                count = 0
                with path.open("rb") as source, package.open(info, mode="w") as target:
                    for block in iter(lambda: source.read(1024 * 1024), b""):
                        count += len(block)
                        need(count <= row["bytes"] and raw.tell() <= 96 * 1024**2,
                             "bounded archive input and output")
                        target.write(block)
                need(count == row["bytes"], "complete archived entry")
                verify(path, row)
        raw.flush()
        os.fsync(raw.fileno())
    after = file_pin(archive, 96 * 1024**2)
    with zipfile.ZipFile(archive, mode="r") as package:
        entries = package.infolist()
        need([entry.filename for entry in entries] == [row["path"] for row in files],
             "complete archive inventory")
        for entry, row in zip(entries, files):
            need(entry.file_size == row["bytes"] and entry.compress_type == zipfile.ZIP_STORED,
                 "archive exact declared extents")
            digest = hashlib.sha256()
            count = 0
            with package.open(entry, mode="r") as source:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    count += len(block)
                    need(count <= row["bytes"], "bounded complete archive readback")
                    digest.update(block)
            need(count == row["bytes"] and digest.hexdigest() == row["sha256"],
                 "every archived byte read back identically")
    need(file_pin(archive, 96 * 1024**2) == after, "stable complete archive")
    return {"path": archive.name, **after, "entry_count": len(files),
            "all_entry_bytes_independently_read_back": True}

def no_selection():
    keys = sorted(key for key in os.environ if key.startswith("HEPTA_HIA_"))
    need(not keys, "portable source profile refuses every present HEPTA_HIA_* key")
    return {"all_HEPTA_HIA_keys_absent": True, "environment_modified": False}


def read_source_stage(path, maximum=900000):
    need(path.parent == ROOT.parent and path.parent.resolve() == path.parent,
         "exact existing task staging parent")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(descriptor)
        need(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid()
             and before.st_nlink == 1 and 0 < before.st_size <= maximum
             and stat.S_IMODE(before.st_mode) & 0o022 == 0,
             "ordinary owner-controlled source-only staging file")
        chunks, count = [], 0
        while count <= maximum:
            block = os.read(descriptor, min(65536, maximum + 1 - count))
            if not block:
                break
            chunks.append(block)
            count += len(block)
        after = os.fstat(descriptor)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(count == before.st_size and count <= maximum and
             tuple(getattr(before, key) for key in fields) ==
             tuple(getattr(after, key) for key in fields), "stable complete staging read")
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def compiler_state(manifest):
    compiler = ROOT / "compiler"
    expected_paths = {row["path"] for row in manifest["files"]}
    actual_paths = set()
    for directory, subdirs, names in os.walk(compiler, followlinks=False):
        need(len(subdirs) <= 2 and len(names) <= 300, "bounded fixed source tree")
        for name in subdirs:
            child = Path(directory) / name
            need(not child.is_symlink() and child.is_dir(), "ordinary source directories")
        for name in names:
            child = Path(directory) / name
            need(not child.is_symlink() and child.is_file(), "ordinary source files")
            actual_paths.add(child.relative_to(compiler).as_posix())
    need(actual_paths == expected_paths and len(actual_paths) == 298,
         "exact full package and four resource paths without cached bytecode")
    return [{"path": row["path"], **verify(compiler / row["path"], row)}
            for row in manifest["files"]]


def stage_compiler():
    manifest_raw = cfg["source_bundle"]["content"].encode()
    need(pin(manifest_raw) == expected(cfg["source_bundle"]) and
         pin(manifest_raw)["git_blob"] == "c5a8c4df472e4e08a14229b04f2ecec13e0ef585",
         "complete immutable official source bundle manifest")
    manifest = json.loads(manifest_raw)
    need(manifest["repository"] == "TrillionniumFoundation/Hepta" and
         manifest["commit"] == "722e00d07d10ecc9546f5f2ec8a0de9733781fb5" and
         manifest["root_tree"] == "1e0a5724aa072f1817ce860c976d14142a3a425e" and
         manifest["package_tree"] == "f9e8ceb5c948ffa3f8826b78f865b0a96def81c4" and
         manifest["source_files"] == 298 and manifest["source_bytes"] == 4543566 and
         len(manifest["packs"]) == 6, "fixed actual Git-source checkout denominator")
    write_new(ROOT / "COMPILER_MANIFEST.json", manifest_raw)
    expected_files = {row["path"]: row for row in manifest["files"]}
    need(len(expected_files) == 298, "unique source paths")
    seen = set()
    result["source_staging_inputs"] = []
    for index, row in enumerate(manifest["packs"]):
        remaining()
        name = "ndu-hia-reference-head-source-v1-part-" + str(index).zfill(2) + ".json"
        need(row["name"] == name, "fixed ordinal source-only staging filename")
        raw = read_source_stage(ROOT.parent / name)
        need(pin(raw) == expected(row), "whole source staging part")
        write_new(ROOT / "source-packs" / name, raw)
        pack = json.loads(raw)
        need(pack["schema"] == "hepta.hia.reference-source-pack.v1" and
             pack["repository"] == manifest["repository"] and
             pack["commit"] == manifest["commit"] and
             pack["root_tree"] == manifest["root_tree"] and
             pack["package_tree"] == manifest["package_tree"] and
             pack["part_index"] == index and pack["part_count"] == 6 and
             len(pack["files"]) == row["file_count"], "fixed complete source pack")
        for source in pack["files"]:
            path = source["path"]
            need(path in expected_files and path not in seen and source["mode"] == "100644"
                 and Path(path).as_posix() == path and not Path(path).is_absolute()
                 and ".." not in Path(path).parts and "\\" not in path,
                 "exact unmodified source path")
            body = source["content"].encode()
            need(pin(body) == expected(source) == expected(expected_files[path]),
                 "whole actual official source bytes")
            write_new(ROOT / "compiler" / path, body)
            seen.add(path)
        result["source_staging_inputs"].append({"name": name, **pin(raw)})
    need(seen == set(expected_files), "all 298 source files staged once")
    result["compiler_source_before"] = compiler_state(manifest)
    need(not (ROOT / "compiler" / "hepta" / "_data").exists() and
         read_regular(ROOT / "compiler" / "hepta" / "hia_default_native_pin.py") ==
         b'"""Build-derived native default pin; None is the portable source profile."""\n\nRELEASE_PIN = None\n',
         "actual unchanged official portable package, no installed owner impersonation")
    return manifest


os.umask(0o077)
need(len(sys.argv) == 2, "fixed complete input identity argument")
raw_input = sys.stdin.buffer.read(MAX_INPUT + 1)
need(len(raw_input) <= MAX_INPUT and pin(raw_input)["sha256"] == sys.argv[1], "whole input")
cfg = json.loads(raw_input)
need(cfg["schema"] == "hepta.hia.reference-head.native-input.v1" and cfg["root"] == str(ROOT),
     "fixed independent HIA native input")
need(cfg["profile"] == "hepta.head-rational-rne-binary32.hia-direct-portable.v1" and
     cfg["core_delivery"] == "90d37a46f009b368f8a69b9597bf5d5cc8fc5b5a" and
     cfg["native_call_source"] == "af6875dea600be1a919c562677b92c1bc4840369",
     "frozen new head/Core/caller protocol, no historical MKL or installed MCP qualification")
need(cfg["limits"] == {"work_seconds": 180, "publication_seconds": 200, "H_timeout_seconds": 210,
     "native_worker_wall_seconds": 140, "native_worker_cpu_seconds": 55,
     "child_cpu_soft": 60, "child_cpu_hard": 61, "memory_bytes": 536870912,
     "child_file_size": 16777216, "child_open_files": 256,
     "H_cpu_quota_percent": 100, "H_nice": 15}, "frozen bounded resource profile")
need(cfg["linker"] == "/usr/bin/ld", "explicit actual GNU linker entry")
need(not ROOT.exists() and not ROOT.is_symlink(), "fresh qualification output root")
need(ROOT.parent.is_dir() and ROOT.parent.resolve() == ROOT.parent, "ordinary existing task parent")
space = os.statvfs(ROOT.parent)
need(space.f_bavail * space.f_frsize >= 256 * 1024**2 and space.f_favail >= 2048,
     "bounded private output capacity")
ROOT.mkdir(mode=0o700)
(ROOT / "tmp").mkdir(mode=0o700)
(ROOT / "run").mkdir(mode=0o700)
os.environ.update(TMPDIR=str(ROOT / "tmp"), PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
                  PYTHONHASHSEED="0", PATH="/usr/bin:/bin", LC_ALL="C", UV_OFFLINE="1")
for key in list(os.environ):
    if key.startswith("GIT_") or key in ("RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                                        "RUSTUP_TOOLCHAIN", "RUSTUP_HOME", "CARGO_HOME"):
        del os.environ[key]
os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_REPLACE_OBJECTS="1",
                  GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",
                  GIT_AUTHOR_DATE="2000-01-01T00:00:00Z", GIT_COMMITTER_DATE="2000-01-01T00:00:00Z")
sys.dont_write_bytecode = True
import resource, signal, subprocess, traceback
need(sys.platform == "linux" and os.getuid() == os.geteuid() and os.geteuid() != 0, "ordinary Linux user")
need(hasattr(os, "WNOWAIT") and signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL,
     "default SIGCHLD and exclusive child waiter throughout qualification")
need(sys.flags.isolated == 1 and sys.flags.no_site == 1, "isolated no-site parent")
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
write_new(ROOT / "INPUT.json", raw_input)
commands, exit_code = [], 1
result = {"schema": "hepta.hia.reference-head.native-result.v1", "input": pin(raw_input),
          "commands": commands, "profile": cfg["profile"], "core_delivery": cfg["core_delivery"],
          "native_execution_complete": False, "five_methods_confirmed": False,
          "four_complete_responses_confirmed": False, "required_fmt_confirmed": False,
          "formatted_equal_tested": False, "formatted_sources_qualified": False,
          "ROOT_acceptance_pending": True, "old_mkl_uniform_bridge_closed": False,
          "installed_MCP_owner_qualified": False, "full_model_calls": 0,
          "training_calls": 0, "package_installs": 0,
          "scope": "One independent immutable portable-source HIA compiler checkout, official verified direct borrowed-byte build, five native methods and four full fixed-head responses."}

try:
    remaining()
    original_argv = sys.orig_argv
    need(original_argv.count("-c") == 1, "one actual complete carrier argument")
    actual_carrier = original_argv[original_argv.index("-c") + 1].encode()
    need(pin(actual_carrier) == expected(cfg["carrier_source"]), "actual carrier whole identity")
    write_new(ROOT / "CARRIER.py", actual_carrier)
    result["selection_before"] = no_selection()
    need(not os.environ.get("LD_PRELOAD") and not os.environ.get("LD_AUDIT"),
         "no inherited loader injection for this separate native profile")
    expected_names = ["reference_head.core.json", "native_calls.py", "build_and_call.py",
                      "PRIMITIVES.tsv", "ACTIVATIONS.tsv", "THETA0_IMAGE_HEAD.f32", "HEAD_CASES.json"]
    need([row["path"] for row in cfg["files"]] == [SCOPE + "/" + name for name in expected_names]
         and len(cfg["support"]) == 5, "exact seven new inputs and unchanged formatter support")
    for row in cfg["files"] + cfg["support"]:
        path = Path(row["path"])
        need(not path.is_absolute() and ".." not in path.parts and path.as_posix() == row["path"]
             and "\\" not in row["path"], "ordinary relative input path")
    decoded = {row["path"]: decode_payload(row) for row in cfg["files"]}
    need(pin(decoded[SCOPE + "/reference_head.core.json"])["git_blob"] ==
         "0b05c7c2eb272111f51ee3f93513be530f6726ec" and
         pin(decoded[SCOPE + "/native_calls.py"])["git_blob"] ==
         "af6875dea600be1a919c562677b92c1bc4840369",
         "unchanged independent functional Core and actual-call source")
    for row in cfg["support"]:
        need(pin(row["content"].encode()) == expected(row), "whole fixed formatter support")
    result["tools_before"] = {path: tool_state(path) for path in cfg["fixed_tools"]}
    need(result["tools_before"] == cfg["fixed_tools"], "accepted actual Python/Git/just/uv identities")
    need(Path(sys.executable).resolve() == Path(cfg["fixed_tools"]["/usr/bin/python3"]["resolved"]),
         "actual fixed interpreter")
    result["native_tools_before"] = {cfg["linker"]: tool_state(cfg["linker"])}
    for index, path in enumerate(list(cfg["fixed_tools"]) + [cfg["linker"]]):
        rc, out, err = capture("tool_version_" + str(index), [path, "--version"], ROOT, 10)
        need(rc == 0, "actual existing tool version, no installation")
        if path == cfg["linker"]:
            need(out.startswith(b"GNU ld "), "actual supported GNU ld, no driver substitution")
    manifest = stage_compiler()
    for row in cfg["support"]:
        write_new(ROOT / "original" / row["path"], row["content"].encode())
        write_new(ROOT / "after" / row["path"], row["content"].encode())
    git("init", "--quiet", "--template=", "--initial-branch=fixture")
    git("add", "--all")
    git("commit", "--quiet", "-m", "unchanged formatter support only")
    result["fixture_baseline_commit"] = git("rev-parse", "HEAD").decode().strip()
    result["fixture_baseline_tree"] = git("rev-parse", "HEAD^{tree}").decode().strip()
    need(git("status", "--porcelain=v1", "--untracked-files=all") == b"", "clean support baseline")
    for row in cfg["files"]:
        for arm in ("original", "after", "tested"):
            write_new(ROOT / arm / row["path"], decoded[row["path"]])
    result["source_before"] = source_state("after")
    need(source_state("original") == result["source_before"] == source_state("tested"),
         "all original and actual-tested inputs are exact copies")
    result["changed_before_tests"] = changed_paths()
    need(result["changed_before_tests"] == sorted(row["path"] for row in cfg["files"]),
         "exact seven source and fixture paths before execution")
    worker = ROOT / "tested" / SCOPE / "build_and_call.py"
    try:
        rc, out, err = capture(
            "actual_hia_build_and_calls",
            ["/usr/bin/python3", "-I", "-S", "-B", str(worker), str(ROOT),
             pin(raw_input)["sha256"], repr(START + WORK_SECONDS)],
            ROOT, cfg["limits"]["native_worker_wall_seconds"])
    finally:
        report_path = ROOT / "run" / "BUILD_CALL_RESULT.json"
        if report_path.exists() and not report_path.is_symlink():
            result["actual_worker_result"] = {
                "path": str(report_path.relative_to(ROOT)), **file_pin(report_path)}
    need(rc == 0, "actual HIA verifier/compiler/native worker exit")
    worker_result = json.loads(read_regular(report_path))
    need(worker_result["successful"] is True and worker_result["exit_code"] == 0 and
         all(worker_result[key] is True for key in
             ("verify_succeeded", "emit_succeeded", "compile_succeeded", "native_calls_succeeded")),
         "all actual HIA stages completed without fallback")
    need(worker_result["input"] == pin(raw_input) and
         worker_result["official_source_commit"] == manifest["commit"] and
         worker_result["installed_MCP_owner_qualified"] is False and
         worker_result["old_MKL_uniform_bridge_closed"] is False,
         "actual result retains independent-source and historical boundaries")
    calls = worker_result["call_result"]
    need(calls["tests_run"] == 5 and calls["successful"] is True and calls["native_executed"] is True
         and calls["counters"] == {"native_calls": 3184, "primitive_rows": 2580,
             "activation_rows": 583, "arithmetic_error_rows": 711, "head_cases": 4,
             "core_error_cases": 13, "abi_cases": 4}, "fixed actual native inventory")
    calls_record = json.loads(read_regular(ROOT / "run" / "NATIVE_CALLS.json"))
    need(calls_record["successful"] is True and calls_record["tests_run"] == 5 and
         calls_record["errors"] == calls_record["failures"] == calls_record["skipped"] == 0
         and calls_record["counters"] == calls["counters"],
         "whole five-method record, zero skipped or failed")
    compile_receipt = json.loads(read_regular(ROOT / "run" / "COMPILE.json"))
    actual_linker = result["native_tools_before"][cfg["linker"]]
    need(compile_receipt["toolchain"]["path"] == actual_linker["resolved"] and
         compile_receipt["toolchain"]["sha256"] == actual_linker["sha256"] and
         compile_receipt["toolchain"]["mode"] == "gnu-ld" and
         compile_receipt["claims"]["native_execution_qualified"] is False,
         "actual compiler receipt uses the observed linker and preserves pre-call status")
    result["five_methods_confirmed"] = True
    result["native_counters"] = calls["counters"]
    result["actual_head_responses"] = []
    cases = json.loads(decoded[SCOPE + "/HEAD_CASES.json"])
    need(len(cases) == 4, "four frozen head cases")
    for index, case in enumerate(cases):
        actual_path = ROOT / "run" / ("response-" + str(index) + ".bin")
        actual = read_regular(actual_path)
        expected_bytes = base64.b64decode(case["response_base64"].strip(), validate=True)
        need(actual == expected_bytes and len(actual) == 12292 and actual[:4] == b"HRO1"
             and pin(actual) == expected(case["response_pin"]),
             "complete actual HIA response equals independent exact oracle")
        result["actual_head_responses"].append({
            "case": case["name"], "path": str(actual_path.relative_to(ROOT)),
            **pin(actual), "all_bytes_equal": True})
    result["four_complete_responses_confirmed"] = True
    result["source_after_tests"] = source_state("after")
    need(result["source_after_tests"] == result["source_before"] == source_state("tested"),
         "actual native methods preserve tested source and input bytes")
    result["compiler_source_after_tests"] = compiler_state(manifest)
    need(result["compiler_source_after_tests"] == result["compiler_source_before"],
         "all actual compiler package and ABI bytes unchanged")
    need(changed_paths() == result["changed_before_tests"], "no native files enter the format fixture")
    formatter_env = {**os.environ, "PATH": str(RUST_BIN) + os.pathsep +
                     str(Path(cfg["formatter_uv"]).parent) + ":/usr/bin:/bin:/home/qian-qi/.cargo/bin"}
    try:
        rc, out, err = capture("required_fmt", ["/home/qian-qi/.cargo/bin/just", "fmt"],
                              ROOT / "after" / "codex-rs", 30, formatter_env)
        result["format_exit_code"] = rc
    finally:
        result["formatted_sources"] = [
            write_new(ROOT / "formatted" / row["path"], read_regular(ROOT / "after" / row["path"]))
            for row in cfg["files"]]
    need(rc == 0, "required actual just fmt exit")
    result["source_after_fmt"] = [
        {"path": row["path"], **file_pin(ROOT / "after" / row["path"])} for row in cfg["files"]]
    for row in cfg["files"][3:]:
        verify(ROOT / "after" / row["path"], row)
    need(changed_paths() == result["changed_before_tests"], "formatter preserves exact new path set")
    result["format_differences"] = []
    for index, row in enumerate(cfg["files"][:3]):
        before, after = ROOT / "tested" / row["path"], ROOT / "formatted" / row["path"]
        same = read_regular(before) == read_regular(after)
        label = "format_diff_" + str(index)
        rc, out, err = capture(label, ["/usr/bin/git", "--no-pager", "diff", "--no-index",
            "--no-color", "--no-ext-diff", "--no-textconv", "--src-prefix=tested/",
            "--dst-prefix=formatted/", str(before), str(after)], ROOT, 10)
        need(rc == (0 if same else 1) and (out == b"") == same,
             "complete actual source format diff and real exit distinction")
        result["format_differences"].append({
            "path": row["path"], "equal": same, "tested": file_pin(before),
            "formatted": file_pin(after), "full_diff": {"path": label + ".stdout", **pin(out)}})
    result["formatted_equal_tested"] = all(row["equal"] for row in result["format_differences"])
    result["formatted_source_status"] = (
        "BYTE_IDENTICAL_PENDING_ROOT_ACCEPTANCE" if result["formatted_equal_tested"]
        else "CHANGED_PENDING_COMPLETE_DELTA_REVIEW_AND_NEW_PIN_BINDING")
    result["formatted_sources_qualified"] = False
    result["required_fmt_confirmed"] = True
    result["format_scope"] = (
        "Actual repository just fmt runs only after the five native methods. Its frozen default "
        "selector excludes tools/research Python and has no HIA Core formatter; this is not a claim "
        "that these Python/Core files were formatter-selected. Complete postimages and diffs are "
        "retained. No test runs after fmt; changed source pins await separate complete delta review.")
    for row in cfg["support"]:
        verify(ROOT / "original" / row["path"], row)
        verify(ROOT / "after" / row["path"], row)
    need(source_state("original") == source_state("tested") == result["source_before"],
         "all actual-tested and original files retained unchanged")
    result["compiler_source_after_fmt"] = compiler_state(manifest)
    need(result["compiler_source_after_fmt"] == result["compiler_source_before"],
         "formatting does not alter the official compiler checkout")
    for row in manifest["packs"]:
        need(pin(read_source_stage(ROOT.parent / row["name"])) == expected(row),
             "source-only staging part unchanged across qualification")
    library = worker_result["library"]
    verify(ROOT / library["path"], library)
    result["selection_after"] = no_selection()
    result["tools_after"] = {path: tool_state(path) for path in cfg["fixed_tools"]}
    result["native_tools_after"] = {cfg["linker"]: tool_state(cfg["linker"])}
    need(result["tools_after"] == result["tools_before"] and
         result["native_tools_after"] == result["native_tools_before"],
         "actual compiler/interpreter/linker/format tools unchanged")
    remaining()
    result["native_execution_complete"], exit_code = True, 0
except BaseException as error:
    result["error"] = {"type": type(error).__name__, "message": str(error)}
    write_new(ROOT / "carrier.stderr", traceback.format_exc().encode())
finally:
    result["wall_seconds_before_publication"] = time.monotonic() - START
    if result["wall_seconds_before_publication"] > WORK_SECONDS:
        result["native_execution_complete"], exit_code = False, 1
    result["exit_code"] = exit_code
    result["reaped_children_cpu_seconds"] = (
        resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime +
        resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime)
    result["parent_cpu_seconds"] = time.process_time()
    result_pin = write_new(ROOT / "RESULT.json", canonical(result))
    published = [path for path in ROOT.iterdir() if path.is_file() and not path.is_symlink()]
    for directory in ("original", "after", "tested", "formatted", "run", "compiler", "source-packs"):
        folder = ROOT / directory
        if folder.exists():
            published += [path for path in folder.rglob("*") if path.is_file()
                          and not path.is_symlink() and ".git" not in path.relative_to(folder).parts]
    files = [{"path": str(path.relative_to(ROOT)), **file_pin(path, SPOOL_LIMIT)}
             for path in sorted(set(published))]
    total = sum(row["bytes"] for row in files)
    need(len(files) <= 768 and total <= 64 * 1024**2, "bounded complete evidence inventory")
    index = {
        "schema": "hepta.hia.reference-head.archive-index.v1", "files": files,
        "output_total_bytes": total, "native_execution_complete": result["native_execution_complete"],
        "formatted_sources_qualified": False,
        "scope": "All source packs, actual immutable compiler checkout, original/tested/formatted "
                 "head inputs, actual ELF/object/text, full responses and complete logs. Private "
                 "Git objects and temporary files are excluded; no claim that ROOT already copied "
                 "the binary/ZIP or reconstructed input copies."}
    index_pin = write_new(ROOT / "ARCHIVE_INDEX.json", canonical(index))
    archive_files = sorted(files + [{"path": "ARCHIVE_INDEX.json", **expected(index_pin)}],
                           key=lambda row: row["path"])
    archive = preserve_zip(archive_files)
    manifest = {
        "schema": "hepta.hia.reference-head.native-manifest.v1", "files": archive_files,
        "output_total_bytes": total + index_pin["bytes"], "archive": archive,
        "publication_wall_seconds": time.monotonic() - START,
        "native_execution_complete": result["native_execution_complete"],
        "formatted_sources_qualified": False, "ROOT_acceptance_pending": True,
        "capture_scope": "Unchanged qualified Linux exclusive-WNOWAIT capture. Complete spool "
                         "files retained; polling may briefly exceed the 1MiB disk threshold up "
                         "to the inherited 16MiB file limit; successful memory reads cap+1.",
        "not_a_filesystem_quota_or_strong_sandbox_claim": True,
        "installed_MCP_owner_qualified": False, "old_mkl_uniform_bridge_closed": False,
        "full_model_calls": 0, "training_calls": 0, "package_installs": 0}
    need(manifest["publication_wall_seconds"] <= PUBLICATION_SECONDS, "bounded publication")
    manifest_pin = write_new(ROOT / "MANIFEST.json", canonical(manifest))
    need(time.monotonic() - START <= PUBLICATION_SECONDS, "deadline after manifest fsync")
    print(json.dumps({"root": str(ROOT), "result": result_pin, "manifest": manifest_pin,
          "archive": archive, "native_execution_complete": result["native_execution_complete"],
          "formatted_sources_qualified": False, "installed_MCP_owner_qualified": False,
          "old_mkl_uniform_bridge_closed": False, "exit_code": exit_code}, sort_keys=True), flush=True)
    need(time.monotonic() - START <= PUBLICATION_SECONDS, "deadline after publication flush")
raise SystemExit(exit_code)
