"""Exclusive two-phase local audit runner. Each phase has its own single claim."""
import argparse
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
import traceback
from pathlib import Path


def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--phase", required=True, choices=("coverage", "aliases"))
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_bytes())
    phase = "a" if args.phase == "coverage" else "b"
    output = Path(protocol["phase_" + phase + "_output"])
    if args.worker:
        resource.setrlimit(resource.RLIMIT_CPU, (120, 121))
        resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_FSIZE, (67108864, 67108864))
        source = Path(__file__).parent
        sys.path.insert(0, str(source))
        for name, expected in protocol["source_pins"].items():
            if pin(source / name) != expected:
                raise ValueError("frozen source changed: " + name)
        try:
            if args.phase == "coverage":
                from preflight_coverage import run
            else:
                from preflight_aliases import run
            result = run(protocol, output)
            print(json.dumps({k: result[k] for k in ("status", "scientific_key", "counts")}))
        except BaseException:
            (output / "FAILED_TRACEBACK.txt").write_text(traceback.format_exc())
            raise
        return
    output.mkdir(mode=0o700)
    (output / "CLAIM.json").write_text(json.dumps({"phase": args.phase,
        "scientific_key": protocol["phase_" + phase + "_key"], "protocol": pin(args.protocol),
        "automatic_retry": False, "created_unix_ns": time.time_ns()}) + "\n")
    started = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
    with (output / "STDOUT.log").open("xb") as out, (output / "STDERR.log").open("xb") as err:
        process = subprocess.Popen([sys.executable, str(Path(__file__).absolute()), "--protocol",
                                    str(args.protocol.absolute()), "--phase", args.phase, "--worker"],
                                   cwd=Path(__file__).parent, stdout=out, stderr=err, env=env)
        timed_out = False
        try:
            code = process.wait(timeout=180)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill(); code = process.wait()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = output / "RESULT_PUBLIC.json"
    receipt = dict(phase=args.phase, exit_code=code, timed_out=timed_out,
                   result=pin(result) if result.exists() else None,
                   user_cpu_seconds=after.ru_utime-before.ru_utime,
                   system_cpu_seconds=after.ru_stime-before.ru_stime,
                   wall_seconds=time.monotonic()-started, maximum_rss_KiB=after.ru_maxrss,
                   automatic_retry=False, fresh_or_blind_data_read=False,
                   stdout=pin(output / "STDOUT.log"), stderr=pin(output / "STDERR.log"))
    (output / "PARENT_RECEIPT.json").write_text(json.dumps(receipt, sort_keys=True, indent=2)+"\n")
    print(json.dumps(receipt, sort_keys=True))
    raise SystemExit(code)


if __name__ == "__main__":
    main()
