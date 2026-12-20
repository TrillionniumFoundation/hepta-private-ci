"""Create one private Desktop NumPy/SciPy environment; no scientific execution."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time
import traceback


REQUIREMENTS = """numpy==2.3.5 --hash=sha256:0d8163f43acde9a73c2a33605353a4f1bc4798745a8b1d73183b28e5b435ae28
scipy==1.16.3 --hash=sha256:72d1717fd3b5e6ec747327ce9bda32d5463f472c9dce9f54499e81fbd50245a1
"""
EXPECTED = {
    "numpy": ("2.3.5", "0d8163f43acde9a73c2a33605353a4f1bc4798745a8b1d73183b28e5b435ae28"),
    "scipy": ("1.16.3", "72d1717fd3b5e6ec747327ce9bda32d5463f472c9dce9f54499e81fbd50245a1"),
}
PROBE = """import hashlib,json,platform,sys
from pathlib import Path
import numpy,scipy
from scipy.optimize import linprog
from scipy.sparse import coo_matrix,csr_matrix
assert callable(linprog) and callable(coo_matrix) and callable(csr_matrix)
p=Path(sys.executable).resolve()
print(json.dumps({'python':platform.python_version(),'executable':sys.executable,'executable_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'numpy':numpy.__version__,'scipy':scipy.__version__,'native_threads':len(list(Path('/proc/self/task').iterdir())),'solver_calls':0,'model_forwards':0}))
"""


def main():
    destination = Path(json.loads(sys.argv[1])["destination"])
    parent = Path("/home/qian-qi/HeptaRuntimeTasks")
    if destination.parent != parent or parent.resolve() != parent:
        raise ValueError("Use a new direct child of the authorized task directory")
    if platform.python_version() != "3.12.3" or platform.machine() != "x86_64":
        raise RuntimeError("This fixed wheel pair targets the observed Desktop interpreter")
    row = next(x for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
    group = Path("/sys/fs/cgroup") / row.split("::", 1)[1].lstrip("/")
    limits = {name: (group / name).read_text().strip() for name in ("memory.max", "cpu.max")}
    if limits != {"memory.max": "2147483648", "cpu.max": "100000 100000"}:
        raise RuntimeError("Actual environment-setup cgroup limits differ")
    destination.mkdir(mode=0o700)
    record = {"schema": "hepta.portfolio.private-environment-preparation.v1",
              "destination": str(destination), "resource_limits": limits,
              "bootstrap_python": sys.executable, "status": "preparing",
              "scientific_execution": False, "shared_torch_venv_modified": False,
              "commands": []}
    started = time.monotonic()

    def command(label, argv, timeout):
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True)
        timed_out = False
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
            stdout, stderr = process.communicate(timeout=5)
        for name, raw in (("stdout", stdout), ("stderr", stderr)):
            with (destination / (label + "." + name + ".log")).open("xb") as stream:
                stream.write(raw)
        record["commands"].append({"label": label, "argv": argv,
                                   "timeout_seconds": timeout, "returncode": process.returncode,
                                   "timed_out": timed_out,
                                   "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
                                   "stderr_sha256": hashlib.sha256(stderr).hexdigest()})
        if timed_out or process.returncode:
            raise RuntimeError(label + " returned " + str(process.returncode) + "; timed_out=" + str(timed_out))
        return stdout

    try:
        environment = destination / "venv"
        command("create_venv", [sys.executable, "-I", "-B", "-m", "venv", "--copies", str(environment)], 60)
        python = str(environment / "bin" / "python")
        requirements = destination / "requirements.txt"
        requirements.write_text(REQUIREMENTS)
        report_path = destination / "PIP_REPORT.json"
        command("install", [python, "-I", "-B", "-m", "pip", "--isolated",
                            "--disable-pip-version-check", "install", "--no-input", "--no-cache-dir",
                            "--only-binary=:all:", "--require-hashes", "--no-deps",
                            "--index-url", "https://pypi.org/simple", "--requirement", str(requirements),
                            "--report", str(report_path)], 180)
        report_raw = report_path.read_bytes()
        report = json.loads(report_raw)
        wheels = {}
        for item in report["install"]:
            name, version = item["metadata"]["name"].lower(), item["metadata"]["version"]
            digest = item["download_info"]["archive_info"]["hashes"]["sha256"]
            if name not in EXPECTED or (version, digest) != EXPECTED[name] or name in wheels:
                raise ValueError("Unexpected wheel identity in pip report")
            wheels[name] = {"version": version, "sha256": digest,
                            "url": item["download_info"]["url"]}
        if set(wheels) != set(EXPECTED):
            raise ValueError("Both fixed wheels must be reported")
        compressed = gzip.compress(report_raw, mtime=0)
        (destination / "PIP_REPORT.json.gz").write_bytes(compressed)
        record.update(pip_version=report["pip_version"], wheels=wheels,
                      pip_report_sha256=hashlib.sha256(report_raw).hexdigest(),
                      pip_report_bytes=len(report_raw), pip_report_gzip_bytes=len(compressed),
                      pip_report_gzip_sha256=hashlib.sha256(compressed).hexdigest())
        command("pip_check", [python, "-I", "-B", "-m", "pip", "--isolated",
                              "--disable-pip-version-check", "check"], 30)
        runtime = json.loads(command("import_probe", [python, "-I", "-B", "-c", PROBE], 30))
        if runtime["numpy"] != "2.3.5" or runtime["scipy"] != "1.16.3":
            raise ValueError("Installed runtime versions differ from fixed requirements")
        record.update(status="ready", runtime=runtime)
    except Exception:
        record.update(status="failed", error=traceback.format_exc())
    finally:
        record["wall_seconds"] = time.monotonic() - started
        with (destination / "ENVIRONMENT_RECEIPT.json").open("x") as stream:
            json.dump(record, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        print(json.dumps(record, ensure_ascii=False, sort_keys=True))
    return 0 if record["status"] == "ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
