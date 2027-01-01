"""One bounded local exact-algebra qualification with preserved original streams."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
DEST = ROOT / "actual_tight_v1"
CHILD = r'''import json, os, resource, runpy, sys
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU, (120, 125))
resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
resource.setrlimit(resource.RLIMIT_FSIZE, (33554432, 33554432))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
os.nice(15)
root, dest = Path(sys.argv[1]), Path(sys.argv[2])
with (dest/'ENVIRONMENT.json').open('x') as f:
    json.dump({'python':sys.version,'executable':sys.executable,'pid':os.getpid(),
      'affinity':sorted(os.sched_getaffinity(0)),'nice':os.getpriority(os.PRIO_PROCESS,0),
      'limits':{k:list(resource.getrlimit(getattr(resource,k))) for k in
       ('RLIMIT_CPU','RLIMIT_AS','RLIMIT_FSIZE','RLIMIT_CORE')}},f,sort_keys=True)
    f.write('\n')
sys.path.insert(0, str(root))
sys.argv = [str(root/'qualify_affine_tight_gain.py'), str(dest/'RESULT.json')]
runpy.run_path(sys.argv[0], run_name='__main__')
'''


def digest(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    os.mkdir(DEST, 0o700)
    freeze_raw = (ROOT/"SOURCE_FREEZE_tight_v1.json").read_bytes()
    freeze = json.loads(freeze_raw)
    before = {x["path"]: digest(ROOT/x["path"]) for x in freeze["files"]}
    for row in freeze["files"]:
        if before[row["path"]] != {k: row[k] for k in ("bytes", "sha256")}:
            raise ValueError("source differs from frozen joint-bound v1")
    argv = [sys.executable, "-I", "-B", "-c", CHILD, str(ROOT), str(DEST)]
    request = {"argv": argv, "timeout_seconds": 150, "source_before": before,
               "freeze": digest(ROOT/"SOURCE_FREEZE_tight_v1.json"), "runner": digest(Path(__file__))}
    with (DEST/"REQUEST.json").open("x") as stream:
        json.dump(request, stream, sort_keys=True, indent=2)
        stream.write("\n")
    began = time.monotonic_ns()
    error, exit_code = None, None
    try:
        with (DEST/"STDOUT.original.txt").open("xb") as out, (DEST/"STDERR.original.txt").open("xb") as err:
            result = subprocess.run(argv, cwd=ROOT, stdin=subprocess.DEVNULL,
                                    stdout=out, stderr=err, timeout=150, check=False)
            exit_code = result.returncode
    except BaseException as failure:
        error = {"type": type(failure).__name__, "message": str(failure)}
    after = {x["path"]: digest(ROOT/x["path"]) for x in freeze["files"]}
    passed = exit_code == 0 and error is None and before == after
    receipt = {"status": "PASS" if passed else "FAILED", "exit_code": exit_code, "error": error,
               "source_before": before, "source_after": after, "wall_ns": time.monotonic_ns()-began,
               "artifacts": {p.name: digest(p) for p in sorted(DEST.iterdir()) if p.is_file()},
               "source_executions": 1, "neural_model_calls": 0, "deployment_admissions": 0}
    with (DEST/"EXECUTION.json").open("x") as stream:
        json.dump(receipt, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(receipt, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
