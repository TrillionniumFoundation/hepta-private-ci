"""Run one bounded fresh build or qualification and retain every process result."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time


def pin(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=("build", "qualify"), required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--compiler-root")
    args = ap.parse_args()
    root = Path(args.out).resolve()
    root.mkdir(parents=True, exist_ok=True)
    phase = root / ("PROCESS_" + args.phase)
    phase.mkdir(exist_ok=False)
    here = Path(__file__).resolve().parent
    if args.phase == "build":
        compiler = Path(args.compiler_root).resolve()
        command = [sys.executable, str(here / "build.py"), "--compiler-root", str(compiler),
                   "--compiler-pins", str(compiler / "SOURCE_PINS.json"), "--out", str(root / "build")]
        cpu_limit, wall_limit, memory_limit = 60, 90, 2 << 30
    else:
        native = root / "build" / "EXP.so"
        command = [sys.executable, str(here / "qualify.py"), "--native", str(native),
                   "--sha256", pin(native)["sha256"], "--out", str(root / "qualification")]
        cpu_limit, wall_limit, memory_limit = 90, 180, 805306368
    sources = {p.name: pin(p) for p in sorted(here.iterdir()) if p.is_file()}
    freeze = dict(schema="hepta.hcsn.native-exp-process-freeze.v1", phase=args.phase,
        command=command, sources=sources, limits=dict(cpu_seconds=cpu_limit,
        wall_seconds=wall_limit, address_space_bytes=memory_limit), start_time_ns=time.time_ns())
    (phase / "FREEZE.json").write_text(json.dumps(freeze, sort_keys=True, indent=2) + "\n")
    def limits():
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, cpu_limit + 1))
        resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
        resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
    started = time.perf_counter()
    forced = False
    with (phase / "stdout.log").open("xb") as stdout, (phase / "stderr.log").open("xb") as stderr:
        process = subprocess.Popen(command, stdout=stdout, stderr=stderr,
            preexec_fn=limits, start_new_session=True,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        try:
            code = process.wait(timeout=wall_limit)
        except subprocess.TimeoutExpired:
            forced = True
            os.killpg(process.pid, signal.SIGKILL)
            code = process.wait()
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = dict(schema="hepta.hcsn.native-exp-process-result.v1", phase=args.phase,
        exit_code=code, forced_timeout=forced, wall_seconds=time.perf_counter() - started,
        waited_children_cpu_seconds=usage.ru_utime + usage.ru_stime,
        max_child_RSS_KiB=usage.ru_maxrss,
        sources_unchanged=all(pin(here / name) == item for name, item in sources.items()),
        stdout=pin(phase / "stdout.log"), stderr=pin(phase / "stderr.log"))
    (phase / "RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if code == 0 and not forced and result["sources_unchanged"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
