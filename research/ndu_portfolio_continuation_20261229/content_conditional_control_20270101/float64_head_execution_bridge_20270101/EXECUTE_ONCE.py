"""One bounded synthetic-only execution; frozen sources remain untouched."""
import datetime, hashlib, json, os, pathlib, resource, signal, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
FREEZE = "70920ad3e1e97de013c08422f8e464715f5f6f3ac7bd2cfb60fdbea0568cb084"

def digest(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def main():
    start = time.monotonic()
    claim = {"created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
             "pid": os.getpid(), "automatic_retry": False}
    with (HERE / "RUN_CLAIM.json").open("x", encoding="utf-8") as stream:
        json.dump(claim, stream, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    receipt = {"schema": "hepta.binary64-scale-execution.v1", "claim": claim,
               "launched": False, "timeout_seconds": 30, "cpu_seconds": 10,
               "address_space_bytes": 536870912, "cpu_affinity_count": 1,
               "python": sys.version, "executable": sys.executable,
               "automatic_retry": False, "source_freeze_sha256": FREEZE}
    process = None
    try:
        freeze_bytes = (HERE / "SOURCE_FREEZE.json").read_bytes()
        if hashlib.sha256(freeze_bytes).hexdigest() != FREEZE:
            raise ValueError("freeze identity mismatch")
        freeze = json.loads(freeze_bytes)
        receipt["source_before"] = {e["path"]: digest(HERE / e["path"]) for e in freeze["sources"]}
        for entry in freeze["sources"]:
            if receipt["source_before"][entry["path"]] != {k: entry[k] for k in ("bytes", "sha256")}:
                raise ValueError("source identity mismatch")
        affinity = min(os.sched_getaffinity(0))
        receipt["selected_cpu"] = affinity
        def limits():
            os.sched_setaffinity(0, {affinity})
            resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
            resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
            resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
            resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        command = [sys.executable, "-I", str(HERE / "qualify_binary64_scale.py"), str(HERE / "actual")]
        receipt["command"] = command
        with (HERE / "STDOUT.txt").open("xb") as out, (HERE / "STDERR.txt").open("xb") as err:
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                       cwd=HERE, preexec_fn=limits, start_new_session=True)
            receipt["launched"] = True
            try:
                receipt["child_exit_code"] = process.wait(timeout=30)
                receipt["timed_out"] = False
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                receipt["child_exit_code"] = process.wait()
                receipt["timed_out"] = True
        receipt["source_after"] = {e["path"]: digest(HERE / e["path"]) for e in freeze["sources"]}
        receipt["source_unchanged"] = receipt["source_before"] == receipt["source_after"]
        result_path = HERE / "actual" / "RESULT.json"
        if result_path.exists():
            receipt["result_identity"] = digest(result_path)
        receipt["passed"] = (receipt["child_exit_code"] == 0 and not receipt["timed_out"]
                             and receipt["source_unchanged"] and result_path.exists())
    except BaseException as error:
        receipt["passed"] = False
        receipt["error_type"] = type(error).__name__
        receipt["error"] = str(error)
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            receipt["child_exit_code"] = process.wait()
        raise
    finally:
        receipt["elapsed_seconds"] = time.monotonic() - start
        with (HERE / "EXECUTION_RECEIPT.json").open("x", encoding="utf-8") as stream:
            json.dump(receipt, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
