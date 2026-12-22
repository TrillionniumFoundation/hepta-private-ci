"""Single bounded native gate for B67 worker-profile and persisted-plan fixes."""

import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

START = time.monotonic()
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-b67-plan-binding-native-v1")
SOURCE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-f60-baseline-ab-v1/repo")
BASE = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
SCOPE = "tools/hepta-engineering-control"
SUBTREE = "d980638b1300ab34256dc6ed051641fdc45f5cc1"
FORMAT_UV = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-b65-format-uv-v2/bin/uv")
WORK_SECONDS = 330
LOG_PARSE_LIMIT = 8 * 1024 * 1024


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("utf-8")


def remaining():
    left = WORK_SECONDS - (time.monotonic() - START)
    need(left > 0, "fixed work deadline exceeded")
    return left


os.umask(0o077)
raw = sys.stdin.buffer.read(1024 * 1024 + 1)
need(len(raw) <= 1024 * 1024 and digest(raw) == sys.argv[1], "whole frozen INPUT")
cfg = json.loads(raw)
need(cfg["root"] == str(ROOT) and cfg["source_repo"] == str(SOURCE), "frozen roots")
need(cfg["base_commit"] == BASE and cfg["base_tree"] == TREE, "frozen source base")
need(cfg["source_subtree"] == SUBTREE, "frozen affected subtree")
need(not ROOT.exists() and not ROOT.is_symlink(), "fresh task root only")
need(ROOT.parent.is_dir() and ROOT.parent.resolve() == ROOT.parent, "ordinary task parent")
space = os.statvfs(ROOT.parent)
need(space.f_bavail * space.f_frsize >= 2 * 1024**3, "at least2GiB checkout/output space")
need(space.f_favail >= 40000, "at least40000 free inodes for two isolated checkouts")
ROOT.mkdir(mode=0o700)
(ROOT / "tmp").mkdir(mode=0o700)
need((ROOT / "tmp").stat().st_uid == os.getuid(), "owned private temporary directory")
os.environ["TMPDIR"] = str(ROOT / "tmp")
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["PYTHONNOUSERSITE"] = "1"
os.environ["PYTHONHASHSEED"] = "0"
os.environ["UV_OFFLINE"] = "1"
os.environ["PATH"] = "/usr/bin:/bin:/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin"
for key in list(os.environ):
    if key.startswith("GIT_"):
        del os.environ[key]
os.environ.update(
    GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
    GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
    GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", LC_ALL="C",
)

import resource
import signal
import subprocess
import traceback

need(sys.version_info >= (3, 11) and sys.platform == "linux", "Linux Python3.11+ gate")
need(hasattr(os, "WNOWAIT"), "non-reaping owned-child observation required")
need(signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL, "default SIGCHLD ownership")
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_CPU, (300, 301))
with (ROOT / "INPUT.json").open("xb") as output:
    output.write(raw)
commands = []
result = {
    "schema": "hepta.b67.plan-binding.native-result.v1",
    "input_sha256": digest(raw),
    "base_commit": BASE, "base_tree": TREE, "source_subtree": SUBTREE,
    "current_research_commit": cfg["current_research_commit"],
    "scope": cfg["scope"],
    "commands": commands,
    "product_gate_complete": False,
    "native_regressions_confirmed": [],
    "ROOT_acceptance_pending": True,
    "remaining_findings_open": ["B67-04", "B67-05", "B67-06"],
    "B67_01_secondary_output_capture_bound": "unchanged_not_closed",
    "H_final_resource_telemetry": None,
}
code = 1


