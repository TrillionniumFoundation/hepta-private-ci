"""Enter only the fixed ordinary worker, with fresh isolated state."""
import time
DEADLINE = time.monotonic() + 180
from hashlib import sha256
from pathlib import Path
import json
import os
import sys

SOURCE = Path(__file__).resolve().parent
EXPECTED_SOURCE = {"FLOW.template.json", "entry_common.py", "flowlib.py", "run_once.py",
                   "runtime_probe.py", "store_observation.py", "worker_entry.py"}
if {p.name for p in SOURCE.iterdir()} != EXPECTED_SOURCE or any(p.is_symlink() for p in SOURCE.iterdir()):
    raise SystemExit("unexpected isolated workflow source/cache member")
sys.path.insert(0, str(SOURCE))
from entry_common import (ROOT, TREE, need, start, source_after, dependency_files)


def main():
    need(len(sys.argv) in (4, 5), "worker_entry_argument_count")
    binding, parent = start(sys.argv[1], DEADLINE)
    from byte_inputs import check_time
    path = ROOT / "dependency_probe_v1/RESULT.json"
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == sys.argv[2], "actual_dependency_result")
    deps = json.loads(raw)
    dependency_files(deps, DEADLINE)
    need(set(os.environ) <= {"PATH", "LC_ALL", "TMPDIR"}
         and os.environ.get("PATH") == "/usr/bin:/bin"
         and os.environ.get("LC_ALL") == "C.UTF-8", "explicit_unselected_environment")
    mode = sys.argv[3]
    need(mode in ("manifest", "request"), "ordinary_worker_mode")
    sys.path.insert(0, deps["z3_site"])
    sys.path.insert(0, str(TREE))
    from hepta import hia_agent_worker
    need(Path(hia_agent_worker.__file__).resolve(strict=True)
         == TREE / "hepta/hia_agent_worker.py", "actual_worker_from_fixed_tree")
    if mode == "manifest":
        need(len(sys.argv) == 4, "manifest_has_no_expected_file")
        args = ["--installation-manifest"]
    else:
        need(len(sys.argv) == 5, "request_requires_actual_installation")
        installation_path = ROOT / "run_v1/INSTALLATION.json"
        installed = installation_path.read_bytes()
        need(sha256(installed).hexdigest() == sys.argv[4], "actual_worker_installation_file")
        identity = json.loads(installed)
        args = ["--state-root", str(ROOT / "run_v1/state"), "--request-json-stdin"]
        for field in ("worker", "backend", "catalog"):
            args += ["--expected-" + field + "-sha256", identity[field + "_sha256"]]
    check_time(DEADLINE)
    result = hia_agent_worker.main(args)
    source_after(binding, parent, DEADLINE)
    dependency_files(deps, DEADLINE)
    check_time(DEADLINE)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
