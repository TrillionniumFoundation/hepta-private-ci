"""Retained numerical evidence; partial failures are written before raising."""
import hashlib
import json
import platform
from pathlib import Path
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[3]
PROTOCOL = ROOT / "research/hcsn_continuation_20261228/scan/PROTOCOL.json"


def identities():
    paths = list(Path(__file__).parent.glob("*.py")) + [
        ROOT / "tools/hcsn/direct_stem_20261227/upstream/model.py",
        ROOT / "tools/hcsn/direct_stem_20261227/upstream/config.py", PROTOCOL,
        PROTOCOL.with_name("THEORY.md"),
    ]
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(paths)}


def profile(device):
    return {"python": platform.python_version(), "torch": torch.__version__,
            "numpy": np.__version__, "platform": platform.platform(),
            "device": str(device), "cpu_threads": torch.get_num_threads(),
            "cuda_runtime": torch.version.cuda,
            "device_name": torch.cuda.get_device_name(device)
            if str(device).startswith("cuda") else platform.processor(),
            "tf32_matmul": torch.backends.cuda.matmul.allow_tf32}


class Evidence:
    def __init__(self, destination, device):
        self.destination = Path(destination).resolve()
        self.destination.mkdir(parents=True, exist_ok=False)
        self.arrays = {}
        self.report = {"schema": "hepta.hcsn.scan.qualification.v1",
                       "source": identities(), "profile": profile(device),
                       "protocol": json.loads(PROTOCOL.read_text()),
                       "checks": [], "status": "running"}
        self.flush()

    def flush(self):
        target = self.destination / "QUALIFICATION.json"
        target.write_text(json.dumps(self.report, indent=2, allow_nan=False) + "\n")

    def check(self, name, passed, **details):
        self.report["checks"].append(dict(name=name, passed=bool(passed), **details))
        self.flush()

    def compare(self, name, actual, reference, atol, rtol):
        a = actual.detach().cpu().numpy()
        b = reference.detach().cpu().numpy()
        self.arrays[name + "_actual"] = a
        self.arrays[name + "_reference"] = b
        finite = np.isfinite(a).all() and np.isfinite(b).all()
        passed = finite and np.allclose(a, b, atol=atol, rtol=rtol)
        self.check(name, passed, atol=atol, rtol=rtol,
                   maximum_absolute_error=float(np.max(np.abs(a - b))) if finite else None,
                   finite=bool(finite), shape=list(a.shape))

    def finish(self, error=None):
        self.check("source_unchanged_during_execution", identities() == self.report["source"])
        np.savez_compressed(self.destination / "outputs.npz", **self.arrays)
        raw = (self.destination / "outputs.npz").read_bytes()
        self.report["outputs"] = {"path": "outputs.npz", "bytes": len(raw),
                                  "sha256": hashlib.sha256(raw).hexdigest()}
        if error is not None:
            self.report["exception"] = error
        passed = error is None and all(x["passed"] for x in self.report["checks"])
        self.report["status"] = "passed" if passed else "failed"
        self.flush()
        return passed
