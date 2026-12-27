"""Extract public CPU result.json.gz and verify the archived checkpoint hashes."""
import gzip
import hashlib
import json
from pathlib import Path
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect(folder):
    src = Path(__file__).with_name("cpu_shard.py")
    blob = folder/"result.json.gz"
    r = json.loads(gzip.decompress(blob.read_bytes()))
    assert r["schema"] == "hepta.wsp.scan-cpu-independent.v1"
    assert not r["official_cloud_receipt"]
    if not r["complete"] or r.get("failure"):
        raise ValueError("Only a completed CPU shard can be exported")
    assert r["script_sha256"] == sha(src)
    assert r["parameter_artifact"]["sha256"] == sha(folder/"params.npz")
    r["raw_result_sha256"] = sha(blob)
    return r


if __name__ == "__main__":
    for p in map(Path, sys.argv[1:]):
        obj=collect(p)
        i=obj["shard"]["index"]
        with Path(f"cpu_{i}.json").open("x") as f:
            print(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False),file=f)
