import os, sys, json
core = int(sys.argv[1])
available = os.sched_getaffinity(0)
if core not in available:
    raise RuntimeError("Requested independent reader CPU unavailable")
os.sched_setaffinity(0, {core})
if os.sched_getaffinity(0) != {core}:
    raise RuntimeError("Reader CPU placement did not persist")
print(json.dumps({"schema": "ndu.reader.preexec-placement.v1", "cpu": core, "pid": os.getpid(), "available_count": len(available)}, sort_keys=True), flush=True)
os.execv(sys.argv[2], sys.argv[2:])
