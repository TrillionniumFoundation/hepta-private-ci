"""Public SCAN worker support; builder injects FROZEN, SOURCE_MANIFEST, WSP_PATCH."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
import platform
import resource
import signal
import sys
import tarfile
import time
import traceback
import urllib.request

START = time.monotonic()
CPU_START = time.process_time()
PHASE = "setup"
COUNTS = {"numpy_forward_started": {}, "numpy_forward_completed": {},
          "torch_forward_started": {}, "torch_forward_completed": {},
          "backward_started": 0, "backward_completed": 0,
          "optimizer_started": 0, "optimizer_completed": 0}
for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
os.environ["HF_ENDPOINT"] = "https://huggingface.co"
sys.dont_write_bytecode = True
WORK = Path.cwd() / "scan_r2_work"
WORK.mkdir(exist_ok=False)
EVIDENCE = WORK / "evidence"
EVIDENCE.mkdir()


def clean(value):
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float": str(value)}
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    return value


def encoded(value):
    return (json.dumps(clean(value), ensure_ascii=False, sort_keys=True,
                       indent=2, allow_nan=False) + "\n").encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw = encoded(value)
    p = EVIDENCE / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return pin(raw)


def progress():
    value = {"phase": PHASE, "counts": COUNTS, "wall_seconds": time.monotonic() - START,
             "cpu_seconds": time.process_time() - CPU_START}
    temp = EVIDENCE / "LIVE_PROGRESS.tmp"
    with temp.open("wb") as f:
        f.write(encoded(value))
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, EVIDENCE / "LIVE_PROGRESS.json")


def budget():
    if time.monotonic() - START >= FROZEN["compute_wall_seconds"]:
        raise TimeoutError("frozen computation budget reached; preserve partial evidence")


def count_forward(kind, rows, completed):
    k = kind + "_forward_" + ("completed" if completed else "started")
    item = COUNTS[k].setdefault(PHASE, {"calls": 0, "rows": 0})
    item["calls"] += 1
    item["rows"] += int(rows)
    progress()


def source_tree():
    url = "https://codeload.github.com/Gen-Verse/Weight-Intelligence/tar.gz/" + FROZEN["source_commit"]
    with urllib.request.urlopen(url, timeout=30) as response:
        raw = response.read(32 * 1024 * 1024 + 1)
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError("source archive exceeds frozen bound")
    expected = {x["path"]: x for x in SOURCE_MANIFEST["files"]}
    seen = set()
    target = WORK / "source"
    target.mkdir()
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for member in archive:
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("non-regular source archive member")
            parts = Path(member.name).parts[1:]
            if not parts or ".." in parts or Path(*parts).is_absolute():
                raise ValueError("unsafe source path")
            name = "/".join(parts)
            if name not in expected or name in seen:
                raise ValueError("unexpected or duplicate source member: " + name)
            data = archive.extractfile(member).read()
            ident = expected[name]
            blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            if blob != ident["sha"] or len(data) != ident["size"]:
                raise ValueError("source Git identity mismatch: " + name)
            if "sha256" in ident and hashlib.sha256(data).hexdigest() != ident["sha256"]:
                raise ValueError("source content identity mismatch: " + name)
            p = target / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            seen.add(name)
    if seen != set(expected):
        raise ValueError("source archive is incomplete")
    save("SOURCE_IDENTITY.json", {"commit": FROZEN["source_commit"],
         "archive": pin(raw), "verified_git_blobs": len(seen)})
    sys.path.insert(0, str(target))
    return target


def save_child(name, base, child, np, params_sha256):
    arrays, entries = {}, []
    restored = {k: v.copy() for k, v in base.items()}
    for ordinal, key in enumerate(sorted(base)):
        before, after = base[key], child[key]
        if before.shape != after.shape or after.dtype != np.float32:
            raise ValueError("fixed child parameter schema")
        index = np.flatnonzero(before.reshape(-1).view(np.uint32) != after.reshape(-1).view(np.uint32))
        if not len(index):
            continue
        p = "t" + str(ordinal)
        if len(index) > before.size // 2:
            arrays[p] = after
            restored[key] = after.copy()
            entries.append({"name": key, "mode": "dense", "values": p, "changed": len(index)})
        else:
            arrays[p + "_i"], arrays[p + "_v"] = index.astype(np.uint32), after.reshape(-1)[index]
            restored[key].reshape(-1)[index] = arrays[p + "_v"]
            entries.append({"name": key, "mode": "sparse", "indices": p + "_i",
                            "values": p + "_v", "changed": len(index)})
    digest = params_sha256(child)
    if params_sha256(restored) != digest:
        raise ValueError("child exact restoration mismatch")
    target = EVIDENCE / "candidates" / (name + ".npz")
    target.parent.mkdir(exist_ok=True)
    with target.open("xb") as f:
        np.savez_compressed(f, **arrays)
        f.flush()
        os.fsync(f.fileno())
    record = {"name": name, "parent_sha256": params_sha256(base), "child_sha256": digest,
              "changed": sum(x["changed"] for x in entries), "entries": entries,
              "npz": pin(target.read_bytes()), "exact_child_values": True}
    save("candidates/" + name + ".json", record)
    return record


def finish(result):
    result.update(phase=PHASE, counts=COUNTS, compute_wall_seconds=time.monotonic() - START,
                  cpu_seconds=time.process_time() - CPU_START,
                  maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  ended_utc=datetime.now(timezone.utc).isoformat())
    save("RUN_RESULT.json", result)
    manifest = {str(p.relative_to(EVIDENCE)): pin(p.read_bytes())
                for p in sorted(EVIDENCE.rglob("*")) if p.is_file()}
    save("ARTIFACT_MANIFEST.json", manifest)
    output = Path.cwd() / "evidence.tar.gz"
    with tarfile.open(output, "w:gz") as archive:
        archive.add(EVIDENCE, arcname="evidence")
    result["archive"] = pin(output.read_bytes())
    result["total_wall_seconds"] = time.monotonic() - START
    raw = encoded(result)
    if len(raw) + output.stat().st_size > FROZEN["artifact_bytes_limit"]:
        raise RuntimeError("artifact bound exceeded; no silent pruning")
    Path("result.json").write_bytes(raw)
    print(json.dumps({"status": result["status"], "phase": PHASE,
                      "optimizer_completed": COUNTS["optimizer_completed"],
                      "archive": result["archive"]}, sort_keys=True), flush=True)
