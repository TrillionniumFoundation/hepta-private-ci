"""Admission and source-only checks before the single belief28 child."""
import argparse
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

REQUEST = "ndu-exact-belief28-actions-ca8ebade3ce1-v1"
WORKFLOW = ".github/workflows/ndu-exact-belief28-ca8ebade3ce1-v1.yml"
ADMISSION = "research/ndu_portfolio_continuation_20261229/run_admissions_v1/" + REQUEST + ".json"
EXPECTED_CAPS = {
    "cpu_affinity": 1, "as_bytes": 268435456, "file_bytes": 2097152,
    "output_files": 128, "output_bytes": 33554432,
    "internal_seconds": 60, "tree_seconds": 90, "outer_seconds": 120,
}
TRANSPORT_FILES = {"actions_guard.py", "actions_driver.py",
                   "actions_io.py", "actions_child.py", "completion_supervisor.py", "actions_metadata.py"}
FORBIDDEN = {"torch", "numpy", "jax", "tensorflow", "requests", "urllib",
             "http", "socket", "ssl", "ftplib", "multiprocessing", "subprocess"}


def read(path, cap=2097152):
    if path.is_symlink() or not path.is_file():
        raise ValueError("REGULAR_UNLINKED_FILE_REQUIRED")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = tb = None
    result = None
    try:
        chunks, total = [], 0
        while True:
            chunk = os.read(fd, min(65536, cap + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            if total > cap:
                raise ValueError("READ_CAP")
            chunks.append(chunk)
        result = b"".join(chunks)
    except BaseException as error:
        primary, tb = error, error.__traceback__
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                primary, tb = error, error.__traceback__
            else:
                try:
                    primary.add_note("secondary read.close: " + type(error).__name__)
                except BaseException:
                    pass
    if primary is not None:
        raise primary.with_traceback(tb)
    return result


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def match(raw, expected):
    if pin(raw) != {k: expected[k] for k in ("bytes", "sha256")}:
        raise ValueError("ORIGINAL_BYTE_IDENTITY")


def relative(root, name):
    if (type(name) is not str or not name or not name.isascii()
            or name.startswith("/") or len(name) > 240
            or any(part in ("", ".", "..") for part in name.split("/"))):
        raise ValueError("RELATIVE_PATH")
    path = root / name
    if any(p.is_symlink() for p in (path, *path.parents) if p != root.parent):
        raise ValueError("SOURCE_SYMLINK")
    if not path.resolve(strict=True).is_relative_to(root):
        raise ValueError("SOURCE_PATH_ESCAPE")
    return path


def git(repo, *args):
    result = subprocess.run(["git", "-C", str(repo), *args], check=False,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
    if len(result.stdout) > 65536 or len(result.stderr) > 65536 or result.returncode:
        raise RuntimeError("BOUNDED_GIT_READ_FAILED")
    return result.stdout.decode("ascii").strip()


def source_snapshot(root, declaration, check_ast):
    freeze_raw = read(relative(root, declaration["freeze_path"]), 65536)
    match(freeze_raw, declaration["freeze"])
    freeze = json.loads(freeze_raw)
    if (freeze.get("schema") != "hepta.exact-finite-belief.qualification-source-freeze.v2"
            or not 1 <= len(freeze.get("files", [])) <= 80):
        raise ValueError("PORTABLE_FREEZE_SCHEMA")
    rows, bodies, total = {}, {}, 0
    for row in freeze["files"]:
        name = row["relative_path"]
        if name in rows:
            raise ValueError("DUPLICATE_FROZEN_SOURCE")
        raw = read(relative(root, name))
        match(raw, row)
        total += len(raw)
        if total > 8388608:
            raise ValueError("SOURCE_TOTAL_CAP")
        rows[name] = {"relative_path": name, **pin(raw)}
        if check_ast and name.endswith(".py"):
            bodies[name] = raw
    required = {
        "science_repo/exact_finite_belief_v1/__init__.py",
        "science_repo/exact_finite_belief_v1/contract.py",
        "science_repo/exact_finite_belief_v1/exact_update.py",
        "science_repo/exact_finite_belief_qualification_v1/qualify_belief.py",
        "core_basis/MANUAL_CASE_PLAN_V1.json",
    }
    if not required.issubset(rows) or declaration["entry"] not in rows:
        raise ValueError("PORTABLE_REQUIRED_SOURCE_MISSING")
    result = {"freeze": pin(freeze_raw), "files": list(rows.values()), "bytes": total}
    if check_ast:
        result["static_imports"] = import_closure(bodies)
    return result


def import_closure(bodies):
    parsed = {p: ast.parse(raw, filename=p) for p, raw in bodies.items()}
    modules = {}
    for path in parsed:
        if path.startswith("science_repo/"):
            name = path[len("science_repo/"):-3].replace("/", ".")
            name = name.removesuffix(".__init__")
            if name in modules:
                raise ValueError("DUPLICATE_MODULE")
            modules[name] = path
    records = []
    for module, path in modules.items():
        package = module if path.endswith("/__init__.py") else module.rpartition(".")[0]
        for node in ast.walk(parsed[path]):
            if isinstance(node, ast.Import):
                imports = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    parts = package.split(".")
                    if node.level > len(parts):
                        raise ValueError("RELATIVE_IMPORT_ESCAPE")
                    prefix = ".".join(parts[:len(parts) - node.level + 1])
                    imports = [prefix + ("." + node.module if node.module else "")]
                else:
                    imports = [node.module or ""]
            else:
                continue
            for name in imports:
                base = name.split(".")[0]
                if base in FORBIDDEN:
                    raise ValueError("FORBIDDEN_SCIENCE_IMPORT:" + name)
                if name not in modules and base not in sys.stdlib_module_names:
                    raise ValueError("IMPORT_NOT_FROZEN_OR_STDLIB:" + name)
                records.append({"source": path, "line": node.lineno, "module": name,
                    "resolution": modules.get(name, "stdlib")})
                if len(records) > 4096:
                    raise ValueError("IMPORT_RECORD_CAP")
    return {"ast_files": len(parsed), "module_count": len(modules), "imports": records,
            "candidate_imports": 0, "dynamic_imports": "frozen qb_admission reviewed targets"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--run-sha256", required=True)
    parser.add_argument("--expected-parent", required=True)
    parser.add_argument("--job-clock", required=True)
    args = parser.parse_args()
    if (sys.platform != "linux" or tuple(sys.version_info[:3]) != (3, 12, 16)
            or not sys.flags.isolated or not sys.flags.dont_write_bytecode):
        raise RuntimeError("FROZEN_LINUX_PYTHON_FLAGS")
    cpus = sorted(os.sched_getaffinity(0))
    if not cpus:
        raise RuntimeError("EMPTY_AFFINITY")
    os.sched_setaffinity(0, {cpus[0]})
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_CPU, (110, 115))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2097152, 2097152))
    if (len(os.sched_getaffinity(0)) != 1
            or resource.getrlimit(resource.RLIMIT_AS) != (268435456, 268435456)
            or resource.getrlimit(resource.RLIMIT_FSIZE) != (2097152, 2097152)):
        raise RuntimeError("RESOURCE_READBACK")
    repo = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
    if Path.cwd().resolve(strict=True) != repo:
        raise ValueError("WORKSPACE_CWD")
    if os.environ.get("GITHUB_RUN_ATTEMPT") != "1" or os.environ.get("GITHUB_EVENT_NAME") != "push":
        raise ValueError("FIRST_PUSH_ATTEMPT_ONLY")
    run_raw = read(Path(args.run).resolve(strict=True), 131072)
    if hashlib.sha256(run_raw).hexdigest() != args.run_sha256:
        raise ValueError("RUN_SHA256")
    run = json.loads(run_raw)
    if (run.get("schema") != "hepta.belief28.actions-run.v2" or run["request_id"] != REQUEST
            or run["caps"] != EXPECTED_CAPS or run.get("source_gate_status") != "ROOT_ACCEPTED"
            or run.get("python_version") != "3.12.16"):
        raise ValueError("FINAL_RUN_REQUIRED")
    required = run["prerequisite_files"]
    if not 1 <= len(required) <= 16:
        raise ValueError("PREREQUISITE_COUNT")
    prerequisite_rows, prerequisite_total = [], 0
    for row in required:
        raw = read(relative(repo, row["path"]))
        match(raw, row)
        prerequisite_total += len(raw)
        if prerequisite_total > 4194304:
            raise ValueError("PREREQUISITE_BYTES")
        prerequisite_rows.append({"path": row["path"], **pin(raw)})
    event = json.loads(read(Path(os.environ["GITHUB_EVENT_PATH"]), 262144))
    parent = args.expected_parent
    if len(parent) != 40 or any(c not in "0123456789abcdef" for c in parent):
        raise ValueError("PARENT_SHA")
    head = os.environ["GITHUB_SHA"]
    if (event.get("ref") != "refs/heads/main" or event.get("before") != parent
            or event.get("after") != head or event.get("forced") is not False
            or event.get("created") is not False or event.get("deleted") is not False
            or event.get("repository", {}).get("full_name") != run["repository"]):
        raise ValueError("ACTIVATION_EVENT")
    if git(repo, "rev-list", "--parents", "-n", "1", "HEAD") != head + " " + parent:
        raise ValueError("EXACT_SINGLE_PARENT")
    changed = sorted(git(repo, "diff-tree", "--no-commit-id", "--name-status",
                         "--no-renames", "-r", parent, head).splitlines())
    if changed != sorted(["A\t" + WORKFLOW, "A\t" + ADMISSION]):
        raise ValueError("EXACT_TWO_ACTIVATION_ADDITIONS")
    if git(repo, "ls-tree", "--name-only", parent, "--", ADMISSION):
        raise ValueError("ADMISSION_ALREADY_EXISTED")
    admission_raw = read(relative(repo, ADMISSION), 16384)
    admission = json.loads(admission_raw)
    if (admission.get("schema") != "hepta.belief28.actions-admission.v1"
            or admission["request_id"] != REQUEST or admission["expected_parent"] != parent
            or admission["run_sha256"] != args.run_sha256
            or admission["maximum_scientific_executions"] != 1
            or admission["authorized"] is not True):
        raise ValueError("ADMISSION_RECORD")
    match(read(relative(repo, WORKFLOW), 65536), admission["workflow"])
    here = Path(__file__).resolve(strict=True).parent
    files = run["transport_files"]
    if set(files) != TRANSPORT_FILES:
        raise ValueError("EXACT_TRANSPORT_SET")
    transport_before = {}
    for name, expected in files.items():
        raw = read(relative(here, name))
        match(raw, expected)
        ast.parse(raw, filename=name)
        transport_before[name] = pin(raw)
    clock_path = Path(args.job_clock).resolve(strict=True)
    temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    if not clock_path.is_relative_to(temp):
        raise ValueError("JOB_CLOCK_LOCATION")
    clock = json.loads(read(clock_path, 4096))
    started = clock["monotonic"]
    if (type(started) not in (int, float) or not math.isfinite(started)
            or not 0 <= time.monotonic() - started < 108):
        raise ValueError("JOB_CLOCK")
    state = {"expired": False, "deadline": started + 108}
    def check_clock():
        if state["expired"] or time.monotonic() >= state["deadline"]:
            state["expired"] = True
            raise TimeoutError("ACTIONS_RETENTION_DEADLINE")
    def alarm(signum, frame):
        state["expired"] = True
        raise TimeoutError("ACTIONS_RETENTION_DEADLINE")
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.000001, state["deadline"] - time.monotonic()))
    sys.path.insert(0, str(here))
    from actions_driver import run_once
    from actions_metadata import stage_snapshot
    primary = tb = None
    try:
        source_root = relative(repo, run["science"]["source_root"])
        before = stage_snapshot(source_root, run["metadata_stage"], True)
        output = repo / "belief28-results"
        if output.exists() or output.is_symlink():
            raise ValueError("FRESH_OUTPUT_REQUIRED")
        output.mkdir(mode=0o700)
        run_once(run, source_root, output, before, transport_before,
                 {"admission": pin(admission_raw), "parent": parent, "head": head,
                  "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": 1,
                  "prerequisite_files": prerequisite_rows},
                 started, state, check_clock, source_snapshot)
        check_clock()
    except BaseException as error:
        primary, tb = error, error.__traceback__
    finally:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
            check_clock()
        except BaseException as error:
            if primary is None:
                primary, tb = error, error.__traceback__
    if primary is not None:
        raise primary.with_traceback(tb)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
