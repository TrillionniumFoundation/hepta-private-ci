"""R24 supplemental exact publication-source formatting in isolated copies.
A frozen input binds the complete list and disjoint parts, including this source.
Actual just fmt; no scientific execution and no list/self-hash cycle.
"""
import difflib, hashlib, importlib.util, json, os, stat, sys, time
from pathlib import Path
START = time.monotonic()
RUST_BIN = Path("/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin")
MAX_INPUT = 1024 * 1024
MAX_FILE = 2 * 1024 * 1024
LOG_LIMIT = 1024 * 1024
SPOOL_LIMIT = 16 * 1024 * 1024
WORK_SECONDS, PUBLICATION_SECONDS = 80, 95
SOURCE_PREFIX = "experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/"
DEPENDENCY_PREFIX = SOURCE_PREFIX + "parameter_request_bounds/native_v3/actual/dependency_workspace/"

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
need(len(sys.argv) == 2 and sys.flags.isolated and sys.dont_write_bytecode,
     "isolated fixed carrier and one whole-input identity")
raw_input = sys.stdin.buffer.read(MAX_INPUT + 1)
need(len(raw_input) <= MAX_INPUT and pin(raw_input)["sha256"] == sys.argv[1], "whole fixed input")
cfg = json.loads(raw_input)
need(cfg["schema"] == "hepta.R24.supplemental.fmt-input.v1", "frozen supplemental input")
batch_id = cfg["batch_id"]
need(type(batch_id) is str and 1 <= len(batch_id) <= 32 and
     batch_id[0] in "abcdefghijklmnopqrstuvwxyz0123456789" and
     all(c in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in batch_id), "bounded batch identity")
need(type(cfg["part"]) is int and type(cfg["partitions"]) is list and
     1 <= len(cfg["partitions"]) <= 16 and 0 <= cfg["part"] < len(cfg["partitions"]),
     "one frozen supplemental part")
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r24-fmt-supplement-%s-part%02d-v1" %
            (batch_id, cfg["part"]))
need(cfg["root"] == str(ROOT), "fixed fresh part root")
need(cfg["limits"] == {"work_seconds":80, "publication_seconds":95, "H_timeout_seconds":100,
     "child_cpu_soft":40, "child_cpu_hard":41, "memory_bytes":536870912,
     "child_file_size":16777216, "child_open_files":256, "H_cpu_quota_percent":100, "H_nice":15},
     "unchanged qualified formatting profile")
list_raw = cfg["source_list"]["content"].encode()
need(pin(list_raw) == expected(cfg["source_list"]), "entire ROOT final source list bound by stdin")
inventory = json.loads(list_raw)
need(inventory["schema"] == "hepta.R24.source-format-input-list.v1" and
     inventory["repository"] == "TrillionniumFoundation/hepta-private-ci" and
     type(inventory["count"]) is int and 1 <= inventory["count"] == len(inventory["files"]) and
     type(inventory["total_bytes"]) is int and
     inventory["total_bytes"] == sum(row["bytes"] for row in inventory["files"]),
     "complete frozen supplemental list")
need(type(inventory["publication_parent"]) is str and len(inventory["publication_parent"]) == 40 and
     all(c in "0123456789abcdef" for c in inventory["publication_parent"]), "fixed publication parent")
for row in inventory["files"]:
    need(type(row["bytes"]) is int and 0 <= row["bytes"] <= MAX_FILE and
         type(row["role"]) is str and type(row["sha256"]) is str and len(row["sha256"]) == 64 and
         type(row["git_blob"]) is str and len(row["git_blob"]) == 40 and
         all(c in "0123456789abcdef" for c in row["sha256"] + row["git_blob"]),
         "bounded complete source identity")
def ordinary_source_path(value):
    path = Path(value)
    need(type(value) is str and path.as_posix() == value and not path.is_absolute() and
         all(part not in ("", ".", "..", ".git") for part in path.parts) and
         "\\" not in value and all(ord(c) >= 32 for c in value), "ordinary relative source path")
    return path
source_paths = [row["path"] for row in inventory["files"]]
need(len(set(source_paths)) == len(source_paths) and
     all(path.startswith(SOURCE_PREFIX) for path in source_paths), "complete unique research namespace")
