"""Bounded parameter-request qualification with the actual production Rust types and libraries."""
import hashlib, json, os, re, stat, sys, time
from pathlib import Path
START = time.monotonic()
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r24-parameter-request-bounds-native-v3")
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
need(cfg["schema"] == "hepta.R24.parameter-bounds.native-input.v1" and cfg["root"] == str(ROOT), "fixed input")
need(cfg["source_commit"] == "7ff191b22cbbb1a225e378a3d4968d091da2c286" and
     cfg["source_tree"] == "305e79baa6a93d02994bd404fead984f2d701ae1", "fixed audited snapshot")
need(cfg["limits"] == {"work_seconds": 180, "publication_seconds": 200, "H_timeout_seconds": 210,
     "child_wall_seconds": 30, "child_cpu_soft": 60, "child_cpu_hard": 61,
     "child_address_space_bytes": 1073741824, "H_memory_max_bytes": 536870912,
     "child_file_size": 16777216, "child_open_files": 256,
     "H_cpu_quota_percent": 100, "H_nice": 15}, "fixed accepted resource profile")
need(cfg["compiler_allocator"] == {"environment_name": "MALLOC_CONF",
     "value": COMPILER_MALLOC_CONF, "remove_from_compiler_environment": ["_RJEM_MALLOC_CONF"],
     "scope": "rustc_version_and_two_real_module_compiles;offline_Cargo_inherits_configuration",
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
result = {"schema": "hepta.R24.parameter-bounds.native-result.v1", "input": pin(raw_input), "commands": commands,
          "source_commit": cfg["source_commit"], "source_delivery": cfg["source_delivery"],
          "product_gate_complete": False, "old1_confirmed": False, "old2_semantic_confirmed": False,
          "after3_confirmed": False, "formatted_equal_tested": False, "ROOT_acceptance_pending": True,
          "new_model_calls": 0, "package_installs": 0, "upstream_refs_changed": False,
          "scope": "Actual target module using full production types and ProposalWindowV2; offline real dependencies; no stubs, model CLI, datasets or training"}

def tool_state(path):
    requested = Path(path)
    resolved = requested.resolve(strict=True)
    info = resolved.stat()
    need(stat.S_ISREG(info.st_mode) and os.access(resolved, os.X_OK), "ordinary executable")
    return {"requested": str(requested), "resolved": str(resolved), "mode": stat.S_IMODE(info.st_mode),
            "uid": info.st_uid, "gid": info.st_gid, **file_pin(resolved)}

def child_limits():
    for name, soft, hard in (("RLIMIT_AS", 1073741824, 1073741824), ("RLIMIT_CPU", 60, 61),
                            ("RLIMIT_FSIZE", SPOOL_LIMIT, SPOOL_LIMIT), ("RLIMIT_NOFILE", 256, 256),
                            ("RLIMIT_CORE", 0, 0)):
        index = getattr(resource, name)
        old_soft, old_hard = resource.getrlimit(index)
        hard = hard if old_hard == resource.RLIM_INFINITY else min(hard, old_hard)
        soft = min(soft, hard)
        if old_soft != resource.RLIM_INFINITY:
            soft = min(soft, old_soft)
        resource.setrlimit(index, (soft, hard))

def memory_observation():
    return {"schema": "hepta.parameter-bounds.linux-memory-observation.v1",
            "parent_maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "reaped_children_maxrss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
            "parent_rlimit_as_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
            "scope": "Linux cumulative largest reaped child and parent peak RSS in KiB; not a per-command peak, process-tree sum, virtual-memory usage, or measured cgroup peak."}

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
    row["memory_observation"] = memory_observation()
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

def bind_qualified_allocator_parser(actual_carrier):
    helper = cfg["allocator_parser"]["content"].encode()
    need(pin(helper) == expected(cfg["allocator_parser"]) and
         pin(helper)["git_blob"] == "0a5fc28b1db8a9a2e6c138f3f0912f0710747dc1" and
         actual_carrier.count(helper) == 1, "exact unchanged qualified allocator helper")
    need(COMPILER_MALLOC_CONF == JEMALLOC_EXPECTED_CONF, "same fixed allocator literal")
    prior = cfg["allocator_prior_qualification"]
    need(prior["source"] == pin(helper) and
         prior["qualified_native_result"] == {
             "bytes": 141799,
             "sha256": "8f8362f5e397bcf278bf1c00aa851a0fc5433827f1a782b9a718e97b86c5c3e9",
             "git_blob": "3454097111a091bbf881a2d7d21824c6026bdb4b"} and
         prior["qualified_native_peer"] == "72b70773da9e4f7ca535e6bc7812cdfeccce1731" and
         prior["qualified_interpreter"] == cfg["fixed_tools"]["/usr/bin/python3"] and
         (prior["cases"], prior["positive_passes"], prior["negative_ValueError_rejections"]) == (35, 4, 31)
         and prior["all_passed"] is True, "complete inherited actual parser qualification")
    write_new(ROOT / "JEMALLOC_CONFIRMATION.py", helper)
    result["allocator_parser_reused_qualification"] = {
        "source": pin(helper), "prior": prior, "fixture_cases_rerun": 0, "parameter_bounds_methods_counted": 0,
        "scope": "Exact prior-qualified parser/interpreter reused; every new compiler stderr is still parsed."}

def record_compiler_configuration(label, stderr):
    record = parse_jemalloc_confirmation(stderr)
    result.setdefault("compiler_allocator_confirmations", []).append(
        {"label": label, "stderr": {"path": label + ".stderr", **pin(stderr)}, **record})

def dependency_environment():
    environment = compiler_environment()
    environment.update(CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0", CARGO_BUILD_JOBS="1",
        CARGO_TARGET_DIR=str(ROOT / "cargo-target"), CARGO_TERM_COLOR="never",
        CARGO_TERM_PROGRESS_WHEN="never", RUSTC=str(RUST_BIN / "rustc"),
        RUSTDOC=str(RUST_BIN / "rustdoc"),
        RUSTC_WRAPPER=str(ROOT / "CARGO_RUSTC_WRAPPER.py"), RUSTC_WORKSPACE_WRAPPER="",
        CARGO_PROFILE_DEV_DEBUG="0", CARGO_PROFILE_DEV_INCREMENTAL="false",
        CARGO_PROFILE_DEV_CODEGEN_UNITS="1",
        CARGO_ENCODED_RUSTFLAGS="\x1f".join(["-C", "debuginfo=0", "-C", "opt-level=0",
            "-C", "codegen-units=1", "-C", "linker=/usr/bin/cc",
            "-C", "link-arg=-Wl,--threads=1"]))
    return environment

def dependency_source_state():
    return [{"path": row["path"], **verify(ROOT / "dependency_workspace" / row["path"], row)}
            for row in cfg["dependency_sources"] + [cfg["dependency_workspace_manifest"]]]

def verify_registry_archive(package, allowed):
    import io, tarfile
    remaining()
    home = Path("/home/qian-qi/.cargo")
    registry = home / "registry"
    manifest = Path(package["manifest_path"])
    source = manifest.parent
    need(source.name == package["name"] + "-" + package["version"] and
         source.parent.parent == registry / "src" and
         source.resolve() == source and manifest.resolve() == manifest,
         "ordinary original Cargo registry source, not a substitute")
    archive = registry / "cache" / source.parent.name / (source.name + ".crate")
    raw = read_regular(archive, SPOOL_LIMIT)
    need(pin(raw)["sha256"] == allowed["checksum"], "original Cargo.lock release archive checksum")
    all_members, records, total = set(), [], 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        for index, member in enumerate(tar):
            remaining()
            need(index < 4096 and not member.issym() and not member.islnk(),
                 "bounded ordinary original release members")
            parts = Path(member.name).parts
            need(parts and parts[0] == source.name and not Path(member.name).is_absolute()
                 and ".." not in parts and "\\" not in member.name,
                 "release member remains in its own source package")
            relative = Path(*parts[1:])
            if member.isdir():
                continue
            need(member.isfile() and relative.parts and relative.as_posix() not in all_members,
                 "unique ordinary release source file")
            all_members.add(relative.as_posix())
            need(0 <= member.size <= MAX_FILE, "bounded release source member")
            total += member.size
            need(total <= 32 * 1024 * 1024, "bounded expanded release source")
            stream = tar.extractfile(member)
            need(stream is not None, "actual release source stream")
            with stream:
                body = stream.read(MAX_FILE + 1)
            need(len(body) == member.size, "whole release source member")
            path = source / relative
            need(path.resolve().is_relative_to(source), "source cache file cannot escape package")
            actual = file_pin(path, MAX_FILE)
            need(actual == pin(body), "existing compiled dependency source equals original release")
            records.append({"relative": relative.as_posix(), **actual})
    actual_files = set()
    for index, path in enumerate(source.rglob("*")):
        remaining()
        need(index < 8192 and not path.is_symlink(), "bounded ordinary dependency source inventory")
        if path.is_file():
            actual_files.add(path.relative_to(source).as_posix())
    need(actual_files - all_members <= {".cargo-checksum.json", ".cargo-ok"},
         "no extra compiled source or build script in dependency cache")
    return {"name": package["name"], "version": package["version"], "source": package["source"],
            "archive_path": str(archive), "archive": pin(raw), "source_root": str(source),
            "source_files": records, "source_total_bytes": total,
            "no_fetch_or_install": True}

def prepare_actual_dependencies():
    import tomllib
    workspace = ROOT / "dependency_workspace" / "codex-rs"
    cargo = str(RUST_BIN / "cargo")
    result["cargo_tool_before"] = tool_state(cargo)
    need(result["cargo_tool_before"]["resolved"] == cargo, "direct installed Cargo, no rustup shim")
    rc, out, err = capture("cargo_version", [cargo, "--version"], ROOT, 10)
    need(rc == 0 and out.startswith(b"cargo 1.96.0 "), "actual existing Cargo release")
    wrapper_row = cfg["cargo_rustc_wrapper"]
    need(wrapper_row["path"] == "CARGO_RUSTC_WRAPPER.py" and
         pin(wrapper_row["content"].encode()) == expected(wrapper_row), "fixed forwarding source")
    wrapper = ROOT / wrapper_row["path"]
    write_new(wrapper, wrapper_row["content"].encode())
    os.chmod(wrapper, 0o700)
    verify(wrapper, wrapper_row)
    result["cargo_rustc_wrapper_before"] = tool_state(str(wrapper))
    need(result["cargo_rustc_wrapper_before"]["mode"] == 0o700 and
         result["cargo_rustc_wrapper_before"]["uid"] == os.getuid(),
         "private executable forwarding wrapper")
    write_new(ROOT / "CARGO_RUSTC_EXEC.jsonl", b"")
    environment = dependency_environment()
    result["dependency_stage"] = "OFFLINE_METADATA"
    argv = [cargo, "metadata", "--offline", "--format-version", "1",
            "--filter-platform", "x86_64-unknown-linux-gnu",
            "--manifest-path", str(workspace / "Cargo.toml")]
    rc, out, err = capture("cargo_offline_metadata", argv, workspace, 30, environment)
    need(rc == 0, "DEPENDENCY_OFFLINE_METADATA_FAILED; not a semantic test failure")
    metadata = json.loads(out)
    need(metadata["version"] == 1 and type(metadata["packages"]) is list and
         2 <= len(metadata["packages"]) <= 64, "complete bounded real dependency metadata")
    allowed = {(p["name"], p["version"]): p for p in cfg["dependency_allowed_packages"]}
    need(len(allowed) == len(cfg["dependency_allowed_packages"]), "unique original dependency versions")
    packages = {p["id"]: p for p in metadata["packages"]}
    need(len(packages) == len(metadata["packages"]) and
         {packages[p]["name"] for p in metadata["workspace_members"]} ==
         {"codex-hepta-types", "codex-hepta-plasticity"}, "exact two actual workspace members")
    need(metadata["resolve"] is not None and
         {n["id"] for n in metadata["resolve"]["nodes"]} <= set(packages),
         "actual complete resolved dependency graph")
    local = {}
    registry_receipts = []
    for package in metadata["packages"]:
        key = (package["name"], package["version"])
        need(key in allowed and package["source"] == allowed[key]["source"],
             "resolved dependency has original name/version/source")
        if package["source"] is None:
            need(package["name"] in ("codex-hepta-types", "codex-hepta-plasticity"),
                 "no substitute local dependency")
            directory = "hepta-types" if package["name"] == "codex-hepta-types" else "hepta-plasticity"
            need(Path(package["manifest_path"]) == workspace / directory / "Cargo.toml",
                 "actual immutable local crate manifest")
            local[package["name"]] = package["id"]
        else:
            need(package["source"] == "registry+https://github.com/rust-lang/crates.io-index"
                 and re.fullmatch(r"[0-9a-f]{64}", allowed[key]["checksum"]) is not None,
                 "original registry release identity")
            registry_receipts.append(verify_registry_archive(package, allowed[key]))
    need(set(local) == {"codex-hepta-types", "codex-hepta-plasticity"},
         "both real production crates resolved")
    lock_raw = read_regular(workspace / "Cargo.lock")
    lock = tomllib.loads(lock_raw.decode("utf-8"))
    need(lock["version"] == 4 and 2 <= len(lock["package"]) <= len(allowed),
         "bounded original lock projection")
    for package in lock["package"]:
        key = (package["name"], package["version"])
        need(key in allowed and package.get("source") == allowed[key]["source"] and
             package.get("checksum") == allowed[key]["checksum"],
             "offline lock pruning never substitutes versions or release checksums")
    need(dependency_source_state() == result["dependency_sources_before"],
         "offline metadata did not modify original crate sources or manifests")
    record = {"schema": "hepta.parameter-bounds.real-offline-dependencies.v1",
        "metadata": pin(out), "resolved_lock": pin(lock_raw), "local_crate_ids": local,
        "registry_releases": registry_receipts, "registry_release_count": len(registry_receipts),
        "archive_sha_matches_original_lock": True, "source_bytes_match_original_archives": True,
        "source_cache_extra_code_rejected": True, "dependency_install_or_fetch_requested": False,
        "scope": "Actual offline Cargo resolution plus whole release archive and expanded source checks; no test passed by this preflight."}
    result["dependency_receipt"] = write_new(ROOT / "DEPENDENCIES.RESULT.json", canonical(record))
    write_new(ROOT / "DEPENDENCIES.RESOLVED.lock", lock_raw)
    result["dependency_stage"] = "OFFLINE_LOCKED_REAL_LIBRARY_BUILD"
    argv = [cargo, "build", "--offline", "--locked", "--jobs", "1", "--lib",
            "-p", "codex-hepta-plasticity", "--target", "x86_64-unknown-linux-gnu",
            "--message-format=json", "--manifest-path", str(workspace / "Cargo.toml")]
    rc, out, err = capture("cargo_actual_library_build", argv, workspace, 30, environment)
    forwarding_raw = read_regular(ROOT / "CARGO_RUSTC_EXEC.jsonl", LOG_LIMIT)
    result["cargo_rustc_forward_trace"] = pin(forwarding_raw)
    forwards = [json.loads(line) for line in forwarding_raw.splitlines() if line]
    result["cargo_rustc_forwards"] = forwards
    need(rc == 0, "REAL_DEPENDENCY_LIBRARY_BUILD_FAILED; not a semantic test failure")
    need(1 <= len(forwards) <= 64, "bounded actual compiler forwarding records")
    for row in forwards:
        need(type(row) is dict and set(row) == {"schema", "compiler", "cwd", "arguments", "host", "rlimit_as_bytes"}
             and row["schema"] == "hepta.parameter-bounds.cargo-rustc-forward.v2"
             and row["compiler"] == str(RUST_BIN / "rustc") and type(row["host"]) is bool
             and type(row["cwd"]) is str and Path(row["cwd"]).is_absolute(),
             "actual fixed compiler forwarding record")
        actual_as = row["rlimit_as_bytes"]
        need(type(actual_as) is list and len(actual_as) == 2 and
             all(type(x) is int for x in actual_as) and
             0 < actual_as[0] <= actual_as[1] <= cfg["limits"]["child_address_space_bytes"],
             "actual pre-exec address-space limits, possibly stricter inherited caps")
        arguments = row["arguments"]
        need(type(arguments) is list and 1 <= len(arguments) <= 260 and
             all(type(x) is str for x in arguments) and
             sum(len(x.encode()) for x in arguments) <= 65664, "bounded full actual compiler argv")
        options = []
        for index, argument in enumerate(arguments):
            if argument == "-C":
                need(index + 1 < len(arguments), "whole actual codegen pair")
                options.append(arguments[index + 1])
            elif argument.startswith("-C") and len(argument) > 2:
                options.append(argument[2:])
        need("linker=/usr/bin/cc" in options and "link-arg=-Wl,--threads=1" in options
             and all(not x.startswith("linker=") or x == "linker=/usr/bin/cc" for x in options)
             and all("--threads=" not in x or x == "link-arg=-Wl,--threads=1" for x in options)
             and row["host"] == (not any(x == "--target" or x.startswith("--target=")
                                        for x in arguments)), "host and target fixed linker arguments")
    messages = [json.loads(line) for line in out.splitlines() if line.strip()]
    finished = [m for m in messages if m.get("reason") == "build-finished"]
    need(len(finished) == 1 and finished[0]["success"] is True, "actual complete Cargo build")
    host_script = next(p for p in metadata["packages"] if p["name"] == "generic-array")
    host_sources = {t["src_path"] for t in host_script["targets"] if t["kind"] == ["custom-build"]}
    def forwarded_source(row, source):
        return any(str((Path(row["cwd"]) / argument).resolve()) == source
                   for argument in row["arguments"] if argument.endswith(".rs"))
    need(host_sources and any(row["host"] and any(forwarded_source(row, source)
         for source in host_sources) for row in forwards),
         "actual generic-array host build script receives the fixed linker flags")
    libraries, artifacts = {}, {}
    for message in messages:
        if message.get("reason") != "compiler-artifact":
            continue
        need(message["package_id"] in packages, "built artifact belongs to admitted real dependency")
        need(any(forwarded_source(row, message["target"]["src_path"]) for row in forwards),
             "each qualified actual compiler artifact has its whole forwarding record")
        for filename in message["filenames"]:
            path = Path(filename)
            need(path.is_absolute() and path.resolve() == path and
                 path.is_relative_to(ROOT / "cargo-target"), "owned real compiler artifact")
            artifacts[str(path)] = {"path": str(path.relative_to(ROOT)), **file_pin(path, SPOOL_LIMIT)}
        if message["package_id"] in local.values() and message["target"]["kind"] == ["lib"]:
            name = message["target"]["name"]
            candidates = [Path(p) for p in message["filenames"] if p.endswith(".rlib")]
            need(name not in libraries and len(candidates) == 1 and message["profile"]["test"] is False,
                 "one actual production rlib per local crate")
            libraries[name] = candidates[0]
    need(set(libraries) == {"codex_hepta_types", "codex_hepta_plasticity"},
         "actual linked production libraries, no type or authorization stubs")
    need(len(artifacts) <= 64 and sum(x["bytes"] for x in artifacts.values()) <= 64 * 1024 * 1024,
         "bounded complete compiler artifacts")
    need(read_regular(workspace / "Cargo.lock") == lock_raw and
         dependency_source_state() == result["dependency_sources_before"],
         "locked build preserves whole actual source and resolved lock")
    for receipt in registry_receipts:
        need(file_pin(Path(receipt["archive_path"]), SPOOL_LIMIT) == receipt["archive"],
             "release archive unchanged by build")
        for file in receipt["source_files"]:
            need(file_pin(Path(receipt["source_root"]) / file["relative"], MAX_FILE) == expected(file),
                 "whole external dependency source unchanged by build")
    search_directories = sorted({str(Path(path).parent) for path in artifacts if path.endswith(".rlib")})
    need(1 <= len(search_directories) <= 64 and
         {str(path.parent) for path in libraries.values()} <= set(search_directories),
         "finite search directories derived only from admitted real rlibs")
    result["dependency_search_directories"] = search_directories
    result["dependency_artifacts"] = list(artifacts.values())
    result["real_libraries"] = {name: {"path": str(path.relative_to(ROOT)),
        **file_pin(path, SPOOL_LIMIT)} for name, path in libraries.items()}
    verify(wrapper, wrapper_row)
    result["cargo_rustc_wrapper_after_build"] = tool_state(str(wrapper))
    need(result["cargo_rustc_wrapper_after_build"] == result["cargo_rustc_wrapper_before"],
         "whole wrapper unchanged by actual Cargo build")
    result["dependency_stage"] = "REAL_LIBRARIES_QUALIFIED"
    return libraries


def compile_rust(arm, suite):
    binary = ROOT / "bin" / (arm + "-" + suite["name"])
    binary.parent.mkdir(mode=0o700, exist_ok=True)
    argv = [str(RUST_BIN / "rustc"), "--edition=2024", "--test", "-C", "debuginfo=0",
            "-C", "opt-level=0", "-C", "codegen-units=1", "-C", "linker=/usr/bin/cc",
            "-C", "link-arg=-Wl,--threads=1",
            "--extern", "codex_hepta_types=" + str(actual_libraries["codex_hepta_types"]),
            "--extern", "codex_hepta_plasticity=" + str(actual_libraries["codex_hepta_plasticity"]),
            ]
    for directory in result["dependency_search_directories"]:
        argv.extend(["-L", "dependency=" + directory])
    argv.extend([str(ROOT / arm / suite["source"]), "-o", str(binary)])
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
    need(rc == (101 if negative else 0) and counts == ((0, 1, 0, 0) if negative else (1, 0, 0, 0))
         and int(filtered) == 4,
         "actual Rust exit and exactly one non-skipped named test")
    need(re.search(r"^test " + re.escape(spec["id"]) + r" \.\.\. " +
                   ("FAILED" if negative else "ok") + r"$", text, flags=re.MULTILINE) is not None,
         "actual selected Rust test line")
    if negative:
        witness = err.decode()
        need(all(value in witness for value in spec["sentinels"]) and
             "panicked at" in witness and spec["id"] in witness,
             "old Rust counterexample has required semantic panic")
    record = {"arm": arm, "id": spec["id"], "suite": spec["suite"], "label": label,
              "negative": negative, "actual_exit_code": rc, "summary": matches[0],
              "sentinel_confirmed": negative}
    result.setdefault("rust_tests", []).append(record)
    return record

try:
    remaining()
    need(len(cfg["baseline_sources"]) == 2 and len(cfg["support"]) == 5 and len(cfg["payloads"]) == 1
         and len(cfg["control_payloads"]) == 1 and len(cfg["dependency_sources"]) == 63,
         "exact original crates, target, test hook and formatter counts")
    for row in (cfg["baseline_sources"] + cfg["support"] + cfg["payloads"] +
                cfg["control_payloads"] + cfg["dependency_sources"] +
                [cfg["dependency_workspace_manifest"], cfg["dependency_lock_seed"]]):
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
    need(result["compile_tools_before"] == cfg["compiler_tools"], "accepted CE01 compiler tool identities")
    need(all(result["compile_tools_before"][str(RUST_BIN / name)]["resolved"] == str(RUST_BIN / name)
             for name in ("rustc", "rustfmt")), "installed direct compiler and formatter, no rustup shim")
    original_argv = sys.orig_argv
    need(original_argv.count("-c") == 1, "one actual carrier argument")
    actual_carrier = original_argv[original_argv.index("-c") + 1].encode()
    need(pin(actual_carrier) == expected(cfg["carrier_source"]), "actual carrier self identity")
    write_new(ROOT / "CARRIER.py", actual_carrier)
    bind_qualified_allocator_parser(actual_carrier)
    for i, path in enumerate(list(cfg["fixed_tools"]) + additional):
        compiler = path == str(RUST_BIN / "rustc")
        rc, out, err = capture("tool_version_" + str(i), [path, "--version"], ROOT, 10,
                              compiler_environment() if compiler else None)
        if compiler:
            record_compiler_configuration("tool_version_" + str(i), err)
        need(rc == 0, "existing tool version; never install or auto-download")
        if path == str(RUST_BIN / "rustc"):
            need(out.startswith(b"rustc 1.96.0 "), "pinned repository compiler release")
    for row in cfg["dependency_sources"] + [cfg["dependency_workspace_manifest"], cfg["dependency_lock_seed"]]:
        write_new(ROOT / "dependency_workspace" / row["path"], row["content"].encode())
    result["dependency_sources_before"] = dependency_source_state()
    result["dependency_lock_seed"] = expected(cfg["dependency_lock_seed"])
    for row in cfg["baseline_sources"] + cfg["support"]:
        write_new(ROOT / "original" / row["path"], row["content"].encode())
    for arm in ("control", "after"):
        for row in cfg["baseline_sources"]:
            write_new(ROOT / arm / row["path"], row["content"].encode())
    for row in cfg["support"]:
        write_new(ROOT / "after" / row["path"], row["content"].encode())
    git("init", "--quiet", "--template=", "--initial-branch=fixture")
    git("add", "--all")
    git("commit", "--quiet", "-m", "fixed main parameter module, real test hook and formatter subset")
    result["fixture_baseline_commit"] = git("rev-parse", "HEAD").decode().strip()
    result["fixture_baseline_tree"] = git("rev-parse", "HEAD^{tree}").decode().strip()
    need(git("status", "--porcelain=v1", "--untracked-files=all") == b"", "clean private fixture baseline")
    for row in cfg["payloads"]:
        apply("after", row)
    for row in cfg["control_payloads"]:
        apply("control", row)
    result["source_before"] = {arm: source_state(arm) for arm in ("control", "after")}
    result["changed_before_tests"] = changed_paths()
    need(result["changed_before_tests"] == sorted(r["path"] for r in cfg["payloads"]), "exact one canonical product change")
    actual_libraries = prepare_actual_dependencies()
    compiled = {arm: {s["name"]: compile_rust(arm, s) for s in cfg["rust_suites"]}
                for arm in ("control", "after")}
    expected_confirmations = ["tool_version_" + str(len(cfg["fixed_tools"]))] + [
        "compile_" + arm + "_" + suite["name"]
        for arm in ("control", "after") for suite in cfg["rust_suites"]]
    need([row["label"] for row in result["compiler_allocator_confirmations"]] == expected_confirmations
         and len(expected_confirmations) == 3, "all three complete compiler allocator admissions")
    positives = [s for s in cfg["rust_tests"] if not s["negative"]]
    negatives = [s for s in cfg["rust_tests"] if s["negative"]]
    need(len(positives) == 1 and len(negatives) == 2, "frozen Rust1/2 methods")
    for i, spec in enumerate(positives):
        run_rust("control", spec, compiled["control"], i)
    result["old1_confirmed"] = True
    for i, spec in enumerate(negatives, 1):
        run_rust("control", spec, compiled["control"], i)
    result["old2_semantic_confirmed"] = True
    for i, spec in enumerate(cfg["rust_tests"]):
        run_rust("after", spec, compiled["after"], i)
    result["after3_confirmed"] = True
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
    result["format_scope"] = "Actual default just fmt selects the one changed canonical Rust path; all four tested source views must remain equal and no tests follow formatting."
    for row in cfg["baseline_sources"] + cfg["support"]:
        verify(ROOT / "original" / row["path"], row)
    for row in cfg["support"]:
        verify(ROOT / "after" / row["path"], row)
    for record in result["rust_binaries"]:
        verify(ROOT / record["path"], record)
    result["dependency_sources_after"] = dependency_source_state()
    need(result["dependency_sources_after"] == result["dependency_sources_before"],
         "all actual dependency source bytes remain unchanged")
    need(read_regular(ROOT / "dependency_workspace" / "codex-rs" / "Cargo.lock") ==
         read_regular(ROOT / "DEPENDENCIES.RESOLVED.lock"), "same qualified resolved dependency lock")
    for record in result["dependency_artifacts"]:
        verify(ROOT / record["path"], record)
    need(tool_state(str(ROOT / "CARGO_RUSTC_WRAPPER.py")) == result["cargo_rustc_wrapper_before"]
         and file_pin(ROOT / "CARGO_RUSTC_EXEC.jsonl", LOG_LIMIT) == result["cargo_rustc_forward_trace"],
         "whole forwarding source and actual trace unchanged after tests and fmt")
    result["cargo_tool_after"] = tool_state(str(RUST_BIN / "cargo"))
    need(result["cargo_tool_after"] == result["cargo_tool_before"], "actual Cargo executable unchanged")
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
    result["memory_observation"] = memory_observation()
    result_pin = write_new(ROOT / "RESULT.json", canonical(result))
    published = [p for p in ROOT.iterdir() if p.is_file() and not p.is_symlink()]
    for directory in ("original", "control", "after", "formatted", "bin", "dependency_workspace"):
        folder = ROOT / directory
        if folder.exists():
            published += [p for p in folder.rglob("*") if p.is_file() and
                          ".git" not in p.relative_to(folder).parts]
    published += [ROOT / record["path"] for record in result.get("dependency_artifacts", [])]
    files = [{"path": str(p.relative_to(ROOT)), **file_pin(p, SPOOL_LIMIT)}
             for p in sorted(set(published))]
    manifest = {"schema": "hepta.R24.parameter-bounds.native-manifest.v1", "files": files,
        "output_total_bytes": sum(r["bytes"] for r in files),
        "publication_wall_seconds": time.monotonic() - START,
        "product_gate_complete": result["product_gate_complete"], "prepublication_only": True,
        "originals": "All fixed input sources, actual two-crate workspace, resolved lock, qualified dependency artifacts, exact control/after files, test binaries and full logs retained. Registry source/cache identities are recorded in the dependency receipt; external cache bytes, private Git objects and compiler temporaries are outside this manifest.",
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
