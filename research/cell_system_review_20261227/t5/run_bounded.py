"""Execute one owned local T5 attempt; preserve partial outputs on failure."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("attempt", type=Path)
    args = parser.parse_args()
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    lock = json.loads((ROOT / "SOURCE_LOCK.json").read_text())
    for name, digest in lock["files"].items():
        actual = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        if actual != digest:
            raise ValueError("Frozen source mismatch: " + name)
    args.attempt.mkdir(parents=True, exist_ok=False)
    limits = protocol["limits"]

    def bound_child():
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        for constant, key in [
            (resource.RLIMIT_CPU, "child_cpu_seconds"),
            (resource.RLIMIT_AS, "address_space_bytes"),
            (resource.RLIMIT_FSIZE, "file_bytes"),
        ]:
            value = limits[key]
            resource.setrlimit(constant, (value, value))

    start = time.time()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    plan = {
        "protocol": protocol["id"],
        "source_lock_sha256": hashlib.sha256(
            (ROOT / "SOURCE_LOCK.json").read_bytes()
        ).hexdigest(),
        "execution_environment": "local Linux research child",
        "started_unix": start,
        "limits": limits,
        "retry": False,
        "protocol_change_allowed": False,
    }
    (args.attempt / "EXECUTION_PLAN.json").write_text(
        json.dumps(plan, indent=2, sort_keys=True) + "\n"
    )
    timeout = False
    with (args.attempt / "child.stdout").open("xb") as out, (
        args.attempt / "child.stderr"
    ).open("xb") as err:
        try:
            process = subprocess.run(
                [sys.executable, "-B", str(ROOT / "run_normalized_ndu.py")],
                cwd=args.attempt,
                stdout=out,
                stderr=err,
                timeout=limits["child_wall_seconds"],
                preexec_fn=bound_child,
                check=False,
            )
            exit_code = process.returncode
        except subprocess.TimeoutExpired:
            timeout = True
            exit_code = None
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    changed_sources = [
        name for name, digest in lock["files"].items()
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest
    ]
    record = {
        **plan,
        "finished_unix": time.time(),
        "wall_seconds": time.time() - start,
        "child_cpu_seconds": after.ru_utime + after.ru_stime
        - before.ru_utime - before.ru_stime,
        "exit_code": exit_code,
        "timeout": timeout,
        "successful_child": exit_code == 0 and not timeout,
        "result_exists": (args.attempt / "results" / "RESULT.json").is_file(),
        "changed_sources_after_execution": changed_sources,
        "protocol_modified_after_start": "PROTOCOL.json" in changed_sources,
    }
    (args.attempt / "EXECUTION.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(record, sort_keys=True))
    return 0 if record["successful_child"] and record["result_exists"] and not changed_sources else 1


if __name__ == "__main__":
    sys.exit(main())
