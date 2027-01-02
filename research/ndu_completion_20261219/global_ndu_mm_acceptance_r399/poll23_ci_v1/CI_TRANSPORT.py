"""One CI transport launch; unchanged owner remains the qualification process."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parent))
from CI_IO import MIB, RUN_KEY, census, describe, encode, pin, private_root, put, read, root_path

def stop(signum, frame):
    raise TimeoutError("CI transport bounded signal " + str(signum))

def run_once():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 75))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGALRM, stop)
    signal.signal(signal.SIGXCPU, stop)
    signal.alarm(180)
    root = root_path()
    private_root(root)
    report = {"schema": "hepta.poll23.github-transport.v1", "passed": False,
              "first_error": None, "secondary_errors": [], "owner": None,
              "streams": [], "adopted_waits": [], "quiescent": False}
    process, fds, selector = None, [], None
    try:
        prepared = json.loads(read(root / "metadata/PREPARED.json", 65536)[0])
        if not prepared.get("passed") or os.environ["GITHUB_RUN_ATTEMPT"] != "1":
            raise ValueError("complete first-run metadata admission required")
        if prepared["context"]["GITHUB_RUN_ID"] != os.environ["GITHUB_RUN_ID"]:
            raise ValueError("original CI run identity required")
        exact_raw = read(root / "task/EXECUTION_REQUEST.json", 16384)[0]
        exact = json.loads(exact_raw)
        if exact != prepared["exact_owner_request"]:
            raise ValueError("exact original bound request")
        config_raw, _ = read(root / "task/CONFIG.json", 32768)
        config = json.loads(config_raw)
        if pin(config_raw) != exact["config_pin"] or exact["config_pin"] != prepared["config_pin"]:
            raise ValueError("exact CI configuration pin")
        for name, expected in config["source_pins"].items():
            if pin(read(root / "task" / name, 32768)[0]) != expected:
                raise ValueError("unchanged14runtime before launch")
        executable = str(Path(sys.executable).resolve(strict=True))
        py_raw, py_meta = read(executable, 32 << 20, allow_links=True)
        if ({"realpath": executable, "version": list(sys.version_info), "pin": pin(py_raw)} != prepared["python"]
                or py_meta != prepared["python_identity"]):
            raise ValueError("Python changed after CI binding")
        cpu = prepared["selected_cpu"]
        if cpu not in os.sched_getaffinity(0):
            raise ValueError("fixed allowed CPU disappeared")
        os.sched_setaffinity(0, {cpu})
        if (root / "task/actual").exists():
            raise ValueError("existing actual root cannot be replayed")
        put(root / "metadata/LAUNCH_INTENT.json", encode({
            "run_key": RUN_KEY, "run_id": config["run_id"], "exact_request": exact,
            "pid": os.getpid(), "source": pin(read(Path(__file__), 32768)[0]),
            "unknown_outcome_must_not_be_replayed": True}), 32768)
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(36, 1, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "PR_SET_CHILD_SUBREAPER")
        value = ctypes.c_int()
        if libc.prctl(37, ctypes.byref(value), 0, 0, 0) != 0 or value.value != 1:
            raise ValueError("subreaper verification")
        report["subreaper"] = True
        for name in ("OWNER.stdout", "OWNER.stderr"):
            fds.append(os.open(root / "metadata" / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600))
        process = subprocess.Popen(exact["argv"], cwd=exact["cwd"], env=exact["env"],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True, close_fds=True)
        report["owner"] = {"pid": process.pid, "request_pin": pin(exact_raw),
                           "terminal_known": False, "exit_code": None}
        selector = selectors.DefaultSelector()
        digests = []
        for index, pipe in enumerate((process.stdout, process.stderr)):
            os.set_blocking(pipe.fileno(), False)
            selector.register(pipe, selectors.EVENT_READ, index)
            digests.append(hashlib.sha256())
            report["streams"].append({"name": ("OWNER.stdout", "OWNER.stderr")[index],
                "observed": 0, "written": 0, "eof": False, "pending_chunk": None,
                "observed_sha256": hashlib.sha256().hexdigest()})
        deadline = time.monotonic() + 165
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("CI owner pipes deadline")
            for key, _ in selector.select(min(0.25, remaining)):
                index = key.data
                try:
                    block = os.read(key.fd, 65536)
                except BlockingIOError:
                    continue
                row = report["streams"][index]
                if not block:
                    row["eof"] = True
                    selector.unregister(key.fileobj)
                    continue
                row["observed"] += len(block)
                digests[index].update(block)
                row["observed_sha256"] = digests[index].hexdigest()
                row["pending_chunk"] = {"raw_hex": block.hex(), "written": 0}
                limit = min(len(block), MIB - row["written"])
                while row["pending_chunk"]["written"] < limit:
                    n = os.write(fds[index], block[row["pending_chunk"]["written"]:limit])
                    if n <= 0:
                        raise OSError("zero owner stream write")
                    row["pending_chunk"]["written"] += n
                    row["written"] += n
                if limit != len(block):
                    raise ValueError("CI owner stream1MiB cap")
                row["pending_chunk"] = None
        code = process.wait(timeout=max(0.001, deadline - time.monotonic()))
        report["owner"].update(terminal_known=True, exit_code=code)
        if code != 0:
            raise RuntimeError("original qualification owner returned " + str(code))
    except BaseException as error:
        report["first_error"] = describe(error)
    finally:
        def secondary(error):
            if report["first_error"] is None:
                report["first_error"] = describe(error)
            else:
                report["secondary_errors"].append(describe(error))
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
            except BaseException as error:
                secondary(error)
        if process is not None and process.poll() is not None:
            report["owner"].update(terminal_known=True, exit_code=process.returncode)
        if report.get("subreaper"):
            deadline = time.monotonic() + 4
            signalled = set()
            try:
                while True:
                    try:
                        pid, status = os.waitpid(-1, os.WNOHANG)
                    except ChildProcessError:
                        report["quiescent"] = True
                        break
                    if pid:
                        report["adopted_waits"].append({"pid": pid, "wait_status": status})
                        continue
                    children = Path("/proc/self/task/%s/children" % os.getpid()).read_text().split()
                    for raw_pid in children:
                        pid = int(raw_pid)
                        sig = signal.SIGKILL if time.monotonic() > deadline - 2 else signal.SIGTERM
                        key = (pid, sig)
                        if key not in signalled:
                            try:
                                os.kill(pid, sig)
                            except ProcessLookupError:
                                pass
                            signalled.add(key)
                    if time.monotonic() >= deadline:
                        raise TimeoutError("original adopted descendant reap deadline")
                    time.sleep(0.01)
            except BaseException as error:
                secondary(error)
        if report["adopted_waits"] and report["first_error"] is None:
            secondary(RuntimeError("unexpected descendant survived the normal owner"))
        if selector is not None:
            try:
                selector.close()
            except BaseException as error:
                secondary(error)
        if process is not None:
            for pipe in (process.stdout, process.stderr):
                try:
                    pipe.close()
                except BaseException as error:
                    secondary(error)
        for fd in fds:
            for operation in (os.fsync, os.close):
                try:
                    operation(fd)
                except BaseException as error:
                    secondary(error)
        report["passed"] = (report["first_error"] is None and not report["secondary_errors"]
                            and report["quiescent"] and report["owner"] is not None
                            and report["owner"]["terminal_known"] and report["owner"]["exit_code"] == 0
                            and all(row["eof"] and row["pending_chunk"] is None and
                                    row["written"] == row["observed"] for row in report["streams"]))
        try:
            put(root / "metadata/TRANSPORT_RESULT.json", encode(report), 256 << 10)
            census(root)
        except BaseException as error:
            sys.stderr.buffer.write(encode({"first": report["first_error"], "retention": describe(error),
                                           "original_owner": report["owner"]}))
            return 1
        finally:
            signal.alarm(0)
    print(json.dumps({"passed": report["passed"], "owner": report["owner"],
                      "quiescent": report["quiescent"]}))
    return 0 if report["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(run_once())