def file_pin(path):
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and not path.is_symlink(), "ordinary file: " + str(path))
    sha256 = hashlib.sha256()
    git_blob = hashlib.sha1(b"blob " + str(info.st_size).encode("ascii") + b"\0")
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            sha256.update(block)
            git_blob.update(block)
    after = path.lstat()
    need((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
         "file changed while reading: " + str(path))
    return {"bytes": info.st_size, "sha256": sha256.hexdigest(),
            "git_blob": git_blob.hexdigest()}


def require_pin(path, expected):
    got = file_pin(path)
    for key in ("bytes", "sha256", "git_blob"):
        if key in expected:
            need(got[key] == expected[key], "pinned source: " + str(path))
    return got


def capture(label, argv, cwd, limit=60, environment=None):
    remaining()
    started = time.monotonic()
    stdout = ROOT / (label + ".stdout")
    stderr = ROOT / (label + ".stderr")
    process = None
    issue = None
    rc = None
    leader_owned = True
    with stdout.open("xb") as out, stderr.open("xb") as err:
        try:
            process = subprocess.Popen(
                argv, cwd=cwd, env=os.environ if environment is None else environment,
                stdout=out, stderr=err,
                start_new_session=True,
            )
            deadline = min(START + WORK_SECONDS, started + limit)
            # Never poll()/wait() before signalling the owned process group.
            # WNOWAIT retains the leader PID, including its exited-zombie state.
            while True:
                observation = os.waitid(
                    os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT
                )
                if observation is not None:
                    break
                if stdout.stat().st_size > LOG_PARSE_LIMIT or stderr.stat().st_size > LOG_PARSE_LIMIT:
                    issue = "output_limit_exceeded"
                    break
                if time.monotonic() >= deadline:
                    issue = "timeout"
                    break
                time.sleep(0.02)
        except ChildProcessError as error:
            leader_owned = False
            issue = "owned leader was reaped externally: " + str(error)
        except BaseException as error:
            issue = type(error).__name__ + ": " + str(error)
        finally:
            if process is not None and leader_owned:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except OSError as error:
                    issue = (issue or "") + "; group termination: " + repr(error)
                try:
                    rc = process.wait(timeout=10)
                except BaseException as error:
                    issue = (issue or "") + "; child wait: " + repr(error)
    row = {
        "label": label, "argv": list(argv), "cwd": str(cwd),
        "exit_code": rc, "termination_issue": issue,
        "leader_ownership_lost": not leader_owned,
        "elapsed_seconds": time.monotonic() - started,
        "stdout": {"path": str(stdout), **file_pin(stdout)},
        "stderr": {"path": str(stderr), **file_pin(stderr)},
    }
    commands.append(row)
    need(issue is None, "command did not finish normally: " + label + ": " + str(issue))
    need(row["stdout"]["bytes"] <= LOG_PARSE_LIMIT and
         row["stderr"]["bytes"] <= LOG_PARSE_LIMIT, "whole retained log exceeds parse cap")
    return rc, stdout.read_bytes(), stderr.read_bytes()


def git(root, *args):
    label = "git_" + str(len(commands)).zfill(3)
    argv = ["/usr/bin/git", "-c", "core.hooksPath=/dev/null",
            "-c", "maintenance.auto=false", "-c", "gc.auto=0", "-C", str(root), *args]
    rc, out, err = capture(label, argv, ROOT, 30)
    need(rc == 0, "Git read/checkout failure: " + repr(args))
    return out.decode("utf-8").strip()


def identity_state(repository, postimages=False, with_tests=False, with_common=False):
    need(git(repository, "rev-parse", "HEAD") == BASE, "exact detached baseline")
    need(git(repository, "rev-parse", "HEAD^{tree}") == TREE, "exact baseline root tree")
    need(git(repository, "rev-parse", "HEAD:" + SCOPE) == SUBTREE, "exact affected subtree")
    listing = git(repository, "ls-tree", "-r", "-z", "-l", "HEAD:" + SCOPE)
    observed_tree = {}
    for entry in listing.split("\0"):
        if not entry:
            continue
        metadata, relative = entry.split("\t", 1)
        mode, kind, oid, size = metadata.split()
        full_path = SCOPE + "/" + relative
        need(kind == "blob" and full_path not in observed_tree, "ordinary unique subtree entry")
        observed_tree[full_path] = (mode, oid, int(size))
    need(observed_tree == {row["path"]: (row["mode"], row["git_blob"], row["bytes"])
                           for row in cfg["source_files"]}, "complete77-file Git tree inventory")
    replacements = {}
    if with_common or postimages:
        replacements.update({row["path"]: row for row in cfg["common_postimages"]})
    if postimages:
        replacements.update({row["path"]: row for row in cfg["files"] if not row["new"]})
    pins = {}
    for row in cfg["source_files"] + cfg["support"]:
        expected = replacements.get(row["path"], row)
        path = repository / row["path"]
        pins[row["path"]] = require_pin(path, expected)
        if row.get("mode") == "100644":
            need(not (path.stat().st_mode & 0o111), "source mode stays nonexecutable")
    for row in cfg["files"]:
        if row["new"]:
            if with_tests:
                pins[row["path"]] = require_pin(repository / row["path"], row)
                need(not ((repository / row["path"]).stat().st_mode & 0o111),
                     "new regression remains nonexecutable")
            else:
                need(not (repository / row["path"]).exists(), "new test absent from source base")
    return {"head": BASE, "tree": TREE, "subtree": SUBTREE,
            "status": git(repository, "status", "--porcelain=v1", "--untracked-files=all"),
            "files": pins}


def tool_state(path):
    requested = Path(path)
    resolved = requested.resolve(strict=True)
    info = resolved.stat()
    need(stat.S_ISREG(info.st_mode), "ordinary resolved executable")
    return {"requested": str(requested), "resolved": str(resolved),
            "mode": stat.S_IMODE(info.st_mode), "uid": info.st_uid, "gid": info.st_gid,
            **file_pin(resolved)}


def write_metadata(name, body):
    path = ROOT / name
    with path.open("xb") as output:
        output.write(body)
    return path


def load_gate(path, spec, expected_count):
    obj = json.loads(path.read_bytes())
    need(obj["spec_sha256"] == digest(canonical(spec)), "gate spec binding")
    need(obj["requested_ids"] == spec["tests"] and
         obj["collected_ids"] == spec["tests"] and
         obj["started_ids"] == spec["tests"], "all exact tests collected and actually started")
    need(obj["tests_run"] == expected_count and not obj["errors"] and
         not obj["skipped"] and not obj["expected_failures"] and
         not obj["unexpected_successes"], "exact native count with zero errors/skips")
    return obj


try:
    remaining()
    need(SOURCE.resolve() == SOURCE and SOURCE.is_dir(), "fixed ordinary source checkout")
    need(len(cfg["source_files"]) == 77 and len(cfg["files"]) == 3 and
         len(cfg["common_postimages"]) == 4, "frozen source counts")
    need(not ({row["path"] for row in cfg["common_postimages"]} &
              {row["path"] for row in cfg["files"]}), "common and delta source paths disjoint")
    tools = ["/usr/bin/python3", "/usr/bin/git", "/home/qian-qi/.cargo/bin/just", str(FORMAT_UV)]
    result["tools_before"] = {path: tool_state(path) for path in tools}
    need(cfg["formatter_uv"]["path"] == str(FORMAT_UV), "fixed private formatter uv")
    for key in ("bytes", "sha256"):
        need(result["tools_before"][str(FORMAT_UV)][key] == cfg["formatter_uv"][key],
             "ROOT-provided private uv identity")
    source_before = identity_state(SOURCE)
    result["source_before"] = source_before
    need(source_before["status"] == "", "original source checkout must be clean")
    for index, path in enumerate(tools):
        rc, out, err = capture("tool_version_" + str(index), [path, "--version"], ROOT, 10)
        need(rc == 0, "tool version failed")
    worker = cfg["gate_worker"]
    body = worker["content"].encode("utf-8")
    need(len(body) == worker["bytes"] and digest(body) == worker["sha256"], "gate worker pin")
    compile(worker["content"], "run_frozen_unittests.py", "exec")
    worker_path = write_metadata("run_frozen_unittests.py", body)
    require_pin(worker_path, worker)
    for row in cfg["common_postimages"] + cfg["files"]:
        body = row["content"].encode("utf-8")
        need(len(body) == row["bytes"] and digest(body) == row["sha256"], "frozen source body")
        compile(row["content"], row["path"], "exec")
    result["syntax_checked_sources"] = 8
    for name in ("control", "after"):
        target = ROOT / name
        rc, out, err = capture(
            "clone_" + name,
            ["/usr/bin/git", "-c", "core.hooksPath=/dev/null",
             "-c", "maintenance.auto=false", "-c", "gc.auto=0",
             "clone", "--shared", "--no-checkout", str(SOURCE), str(target)],
            ROOT, 60,
        )
        need(rc == 0, "isolated shared-object clone")
        git(target, "checkout", "--detach", BASE)
        before_stage = identity_state(target)
        need(before_stage["status"] == "", "clean independent baseline before stage")
        for row in cfg["common_postimages"] + cfg["files"]:
            if name == "control" and row in cfg["files"] and not row["new"]:
                continue
            path = target / row["path"]
            body = row["content"].encode("utf-8")
            if row["new"]:
                with path.open("xb") as output:
                    output.write(body)
                path.chmod(0o644)
            else:
                require_pin(path, row["before"])
                path.write_bytes(body)
            require_pin(path, row)
    control, after = ROOT / "control", ROOT / "after"
    control_staged = identity_state(control, with_tests=True, with_common=True)
    after_staged = identity_state(after, postimages=True, with_tests=True)
    result["staged_control"] = control_staged
    result["staged_after"] = after_staged
    negative = {"tests": [entry["id"] for entry in cfg["negative_controls"]]}
    positive = {"tests": cfg["candidate_tests"]}
    need(len(negative["tests"]) == 3 and len(positive["tests"]) == 43, "frozen gate43+3")
    negative_spec = write_metadata("old_tests.json", canonical(negative))
    positive_spec = write_metadata("after_tests.json", canonical(positive))
    negative_report = ROOT / "old_tests.RESULT.json"
    positive_report = ROOT / "after_tests.RESULT.json"
    rc, out, err = capture(
        "old_control",
        ["/usr/bin/python3", "-I", "-B", str(worker_path),
         str(control / SCOPE), str(negative_spec), str(negative_report)],
        control / SCOPE, 100,
    )
    old = load_gate(negative_report, negative, 3)
    need(rc == 1 and not old["successful"] and not old["success_ids"] and
         [entry["id"] for entry in old["failures"]] == negative["tests"],
         "exact three old-source assertion failures")
    for expected, observed in zip(cfg["negative_controls"], old["failures"], strict=True):
        need("AssertionError" in observed["trace"] and
             expected["required_failure_text"] in observed["trace"],
             "old counterexample must have the required semantic witness")
    result["old_control"] = old
    result["old_control_expected_failure_confirmed"] = True
    rc, out, err = capture(
        "candidate_tests",
        ["/usr/bin/python3", "-I", "-B", str(worker_path),
         str(after / SCOPE), str(positive_spec), str(positive_report)],
        after / SCOPE, 160,
    )
    tested = load_gate(positive_report, positive, 43)
    result["candidate_tests"] = tested
    need(rc == 0 and tested["successful"] and not tested["failures"] and
         tested["success_ids"] == positive["tests"], "all43 actual native tests must pass")
    result["after_tests"] = identity_state(after, postimages=True, with_tests=True)
    need(result["after_tests"] == after_staged, "tests did not change any frozen source")
    need(identity_state(control, with_tests=True, with_common=True) == control_staged,
         "control source unchanged")
    rc, out, err = capture(
        "required_fmt", ["/home/qian-qi/.cargo/bin/just", "fmt"], after / "codex-rs", 40,
        environment={**os.environ, "PATH": str(FORMAT_UV.parent) + os.pathsep + os.environ["PATH"]},
    )
    result["format_exit_code"] = rc
    # Retain formatter output sources before evaluating their identity. No retest.
    for row in cfg["files"]:
        target = ROOT / "formatted" / row["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write((after / row["path"]).read_bytes())
    result["formatted_sources"] = {
        row["path"]: file_pin(ROOT / "formatted" / row["path"]) for row in cfg["files"]
    }
    need(rc == 0, "required just fmt failed")
    result["after_fmt"] = identity_state(after, postimages=True, with_tests=True)
    need(result["after_fmt"] == result["after_tests"], "formatter changed tested source identity")
    result["formatted_equal_tested"] = True
    result["source_after"] = identity_state(SOURCE)
    need(result["source_after"] == source_before, "original source state unchanged")
    result["tools_after"] = {path: tool_state(path) for path in tools}
    need(result["tools_after"] == result["tools_before"], "tool identities unchanged")
    for row in commands:
        require_pin(Path(row["stdout"]["path"]), row["stdout"])
        require_pin(Path(row["stderr"]["path"]), row["stderr"])
    remaining()
    result["product_gate_complete"] = True
    result["native_regressions_confirmed"] = [
        "B67-03 worker skill profile order at claim",
        "B67-07 queue derivation from the complete persisted plan",
    ]
    code = 0
except BaseException as error:
    result["error"] = {"type": type(error).__name__, "message": str(error),
                       "traceback": traceback.format_exc()}
    try:
        result["source_after"] = identity_state(SOURCE)
    except BaseException as observation_error:
        result["source_after_error"] = repr(observation_error)
finally:
    result["exit_code"] = code
    result["prepublication_observation"] = {
        "wall_seconds": time.monotonic() - START,
        "parent_cpu_seconds": time.process_time(),
        "reaped_children_cpu_seconds": (
            resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime +
            resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime
        ),
        "not_final_H_unit_cost": True,
    }
    body = canonical(result)
    write_metadata("RESULT.json", body)
    published = [ROOT / "INPUT.json", ROOT / "RESULT.json", ROOT / "run_frozen_unittests.py"]
    published += [ROOT / name for name in
                  ("old_tests.json", "after_tests.json",
                   "old_tests.RESULT.json", "after_tests.RESULT.json") if (ROOT / name).is_file()]
    for row in commands:
        published += [Path(row["stdout"]["path"]), Path(row["stderr"]["path"])]
    # Include even a log pair whose capture failed before its command row sealed.
    published += sorted(ROOT.glob("*.stdout")) + sorted(ROOT.glob("*.stderr"))
    published = list(dict.fromkeys(published))
    formatted = ROOT / "formatted"
    if formatted.is_dir():
        published += sorted(path for path in formatted.rglob("*") if path.is_file())
    manifest = {
        "schema": "hepta.b67.plan-binding.native-manifest.v1",
        "result": {"path": str(ROOT / "RESULT.json"), **file_pin(ROOT / "RESULT.json")},
        "files": [{"path": str(path.relative_to(ROOT)), **file_pin(path)}
                  for path in published if path.is_file()],
        "product_gate_complete": result["product_gate_complete"],
        "prepublication_only": True,
    }
    write_metadata("MANIFEST.json", canonical(manifest))
    print(json.dumps({
        "schema": "hepta.b67.plan-binding.native-publication.v1", "exit_code": code,
        "product_gate_complete": result["product_gate_complete"],
        "result": {"path": str(ROOT / "RESULT.json"), **file_pin(ROOT / "RESULT.json")},
        "manifest": {"path": str(ROOT / "MANIFEST.json"), **file_pin(ROOT / "MANIFEST.json")},
        "error": result.get("error", {}).get("message"),
    }), flush=True)
raise SystemExit(code)
