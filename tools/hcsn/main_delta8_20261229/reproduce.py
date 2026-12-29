"""Reproduce all three pinned upstream numerical claims with one CPU BLAS worker."""
from pathlib import Path
from hashlib import sha1, sha256
from tempfile import TemporaryDirectory
import json
import os
import sys
import subprocess

PUB = Path(__file__).resolve().parents[3] / "research/hcsn_main_delta8_20261229"
KEYS = ("hx_renewal", "hx_readout", "theta_memory")


def verify(root):
    source = json.loads((PUB/"SOURCES.json").read_bytes())
    pins = source["changes"] + source["dependencies"]
    for item in pins:
        p = root / item["filename"]
        if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
            raise ValueError("source path")
        b = p.read_bytes()
        if sha1(f"blob {len(b)}\0".encode()+b).hexdigest() != item["sha"]:
            raise ValueError(item["filename"])
    return source["main"]


def clean(raw):
    obj = json.loads(raw)
    obj.pop("elapsed_seconds",None)
    obj.pop("cost",None)
    for dep in obj.get("sources",{}).values():
        dep.pop("path",None)
    return json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def reproduce(root):
    out = dict(main=verify(root), results={})
    with TemporaryDirectory() as td:
        for k in KEYS:
            d = root / "tools/hcsn" / (k+"_20261229")
            target = Path(td) / (k+".json")
            subprocess.run([sys.executable, "-B", str(d/"qualify.py"), "--output", str(target)],
                           check=True, stdout=subprocess.DEVNULL, timeout=120,
                           env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1"))
            want = clean((d/"RESULTS.local.json").read_bytes())
            got = clean(target.read_bytes())
            if got != want:
                raise ValueError(k+" normalized report differs")
            r = json.loads(got)
            if k=="theta_memory":
                if not r["checked"] == r["passed"] == 42:
                    raise ValueError(k)
                info = r["kernel_baselines"]
            elif not r["all_checks_passed"]:
                raise ValueError(k)
            elif k=="hx_renewal":
                info = dict(admitted=r["hx_reference"]["admitted"], total=r["hx_reference"]["profiles_requested"],
                            frozen_step=r["frozen_step"], tokens=r["sequence_total_gradient"]["tokens"])
            else:
                info = dict(coordinates=r["coordinate_replay"], changed=r["changed_dynamics_replay"])
            out["results"][k] = dict(bytes=len(got),sha256=sha256(got).hexdigest(),selected=info)
    return out


if __name__ == "__main__":
    print(json.dumps(reproduce(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
