"""Rebuild the official fixed edit, preserving every original tensor identity."""
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UP = ROOT / "upstream/exp8_math"
sys.path.insert(0, str(UP / "code"))
import st_numpy as S


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def tensors(p):
    head, off = S.read_header(p)
    rows = {}
    with p.open("rb") as f:
        for key, info in head.items():
            if key == "__metadata__":
                continue
            a, b = info["data_offsets"]
            f.seek(off + a)
            rows[key] = {"sha256": hashlib.sha256(f.read(b-a)).hexdigest(),
                         "dtype": info["dtype"], "shape": info["shape"]}
    return rows


def main():
    if sys.flags.optimize:
        raise ValueError("Python optimized mode disables upstream hash assertions")
    base, candidate = ROOT / "models/base", ROOT / "models/candidate"
    downloaded = json.loads((ROOT/"evidence/base_download_manifest.json").read_text())
    if downloaded["revision"] != "2fc06364715b967f1860aea9cf38778875588b17":
        raise ValueError("Wrong revision")
    for row in downloaded["files"]:
        if sha(base / row["path"]) != row["sha256"]:
            raise ValueError("Downloaded base changed")
    original = list(base.glob("model*.safetensors"))
    if len(original) != 1:
        raise ValueError("Expected pinned single shard")
    before = tensors(original[0])
    candidate.mkdir(exist_ok=True)
    for p in base.iterdir():
        if p.is_file() and p.suffix != ".safetensors":
            q = candidate / p.name
            if q.exists() and q.read_bytes() != p.read_bytes():
                raise ValueError("Candidate configuration changed")
            if not q.exists():
                shutil.copy2(p, q)
    out = candidate / original[0].name
    if out.exists():
        raise ValueError("Candidate exists; validate previous manifest instead of replacing")
    tmp = candidate / ("building-" + original[0].name)
    start, cpu = time.perf_counter(), time.process_time()
    argv = [sys.executable, str(UP/"code/apply_edit.py"), str(original[0]),
            str(UP/"runs/p50c/edit"), str(tmp)]
    p = subprocess.run(argv, capture_output=True, text=True)
    (ROOT/"evidence/rebuild_process.json").write_text(json.dumps(
        {"argv":argv, "returncode":p.returncode, "stdout":p.stdout, "stderr":p.stderr,
         "wall_seconds":time.perf_counter()-start, "parent_cpu_seconds":time.process_time()-cpu},indent=2)+"\n")
    if p.returncode:
        raise RuntimeError("Official reconstruction failed; original output retained")
    after = tensors(tmp)
    if set(before) != set(after):
        raise ValueError("Tensor inventory changed")
    changes = [k for k in before if before[k] != after[k]]
    manifest = json.loads((UP/"runs/p50c/edit/manifest.json").read_text())
    if sorted(changes) != sorted(x["name"] for x in manifest["tensors"]):
        raise ValueError("Unexpected changed tensor")
    for x in manifest["tensors"]:
        if before[x["name"]]["sha256"] != x["base_sha256"] or after[x["name"]]["sha256"] != x["edited_sha256"]:
            raise ValueError("Official tensor mismatch")
    tmp.replace(out)
    record = {"base_file":str(original[0]), "base_sha256":sha(original[0]),
              "candidate_file":str(out), "candidate_sha256":sha(out),
              "all_tensor_count":len(before), "changed_tensors":changes,
              "changed_bf16_entries":manifest["changed_entries_total"],
              "base_tensors":before, "candidate_tensors":after,
              "wall_seconds_including_checks":time.perf_counter()-start}
    (ROOT/"evidence/rebuild_manifest.json").write_text(json.dumps(record,indent=2)+"\n")
    print(json.dumps({k:v for k,v in record.items() if not k.endswith("_tensors")}),flush=True)


if __name__ == "__main__":
    main()