for path in source_paths:
    ordinary_source_path(path)
partition_paths = cfg["partitions"]
need(all(type(part) is list and 1 <= len(part) <= 74 and all(type(path) is str for path in part)
         for part in partition_paths), "bounded nonempty frozen partitions")
flattened = [path for part in partition_paths for path in part]
need(len(flattened) == len(source_paths) and len(set(flattened)) == len(flattened) and
     set(flattened) == set(source_paths), "disjoint complete supplemental coverage")
parts = [[row for row in inventory["files"] if row["path"] in part] for part in partition_paths]
need([[row["path"] for row in part] for part in parts] == partition_paths,
     "original list order within every frozen part")
totals = [sum(row["bytes"] for row in part) for part in parts]
selected = parts[cfg["part"]]
need([{key:value for key,value in row.items() if key != "content"} for row in cfg["files"]] == selected,
     "exact complete selected subset")
for row in cfg["files"] + cfg["support"]:
    ordinary_source_path(row["path"])
    need(pin(row["content"].encode()) == expected(row), "whole inline source body")
need([row["path"] for row in cfg["support"]] ==
     ["AGENTS.md", "justfile", "scripts/format.py", "scripts/just-shell.py", "codex-rs/rust-toolchain.toml"],
     "qualified unchanged formatter context")
need([row["git_blob"] for row in cfg["support"]] ==
     ["faa57cc0db48123e1011f1eb47692cd3bbbcfc3a", "a215a76cf407ace9715bca39c20497014e7dd4dc",
      "4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb", "bb2db6ebc4312a301ee39d2793fde16289d046d8",
      "917d2492264a35bc9c0feaef41878d8825870866"], "same formatter source identities")
need(not ROOT.exists() and not ROOT.is_symlink(), "fresh formatter root")
need(ROOT.parent.is_dir() and ROOT.parent.resolve() == ROOT.parent, "ordinary task parent")
space = os.statvfs(ROOT.parent)
need(space.f_bavail * space.f_frsize >= 64 * 1024**2 and space.f_favail >= 1024,
     "fixed formatter output capacity")
ROOT.mkdir(mode=0o700)
(ROOT / "tmp").mkdir(mode=0o700)
os.environ.update(TMPDIR=str(ROOT / "tmp"), PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
                  PYTHONHASHSEED="0", PATH="/usr/bin:/bin", LC_ALL="C", UV_OFFLINE="1")
for key in list(os.environ):
    if key.startswith("GIT_") or key in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONINSPECT",
                                       "RUSTFLAGS", "RUSTUP_TOOLCHAIN", "RUSTUP_HOME", "CARGO_HOME",
                                       "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER"):
        del os.environ[key]
os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_REPLACE_OBJECTS="1",
                  GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",
                  GIT_AUTHOR_DATE="2000-01-01T00:00:00Z", GIT_COMMITTER_DATE="2000-01-01T00:00:00Z")
import resource, signal, subprocess, traceback
need(sys.platform == "linux" and os.getuid() == os.geteuid() and os.geteuid() != 0,
     "ordinary Linux formatter user")
need(hasattr(os, "WNOWAIT") and signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL,
     "default SIGCHLD and exclusive child waiter")
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
write_new(ROOT / "INPUT.json", raw_input)
write_new(ROOT / "SOURCE_LIST.json", list_raw)
commands, exit_code = [], 1
result = {"schema":"hepta.R24.supplemental.fmt-result.v1", "batch_id":batch_id, "part":cfg["part"], "root":str(ROOT),
          "input":pin(raw_input), "source_list":pin(list_raw), "commands":commands,
          "partition_counts":[len(part) for part in parts], "partition_bytes":totals,
          "required_fmt_completed":False, "all_differences_disclosed":False,
          "all_fixed_source_bytes_unchanged":False, "publication_difference_review_required":None,
          "tests_rerun":False, "new_model_calls":0, "package_installs":0, "upstream_refs_changed":False,
          "ROOT_acceptance_pending":True,
          "scope":"Exact frozen publication paths in isolated copies. Formatter differences are disclosed; immutable input/evidence is never overwritten or silently replaced."}

