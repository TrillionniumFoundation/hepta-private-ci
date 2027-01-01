"""One bounded data-only preparation for the exact HIA ordinary Python 23."""
import ast
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time

START = time.monotonic()
END = START + 30
PREP = Path("/home/qian-qi/.local/share/ndu-hia-owner-window-py23-preparation-ca8ebade3ce1-v1")
ROOT = Path("/home/qian-qi/.local/share/ndu-hia-owner-window-py23-ca8ebade3ce1-v1")
INPUT = ROOT.parent / "ndu-hia-owner-window-py23-input-ca8ebade3ce1-v1.json"
SOURCE_PACKET = "ba1d0781e5ef8861efdaedf81a4847bed4f20693"
GENERATION = "269b676720546557d7b53a97d447358fe6a85ae47e784d973e4a003b7256ce5c"
ENTRY_FILES = {
    "after/Hepta/tests/test_hia_evaluation_window.py":
        ("tests.test_hia_evaluation_window", "EvaluationWindowTests", 8),
    "after/Hepta/tests/test_hia_evaluation_progress.py":
        ("tests.test_hia_evaluation_progress", "EvaluationProgressTests", 7),
    "after/Hepta/tests/test_hia_evaluation_runner_bound.py":
        ("tests.test_hia_evaluation_runner_bound", "EvaluationRunnerBoundTests", 4),
    "after/hepta-runtime/src/mcp/runtime/jobs_evaluation_deadline_tests.py":
        ("jobs_evaluation_deadline_tests", "EvaluationOwnerDeadlineTests", 4),
}


def need(value, label):
    if not value:
        raise ValueError(label)


def tick():
    need(time.monotonic() < END, "METADATA_30_SECONDS")


def expired(*_args):
    raise TimeoutError("METADATA_30_SECONDS")


def secondary(primary, error):
    try:
        current = getattr(primary, "metadata_secondary_errors", ())
        if type(current) is tuple and len(current) < 4:
            primary.metadata_secondary_errors = current + (error,)
    except BaseException:
        pass


def read(path, cap):
    fd, primary, data = None, None, bytearray()
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "READ_TYPE_OR_CAP")
        while len(data) <= before.st_size:
            tick()
            block = os.read(fd, min(65536, before.st_size + 1 - len(data)))
            if not block:
                break
            data.extend(block)
        after = os.fstat(fd)
        named = os.stat(path, follow_symlinks=False)
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(len(data) == before.st_size and all(
            getattr(before, key) == getattr(after, key) == getattr(named, key) for key in keys),
            "READ_CHANGED")
    except BaseException as error:
        primary = (error, error.__traceback__)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                if primary is None:
                    primary = (error, error.__traceback__)
                else:
                    secondary(primary[0], error)
    if primary is not None:
        raise primary[0].with_traceback(primary[1])
    return bytes(data)


def put(path, data):
    need(len(data) <= 2 << 20, "SINGLE_FILE_CAP")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, primary = None, None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        offset = 0
        while offset < len(data):
            tick()
            count = os.write(fd, data[offset:offset + 65536])
            need(count > 0, "WRITE_PROGRESS")
            offset += count
        os.fsync(fd)
    except BaseException as error:
        primary = (error, error.__traceback__)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                if primary is None:
                    primary = (error, error.__traceback__)
                else:
                    secondary(primary[0], error)
    if primary is not None:
        raise primary[0].with_traceback(primary[1])
    need(read(path, 2 << 20) == data, "WRITE_READBACK")


