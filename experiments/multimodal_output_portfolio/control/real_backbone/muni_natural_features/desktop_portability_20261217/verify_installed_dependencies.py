"""Actual five-package import receipt; no model or scientific code is loaded."""
import argparse
import hashlib
import importlib
import importlib.metadata
import json
from pathlib import Path
import resource
import sys
import time
import traceback

def main(a):
    start = time.monotonic()
    output = Path(a.output)
    if output.exists():
        raise FileExistsError("Do not replace a dependency receipt")
    report = {"schema": "muni-five-real-imports-v1", "complete": False, "packages": {},
              "model_forwards": 0, "scientific_outputs": 0, "errors": []}
    try:
        raw = Path(a.plan).read_bytes()
        if len(raw) > 2 * 1024 ** 2 or hashlib.sha256(raw).hexdigest() != a.plan_sha256:
            raise ValueError("Actual frozen plan bytes")
        plan = json.loads(raw)
        expected = {row["name"]: row["version"] for row in plan["wheels"]}
        prefix = Path(a.venv).resolve()
        if not sys.flags.isolated or sys.flags.optimize or Path(sys.prefix).resolve() != prefix:
            raise RuntimeError("Actual isolated task venv")
        for dist, module in (("torch", "torch"), ("torchvision", "torchvision"),
                             ("numpy", "numpy"), ("pillow", "PIL"), ("einops", "einops")):
            loaded = importlib.import_module(module)
            version = importlib.metadata.version(dist)
            path = Path(loaded.__file__).resolve()
            if version != expected[dist] or not path.is_relative_to(prefix):
                raise RuntimeError("Real installed package identity: " + dist)
            report["packages"][dist] = {"version": version, "module_path": str(path)}
        installed = {name: importlib.metadata.version(name) for name in expected}
        if installed != expected:
            raise RuntimeError("Every frozen wheel version must match the actual installed metadata")
        report["installed_distribution_versions"] = installed
        import torch
        if torch.__version__ != "2.14.1+cpu" or torch.version.cuda is not None:
            raise RuntimeError("Fixed CPU Torch")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        from pip._vendor.packaging.requirements import Requirement
        checks = []
        for raw_req in importlib.metadata.distribution("torchvision").requires or []:
            req = Requirement(raw_req)
            if req.name.lower() != "torch":
                continue
            active = req.marker is None or req.marker.evaluate({"extra": ""})
            fits = torch.__version__ in req.specifier
            checks.append({"requires_dist": raw_req, "active": active,
                           "fixed_torch_satisfies": fits})
            if active and not fits:
                raise RuntimeError("Installed torchvision METADATA rejects Torch")
        if not any(x["active"] and x["fixed_torch_satisfies"] for x in checks):
            raise RuntimeError("Installed torchvision Torch requirement missing")
        report.update(complete=True, python=sys.version, prefix=sys.prefix,
                      torchvision_requires_torch=checks, torch_threads=torch.get_num_threads(),
                      torch_interop_threads=torch.get_num_interop_threads())
    except BaseException:
        report["errors"].append(traceback.format_exc())
    report["elapsed_seconds"] = time.monotonic() - start
    report["cpu_seconds"] = time.process_time()
    report["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    raw = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if len(raw) > 512 * 1024:
        raise ValueError("Import receipt byte cap")
    with output.open("xb") as handle:
        handle.write(raw)
    print(json.dumps({"complete": report["complete"], "output": str(output)}), flush=True)
    return 0 if report["complete"] else 4

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--venv", required=True)
    parser.add_argument("--output", required=True)
    raise SystemExit(main(parser.parse_args()))