def tool_state(path):
    requested = Path(path)
    resolved = requested.resolve(strict=True)
    info = resolved.stat()
    need(stat.S_ISREG(info.st_mode) and os.access(resolved, os.X_OK), "ordinary executable")
    return {"requested": str(requested), "resolved": str(resolved), "mode": stat.S_IMODE(info.st_mode),
            "uid": info.st_uid, "gid": info.st_gid, **file_pin(resolved)}


def child_limits():
    for name,s,h in (("RLIMIT_AS",536870912,536870912),("RLIMIT_CPU",40,41),
                    ("RLIMIT_FSIZE",16777216,16777216),("RLIMIT_NOFILE",256,256),("RLIMIT_CORE",0,0)):
        index=getattr(resource,name);cs,ch=resource.getrlimit(index)
        hard=h if ch==resource.RLIM_INFINITY else min(h,ch);soft=min(s,hard)
        if cs!=resource.RLIM_INFINITY:soft=min(soft,cs)
        resource.setrlimit(index,(soft,hard))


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
            "-c", "user.email=native-fixture@example.invalid", "-C", str(ROOT / "repo"), *args]
    rc, out, err = capture("git_" + str(len(commands)).zfill(3), argv, ROOT, 15)
    need(rc == 0, "private fixture Git command")
    return out


def changed_paths():
    changed = git("diff", "--name-only", "--no-renames", "-z", "HEAD", "--").split(b"\0")
    new = git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0")
    return sorted(value.decode() for value in set(changed + new) if value)



def formatter_selection():
    spec = importlib.util.spec_from_file_location("_hepta_r24_exact_formatter", ROOT / "repo/scripts/format.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    need(module.REPO_ROOT == ROOT / "repo" and module.tomllib is not None,
         "actual formatter context and stdlib TOML, no Cargo metadata execution")
    groups = module.scoped_formatter_groups(result["changed_before_fmt"], check=False)
    recorded = [{"name":group.name,
                 "commands":[{"argv":list(command.args), "cwd":str(command.cwd)}
                             for command in group.commands]} for group in groups]
    rust = sorted(row["path"] for row in cfg["files"] if row["path"].endswith(".rs"))
    expected_commands, contexts = [], []
    for path in rust:
        absolute = ROOT / "repo" / path
        if path.startswith(DEPENDENCY_PREFIX):
            suffix = path[len(DEPENDENCY_PREFIX):].split("/")
            need(suffix[0] == "codex-rs" and suffix[1] in ("hepta-types", "hepta-plasticity"),
                 "actual two-crate archival context")
            owning = DEPENDENCY_PREFIX + "codex-rs/" + suffix[1] + "/Cargo.toml"
            workspace = DEPENDENCY_PREFIX + "codex-rs/Cargo.toml"
            need(owning in result["before_fmt"] and workspace in result["before_fmt"],
                 "complete actual adjacent Cargo/workspace metadata")
            edition, directory = "2024", (ROOT / "repo" / owning).parent
            context = {"path":path, "edition":edition, "manifest":owning, "workspace":workspace,
                       "basis":"Actual preserved adjacent crate and workspace edition"}
        else:
            need(not any((parent / "Cargo.toml").is_file() for parent in absolute.parents
                         if parent.is_relative_to(ROOT / "repo")),
                 "no omitted standalone Cargo context in staged scope")
            edition, directory = "2021", absolute.parent
            context = {"path":path, "edition":edition, "manifest":None, "workspace":None,
                       "basis":"Actual frozen selector fallback in the isolated staged scope. ROOT separately binds upstream ancestor absence at publication_parent before freezing the request; this is not a production compile edition."}
        expected_commands.append({"argv":["rustfmt", "--edition", edition, "--config",
            "imports_granularity=Item,skip_children=true", "--", str(absolute)], "cwd":str(directory)})
        contexts.append(context)
    need(recorded == ([{"name":"Rust", "commands":expected_commands}] if rust else []),
         "exact unchanged formatter selection and owning editions")
    result["formatter_selection"] = {"groups":recorded, "selected_paths":rust, "contexts":contexts,
        "excluded_paths":[row["path"] for row in cfg["files"] if row["path"] not in rust],
        "excluded_reason":"Original default selector excludes experiments Python/JS, nested justfiles and Cargo/toolchain TOML as formatting targets. Cargo metadata still determines selected Rust editions.",
        "no_excluded_language_formatting_claim":True,
        "scope_not_full_repository_format":True}
    write_new(ROOT / "FORMAT_SELECTION.json", canonical(result["formatter_selection"]))