def ident(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


def raw(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("ascii")


def main():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(.001, END - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    need(sys.platform == "linux" and 0 in os.sched_getaffinity(0), "LINUX_CPU0")
    os.sched_setaffinity(0, {0})
    need(ROOT.parent.resolve(strict=True) == ROOT.parent, "INPUT_CANONICAL_PARENT")
    data = read(INPUT, 4 << 20)
    need(len(sys.argv) == 2 and hashlib.sha256(data).hexdigest() == sys.argv[1], "INPUT_PIN")
    specification = json.loads(data)
    need(specification["schema"] == "hepta.hia.owner-window.py23-preparation-input.v1"
         and specification["source_packet"] == SOURCE_PACKET
         and specification["source_patch_generation"] == GENERATION, "INPUT_SCOPE")
    need(ROOT.parent.resolve(strict=True) == ROOT.parent and
         ROOT.parent.stat().st_uid == os.geteuid() and not ROOT.exists()
         and not PREP.exists(), "FRESH_OWNED_ROOT")
    need(not any(name.startswith("HEPTA_HIA_") for name in os.environ),
         "UNSELECTED_ORDINARY_ENVIRONMENT_REQUIRED")
    py = Path(sys.executable).resolve(strict=True)
    pydata = read(py, 16 << 20)
    pyid = {"path": str(py), "bytes": len(pydata), "sha256": hashlib.sha256(pydata).hexdigest()}
    need(pyid == specification["python_identity"]
         and sys.version == specification["python_version"], "PYTHON_IDENTITY")
    available = os.statvfs(ROOT.parent)
    need(available.f_bavail * available.f_frsize >= 128 << 20, "FREE_128_MIB")
    files = specification["files"]
    need(type(files) is list and len(files) == specification["file_count"] <= 128, "FILE_COUNT")
    names = [item["path"] for item in files]
    need(len(names) == len(set(names)) and set(ENTRY_FILES) <= set(names), "EXACT_PATH_SET")
    need(specification["import_roots"] == ["after/Hepta",
         "after/hepta-runtime/src/mcp/runtime"], "IMPORT_ROOTS")
    acceptance = next(item for item in files if item["path"] == "ROOT_SOURCE_ACCEPTANCE.json")
    need(acceptance["git_blob"] == specification["root_source_acceptance_blob"]
         and len(acceptance["git_blob"]) == 40, "SOURCE_ACCEPTANCE_IDENTITY")
    PREP.mkdir(mode=0o700)
    ROOT.mkdir(mode=0o700)
    source = ROOT / "source"
    source.mkdir(mode=0o700)
    pins, asts, methods = [], [], []
    for item in files:
        tick()
        relative = PurePosixPath(item["path"])
        need(not relative.is_absolute() and ".." not in relative.parts
             and str(relative) == item["path"] and 0 < len(item["path"]) <= 384, "SOURCE_PATH")
        original = item["text"].encode("utf-8")
        observed = ident(original)
        need(all(observed[key] == item[key] for key in ("bytes", "sha256", "git_blob")), "SOURCE_PIN")
        put(source / item["path"], original)
        pins.append({"path": item["path"], **observed})
        if item["path"].endswith(".py"):
            tree = ast.parse(original, filename=item["path"])
            asts.append(item["path"])
            if item["path"] in ENTRY_FILES:
                module, name, count = ENTRY_FILES[item["path"]]
                classes = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == name]
                need(len(classes) == 1, "EXACT_TEST_CLASS")
                selected = [node.name for node in classes[0].body
                            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")]
                need(len(selected) == count, "EXACT_TEST_METHOD_COUNT")
                methods.extend({"method": method, "id": module + "." + name + "." + method}
                               for method in selected)
    methods.sort(key=lambda row: row["method"])
    need(len(methods) == 23 and len({row["method"] for row in methods}) == 23
         and methods == specification["test_methods"], "EXACT_23_METHODS")
    roots = [str(source / value) for value in specification["import_roots"]]
    temporary = ROOT / "actual" / "temporary"
    bootstrap = (
        "import os,resource,runpy,sys,tempfile\n"
        "resource.setrlimit(resource.RLIMIT_FSIZE,(524288,524288))\n"
        "resource.setrlimit(resource.RLIMIT_CORE,(0,0))\n"
        "if any(k.startswith('HEPTA_HIA_') for k in os.environ): "
        "raise RuntimeError('UNSELECTED_ORDINARY_ENVIRONMENT_REQUIRED')\n"
        "os.mkdir(" + repr(str(temporary)) + ",0o700)\n"
        "tempfile.tempdir=" + repr(str(temporary)) + "\n"
        "sys.path[:0]=" + repr(roots) + "\n"
        "sys.argv=['unittest','-v']+" + repr([row["id"] for row in methods]) + "\n"
        "runpy.run_module('unittest',run_name='__main__')\n")
    run = {
        "schema": "hepta.ordinary-unittest.concrete-run.v1",
        "request_id": "ndu-hia-owner-window-py23-ca8ebade3ce1-v1",
        "source_root": str(source), "actual_root": str(ROOT / "actual"), "host_root": str(ROOT / "host"),
        "original_source_packet_blob": SOURCE_PACKET,
        "root_source_acceptance_blob": specification["root_source_acceptance_blob"],
        "source_patch_generation": GENERATION,
        "execution_authority": "Only the ROOT-accepted concrete ordinary23 binding permits Runtime execution.",
        "maximum_all_route_test_invocations": 1, "prior_test_invocations": 0, "automatic_retries": 0,
        "python_identity": pyid, "python_version": sys.version, "platform": sys.platform, "cpu": 0,
        "source_files": pins, "launcher_sha256": next(row["sha256"] for row in pins
                                                    if row["path"] == "RUN_ORDINARY_TESTS.py"),
        "test_methods": [row["method"] for row in methods], "test_ids": [row["id"] for row in methods],
        "source_planned_call_counts": {"Python_methods": 23, "test_processes": 1,
            "HIA_VM_entries": 0, "HIA_native_entries": 0, "provider_calls": 0, "Rust_tests": 0},
        "argv": [str(py), "-B", "-I", "-S", "-c", bootstrap],
        "bounds": specification["ordinary_bounds"],
        "delivery": "Original same-call source and stdout/stderr ZIP after authoritative ECHILD; no replay.",
    }
    run_bytes = raw(run)
    need(len(run_bytes) <= 262144, "RUN_CAP")
    put(ROOT / "RUN.json", run_bytes)
    argv = [str(py), "-B", "-I", "-S", str(source / "RUN_ORDINARY_TESTS.py"),
            str(ROOT / "RUN.json"), hashlib.sha256(run_bytes).hexdigest()]
    invocation = {"schema": "hepta.ordinary-unittest.invocation.v1", "argv": argv,
                  "cwd": str(ROOT), "one_execution_only": True}
    put(ROOT / "INVOCATION.json", raw(invocation))
    report = {"schema": "hepta.hia.ordinary23.preparation-result.v1", "AST_only": asts,
        "source_files": pins, "RUN_original": run_bytes.decode("ascii"), "RUN_identity": ident(run_bytes),
        "invocation": invocation, "python_identity": pyid, "python_version": sys.version,
        "actual_absent": not (ROOT / "actual").exists(), "host_absent": not (ROOT / "host").exists(),
        "ordinary_tests_executed": 0, "scientific_entries_executed": 0,
        "elapsed_before_final_checks": time.monotonic() - START,
        "source_before_after_validation_still_required_by_original_launcher": True}
    output = raw(report)
    need(len(output) <= 512 << 10 and report["actual_absent"] and report["host_absent"], "OUTPUT_CAP_OR_FRESH")
    put(PREP / "PREPARATION_RESULT_V1.json", output)
    tick()
    sys.stdout.write(output.decode("ascii"))
    sys.stdout.flush()
    tick()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
