"""Exact proposed measurement environment; import this before NumPy/Pillow."""
import hashlib
import importlib.metadata
import importlib.machinery
import json
import os
from pathlib import Path
import platform
import sys

THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
LOCK = {"python": "3.14.4", "numpy": "2.3.5", "pillow": "12.1.1",
        "system": "Linux", "machine": "x86_64", "kernel": "7.0.0-44-generic", "cpu": 0}


def environment():
    observed = {"python": platform.python_version(), "numpy": importlib.metadata.version("numpy"),
                "pillow": importlib.metadata.version("Pillow"), "system": platform.system(),
                "machine": platform.machine(), "kernel": platform.release(),
                "cpu": LOCK["cpu"]}
    if observed != LOCK or any(os.environ.get(name) != "1" for name in THREADS):
        raise ValueError("Published hardware-cost environment or thread lock differs")
    if os.environ.get("PYTHONDONTWRITEBYTECODE") != "1" or not sys.dont_write_bytecode:
        raise ValueError("The exact input package must not acquire import caches")
    if sorted(os.sched_getaffinity(0)) != [LOCK["cpu"]]:
        raise ValueError("This child must already have the one published CPU affinity")
    installation_path = Path(__file__).with_name("PYTHON_INSTALLATION_LOCK_V3.json")
    installation = json.loads(installation_path.read_bytes())
    executable_sha = hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest()
    if (installation["python_executable_sha256"] != executable_sha
            or list(platform.libc_ver()) != installation["libc"]):
        raise ValueError("Python executable or libc identity differs")
    processors = [dict(line.split(":", 1) for line in block.splitlines() if ":" in line)
                  for block in Path("/proc/cpuinfo").read_text().strip().split("\n\n")]
    processors = [{key.strip(): value.strip() for key, value in item.items()} for item in processors]
    selected = next((item for item in processors if item.get("processor") == str(LOCK["cpu"])), {})
    cpu_model = {key: selected.get(key) for key in installation["hardware"]["cpu0"]}
    if (cpu_model != installation["hardware"]["cpu0"]
            or os.cpu_count() != installation["hardware"]["cpu_count"]
            or os.getpriority(os.PRIO_PROCESS, 0) != 15):
        raise ValueError("Published CPU words, topology or scheduling priority differ")
    for package in installation["packages"].values():
        spec = importlib.machinery.PathFinder.find_spec(package["module"], sys.path)
        if spec is None or not spec.origin:
            raise ValueError("Published numerical package is missing")
        directory = Path(spec.origin).parent
        for name, record in package["files"].items():
            path = directory / name
            data = path.read_bytes()
            if {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} != record:
                raise ValueError("Numerical source/extension words differ")
    observed.update(affinity=[LOCK["cpu"]], cpu_count=os.cpu_count(),
                    thread_variables={name: os.environ[name] for name in THREADS},
                    executable_sha256=executable_sha,
                    cpu_model=cpu_model, nice=15,
                    processor=platform.processor(), clock_ticks=os.sysconf("SC_CLK_TCK"),
                    numerical_installation_sha256=hashlib.sha256(installation_path.read_bytes()).hexdigest())
    return observed


def admit(root, digest):
    root = Path(root).resolve()
    raw = (root / "MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Exact input manifest required")
    manifest = json.loads(raw)
    if manifest["schema"] != "hepta.cost.inputs.v2":
        raise ValueError("Unknown cost input schema")
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if actual != set(manifest["files"]) | {"MANIFEST.json"}:
        raise ValueError("Cost package member set changed")
    for name, record in manifest["files"].items():
        path = root / name
        if Path(name).is_absolute() or ".." in Path(name).parts or path.is_symlink():
            raise ValueError("Unsafe input member")
        data = path.read_bytes()
        if {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} != record:
            raise ValueError("Original input/source differs: " + name)
    return root, manifest
