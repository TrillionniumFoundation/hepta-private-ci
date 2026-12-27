"""分开校验打包源码、回执、结果原始字节和本地全字段。"""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from math import isfinite

if not __debug__:
    raise SystemExit("assertions required")

here = Path(__file__).resolve().parent
results = here.parent / "results"
reference = "e1f86c1d42d8714f5e30a2e0e65a90b5439bcbc48af3b0fb77699959d6210b13"


def compare(a, b, key="", diff=None):
    if diff is None:
        diff = {}
    assert type(a) is type(b), key
    if isinstance(a, dict):
        assert a.keys() == b.keys(), key
        for k in a:
            compare(a[k], b[k], f"{key}/{k}", diff)
    elif isinstance(a, list):
        assert len(a) == len(b), key
        for i, (x, y) in enumerate(zip(a, b)):
            compare(x, y, f"{key}/{i}", diff)
    elif isinstance(a, float):
        tol = 5.e-10 if "/gradient/" in key else 5.e-13
        assert isfinite(a) and isfinite(b) and abs(a - b) <= tol, key
        diff[key] = abs(a - b)
    else:
        assert a == b, key
    return diff


def verify():
    src = subprocess.check_output([sys.executable, "-B", str(here / "bundle.py")])
    manifest = json.loads((results / "recursive_colab.json").read_text())
    raw = (results / "recursive_cloud.json").read_bytes()
    assert len(manifest) == 6
    info = manifest[0]
    assert info["provider"] == "colab" and info["accelerator"] == "cpu"
    assert sha256(src).hexdigest() == info["source_sha256"] == reference
    assert info["request_id"] == "ndu-omni-colab-cpu-" + reference[:24]
    assert [(a["step"], a["state"]) for a in manifest[1:4]] == [
        ("plan", "PLANNED"), ("execute", "REMOTE_TERMINAL"), ("collect", "COLLECTED")]
    assert manifest[4] == {"compute_succeeded": True, "release": "confirmed"}
    assert manifest[5] == {"result_bytes": len(raw), "result_sha256": sha256(raw).hexdigest()}
    data = json.loads(raw)
    local = json.loads((here / "result.json").read_text())
    assert set(data) == {"power", "harmonic"}
    diff = compare(local, data)
    for kind, entry in data.items():
        train, check = entry["gradient"], entry["test"]
        assert train["error"] < 2.e-7 and train["dropped"] > 1.e-5
        assert check["total"] == 12870 and 1 <= check["examined"] <= check["total"]
        assert check["lower"] <= check["value"] <= check["upper"]
        assert min(check["gain_pre"], check["gain_flat"]) >= -1.e-12
    pairs = json.loads((here / "paired.json").read_text())
    for kind, records in pairs.items():
        first = records["records"][0]
        assert first["seed"] == 9442 and first["population"] == 12442
        compare(first["nested_fit"], data[kind]["test"], "/test")
    return dict(source=reference, result=sha256(raw).hexdigest(),
                gradient=max(v for k, v in diff.items() if "/gradient/" in k),
                test=max(v for k, v in diff.items() if "/test/" in k))


if __name__ == "__main__":
    print(verify())
