import json
import os
import resource
import sys
import time
SDK = "/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv"
started_ns = time.monotonic_ns()
try:
    if (sys.version_info[:3] != (3, 14, 4) or sys.prefix != SDK
            or not sys.flags.isolated or not sys.dont_write_bytecode
            or sys._xoptions.get("pycache_prefix") != "/dev/null"
            or os.environ.get("HOME") != "/home/qian-qi"):
        raise RuntimeError("fixed_startup_profile")
    resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    allowed = os.sched_getaffinity(0)
    if not allowed:
        raise RuntimeError("fixed_affinity")
    os.sched_setaffinity(0, {min(allowed)})
    removed = {"LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "__PYVENV_LAUNCHER__"}
    clean = {k: v for k, v in os.environ.items()
             if not k.startswith(("PYTHON", "DYLD_")) and k not in removed}
    executable = SDK + "/bin/python"
    os.execve(executable, [executable, "-I", "-B", "-X", "pycache_prefix=/dev/null",
                          "-", str(started_ns)], clean)
except BaseException as exc:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    print(json.dumps({"schema": "pft.colab.import-only-sanitizer.v2", "status": "failed",
                      "exception_type": type(exc).__name__,
                      "elapsed_seconds": (time.monotonic_ns()-started_ns)/1_000_000_000,
                      "user_cpu_seconds": usage.ru_utime,
                      "system_cpu_seconds": usage.ru_stime,
                      "peak_rss_kib_linux": usage.ru_maxrss},
                     sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
    raise SystemExit(2)
