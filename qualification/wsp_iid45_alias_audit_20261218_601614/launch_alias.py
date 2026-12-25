"""Bounded external supervisor for the frozen, saved-evidence-only analysis."""
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import zipfile


def main():
    bundle_path, expected_bundle_sha = sys.argv[1:]
    raw = Path(bundle_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_bundle_sha:
        raise ValueError("staging bundle identity")
    root = Path("/tmp/wsp601614-iid45-alias-20261218-v2")
    root.mkdir(exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        expected = {"ALIAS_PROTOCOL_FROZEN.json", "ALIAS_QUALIFICATION.json",
                    "source/fit53_saved_importer.py", "source/run_iid45_alias_audit.py",
                    "source/saved_policy_defect_decomposition.py", "source/qualify_alias.py", "source/alias_core.py"}
        if len(names) != len(expected) or set(names) != expected:
            raise ValueError("exact staging closure")
        for name in names:
            destination = root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as handle:
                handle.write(archive.read(name))
    protocol_path = root / "ALIAS_PROTOCOL_FROZEN.json"
    protocol_raw = protocol_path.read_bytes()
    protocol_hash = hashlib.sha256(protocol_raw).hexdigest()
    protocol = json.loads(protocol_raw)
    limits = protocol["limits"]
    env = os.environ.copy()
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        env[name] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    def bounded_child():
        resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_soft_seconds"], limits["cpu_hard_seconds"]))
    command = ["/tmp/wsp2a7-matched161-environment-v1/venv/bin/python",
               str(root / "source/run_iid45_alias_audit.py"), "--protocol", str(protocol_path),
               "--protocol-sha256", protocol_hash]
    receipt = {"protocol_sha256": protocol_hash, "bundle_sha256": expected_bundle_sha,
               "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
               "limits": limits, "command": command, "state": "starting"}
    with (root / "LAUNCH_CLAIM.json").open("x") as handle:
        json.dump(receipt, handle, sort_keys=True, indent=2)
    started = time.perf_counter()
    with (root / "EXECUTION.log").open("xb") as log:
        child = subprocess.Popen(command, cwd=root / "source", env=env, stdout=log,
                                 stderr=subprocess.STDOUT, preexec_fn=bounded_child,
                                 start_new_session=True)
        try:
            code = child.wait(timeout=limits["supervisor_wall_seconds"])
            receipt.update(state="exited", exit_code=code)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
            receipt.update(state="wall_budget_terminated", exit_code=child.returncode)
    receipt.update(wall_seconds=time.perf_counter() - started,
                   completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    with (root / "EXECUTION_RECEIPT.json").open("x") as handle:
        json.dump(receipt, handle, sort_keys=True, indent=2)
    print(json.dumps(receipt, sort_keys=True), flush=True)
    return 0 if receipt.get("exit_code") == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