def retain_formatted_sources():
    postimages, changed, diff = [], [], []
    after = {}
    for row in cfg["files"]:
        remaining()
        path = row["path"]
        before = read_regular(ROOT / "before" / path)
        need(pin(before) == expected(row), "immutable staged original preserved")
        current = read_regular(ROOT / "repo" / path)
        after[path] = pin(current)
        postimages.append(write_new(ROOT / "formatted" / path, current))
        if before != current:
            changed.append({"path":path, "role":row["role"], "before":pin(before), "after":pin(current)})
            for line in difflib.unified_diff(before.decode("utf-8").splitlines(keepends=True),
                                            current.decode("utf-8").splitlines(keepends=True),
                                            fromfile="a/" + path, tofile="b/" + path):
                diff.append(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n")
    result["after_fmt"] = after
    result["formatted_sources"] = postimages
    result["format_differences"] = changed
    result["format_diff"] = write_new(ROOT / "FORMAT.diff", "".join(diff).encode("utf-8"))
    result["all_differences_disclosed"] = True
    result["all_fixed_source_bytes_unchanged"] = not changed
    result["publication_difference_review_required"] = bool(changed)
    result["postimage_policy"] = "Any differing formatted private copy is evidence for ROOT review, not an authorized replacement for immutable science or historical original bytes."

try:
    remaining()
    result["tools_before"] = {path:tool_state(path) for path in cfg["tools"]}
    need(result["tools_before"] == cfg["tools"], "qualified unchanged tools")
    need(Path(sys.executable).resolve() == Path(cfg["tools"]["/usr/bin/python3"]["resolved"]),
         "actual fixed carrier interpreter")
    rustfmt = str(RUST_BIN / "rustfmt")
    need(rustfmt in cfg["tools"] and result["tools_before"][rustfmt]["resolved"] == rustfmt,
         "direct already-installed fixed rustfmt, no rustup install or selection")
    original_argv = sys.orig_argv
    need(original_argv.count("-c") == 1, "one carrier source argument")
    actual_carrier = original_argv[original_argv.index("-c") + 1].encode()
    need(pin(actual_carrier) == expected(cfg["carrier_source"]), "entire actually executed carrier")
    write_new(ROOT / "CARRIER.py", actual_carrier)
    for row in cfg["support"]:
        remaining()
        raw = row["content"].encode()
        write_new(ROOT / "repo" / row["path"], raw)
        write_new(ROOT / "support" / row["path"], raw)
    git("init", "--quiet", "--template=", "--initial-branch=fixture")
    git("add", "--all")
    git("commit", "--quiet", "-m", "fixed actual R24 formatter support only")
    result["fixture_baseline_commit"] = git("rev-parse", "HEAD").decode().strip()
    result["fixture_baseline_tree"] = git("rev-parse", "HEAD^{tree}").decode().strip()
    need(git("status", "--porcelain=v1", "--untracked-files=all") == b"", "clean exact support baseline")
    for row in cfg["files"]:
        remaining()
        raw = row["content"].encode()
        write_new(ROOT / "before" / row["path"], raw)
        write_new(ROOT / "repo" / row["path"], raw)
    result["before_fmt"] = {row["path"]:verify(ROOT / "repo" / row["path"], row) for row in cfg["files"]}
    result["changed_before_fmt"] = changed_paths()
    need(result["changed_before_fmt"] == sorted(row["path"] for row in cfg["files"]),
         "all selected files exposed to default changed-path routing")
    formatter_selection()
    formatter_env = {**os.environ, "PATH":str(RUST_BIN) + os.pathsep +
                     str(Path(cfg["formatter_uv"]).parent) + ":/usr/bin:/bin:/home/qian-qi/.cargo/bin"}
    try:
        rc, out, err = capture("required_fmt", ["/home/qian-qi/.cargo/bin/just", "fmt"],
                              ROOT / "repo" / "codex-rs", 30, formatter_env)
        result["format_exit_code"] = rc
    finally:
        retain_formatted_sources()
    need(rc == 0, "required actual just fmt exited successfully")
    need(changed_paths() == result["changed_before_fmt"], "no formatter-added or missing source paths")
    result["original_source_after"] = {row["path"]:verify(ROOT / "before" / row["path"], row)
                                       for row in cfg["files"]}
    need(result["original_source_after"] == result["before_fmt"], "all immutable originals unchanged")
    for row in cfg["support"]:
        verify(ROOT / "repo" / row["path"], row)
        verify(ROOT / "support" / row["path"], row)
    result["tools_after"] = {path:tool_state(path) for path in cfg["tools"]}
    need(result["tools_after"] == result["tools_before"], "all real tools remain identical")
    need(read_regular(ROOT / "INPUT.json") == raw_input and
         read_regular(ROOT / "SOURCE_LIST.json") == list_raw, "whole fixed input evidence retained")
    remaining()
    result["required_fmt_completed"] = True
    result["original_publication_bytes_preserved"] = True
    result["completion_not_universal_format_or_science_pass"] = True
    exit_code = 0
except BaseException as error:
    result["error"] = {"type":type(error).__name__, "message":str(error)}
    write_new(ROOT / "carrier.stderr", traceback.format_exc().encode())
finally:
    result["wall_seconds_before_publication"] = time.monotonic() - START
    if result["wall_seconds_before_publication"] > WORK_SECONDS:
        result["required_fmt_completed"], exit_code = False, 1
    result["exit_code"] = exit_code
    result["memory_observation"] = memory_observation()
    result_pin = write_new(ROOT / "RESULT.json", canonical(result))
    published = [p for p in ROOT.iterdir() if p.is_file() and not p.is_symlink()]
    for name in ("before", "formatted", "support"):
        folder = ROOT / name
        if folder.exists():
            published.extend(p for p in folder.rglob("*") if p.is_file() and not p.is_symlink())
    files = [{"path":str(p.relative_to(ROOT)), **file_pin(p, SPOOL_LIMIT)} for p in sorted(set(published))]
    manifest = {"schema":"hepta.R24.supplemental.fmt-manifest.v1", "batch_id":batch_id, "part":cfg["part"], "files":files,
        "output_total_bytes":sum(row["bytes"] for row in files),
        "publication_wall_seconds":time.monotonic() - START,
        "required_fmt_completed":result["required_fmt_completed"],
        "all_fixed_source_bytes_unchanged":result["all_fixed_source_bytes_unchanged"],
        "all_differences_disclosed":result["all_differences_disclosed"],
        "tests_rerun":False, "publication_difference_review_required":result["publication_difference_review_required"],
        "originals":"Complete before/after source copies, full original INPUT/list/support, carrier, selection, complete diff and captured stdout/stderr. Private Git objects and duplicate working copy are excluded.",
        "capture_scope":"Exclusive Linux WNOWAIT leader ownership; SIGKILL before own reap. Complete spool files retained. The1MiB polling threshold may overshoot on disk up to inherited16MiB per-file limit; no truncation or output omission is admitted.",
        "not_a_strong_sandbox_or_filesystem_quota_claim":True}
    need(len(files) <= 256 and manifest["output_total_bytes"] <= 4 * 1024**2,
         "fixed complete publication cap; oversized evidence never counts as success")
    need(manifest["publication_wall_seconds"] <= PUBLICATION_SECONDS, "publication deadline")
    manifest_pin = write_new(ROOT / "MANIFEST.json", canonical(manifest))
    need(time.monotonic() - START <= PUBLICATION_SECONDS, "deadline after whole manifest readback")
    print(json.dumps({"root":str(ROOT), "result":result_pin, "manifest":manifest_pin,
          "required_fmt_completed":result["required_fmt_completed"],
          "all_fixed_source_bytes_unchanged":result["all_fixed_source_bytes_unchanged"],
          "exit_code":exit_code}, sort_keys=True), flush=True)
    need(time.monotonic() - START <= PUBLICATION_SECONDS, "deadline after publication")
raise SystemExit(exit_code)
