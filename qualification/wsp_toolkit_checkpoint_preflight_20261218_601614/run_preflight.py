"""Run two pinned upstream static CLI operations on an existing rejected edit.

This is a diagnostic-interface reproduction, not another quality experiment.
Checkpoint conversion is byte checked; original source and model files are read only.
"""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
import time


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def decode_model(raw, expected, np):
    require(len(raw) == 17592 and digest(raw) == expected, "complete checkpoint identity")
    header_bytes = struct.unpack("<Q", raw[:8])[0]
    header = json.loads(raw[8:8 + header_bytes])
    shapes = {"network.w1": [48, 85], "network.b1": [48], "network.w2": [4, 48], "network.b2": [4]}
    require(set(header) == set(shapes), "tensor names")
    payload = raw[8 + header_bytes:]
    tensors = {}
    offset = 0
    for name, shape in shapes.items():
        item = header[name]
        end = offset + 4 * math.prod(shape)
        require(item == {"dtype": "F32", "shape": shape, "data_offsets": [offset, end]}, "contiguous tensor layout")
        values = np.frombuffer(payload[offset:end], dtype="<f4").reshape(shape).copy()
        require(bool(np.all(np.isfinite(values))), "finite checkpoint")
        tensors[name] = values
        offset = end
    require(offset == len(payload), "complete tensor extent")
    return tensors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    start = time.monotonic()
    protocol_raw = args.protocol.read_bytes()
    protocol = json.loads(protocol_raw)
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    source = Path(protocol["upstream_checkout"])
    actual_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    require(actual_commit == protocol["upstream_commit"], "upstream Git identity")
    for pin in protocol["source_files"]:
        raw = (source / pin["path"]).read_bytes()
        require(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "upstream source SHA")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
        os.environ[name] = "1"
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
    import numpy as np
    import scipy

    models = {}
    for name, pin in protocol["inputs"].items():
        raw = Path(pin["path"]).read_bytes()
        models[name] = decode_model(raw, pin["sha256"], np)
    base, candidate = models["BP4"], models["candidate"]
    require(all(base[k].tobytes() == candidate[k].tobytes() for k in ("network.w1", "network.b1")), "body unchanged")
    base_path = out / "BP4_converted.private.npz"
    delta_path = out / "DELTA.private.npz"
    np.savez_compressed(base_path, **base)
    with np.load(base_path, allow_pickle=False) as archive:
        require(set(archive.files) == set(base), "converted tensor names")
        for name in base:
            require(archive[name].dtype.str == "<f4" and archive[name].tobytes() == base[name].tobytes(), "NPZ conversion preserves F32 words")
    delta = {k: (candidate[k].astype(np.float64) - base[k].astype(np.float64)).astype("<f4") for k in ("network.w2", "network.b2")}
    np.savez_compressed(delta_path, **delta)
    reconstruction = {}
    for name, change in delta.items():
        reconstructed = np.add(base[name], change, dtype=np.float32)
        reconstruction[name] = int(np.count_nonzero(reconstructed.view("<u4") != candidate[name].view("<u4")))
    env = dict(os.environ)
    env["PYTHONPATH"] = str(source / "src")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    calls = []
    commands = [
        ("inspect", ["inspect", "--weights", str(base_path)]),
        ("check_patch", ["check-patch", "--delta", str(delta_path), "--weights", str(base_path), "--max-l0", "0.01", "--max-rank", "1"]),
    ]
    for label, command in commands:
        actual = [sys.executable, "-m", "wsp_toolkit.cli", *command]
        call_start = time.monotonic()
        proc = subprocess.run(actual, cwd=out, env=env, capture_output=True, timeout=max(0.1, 50 - (time.monotonic() - start)))
        (out / (label + ".stdout.json")).write_bytes(proc.stdout)
        (out / (label + ".stderr.txt")).write_bytes(proc.stderr)
        entry = {"label": label, "command": actual, "exit_code": proc.returncode, "wall_seconds": time.monotonic() - call_start, "stdout_sha256": digest(proc.stdout), "stderr_sha256": digest(proc.stderr), "stdout_bytes": len(proc.stdout), "stderr_bytes": len(proc.stderr)}
        require(proc.returncode == 0, "upstream CLI operation completed")
        entry["report"] = json.loads(proc.stdout)
        calls.append(entry)
    check = calls[1]["report"]
    result = {
        "schema": "hepta.wsp_toolkit.actual-checkpoint-preflight.v1",
        "protocol_sha256": digest(protocol_raw),
        "upstream_commit": actual_commit,
        "inputs": protocol["inputs"],
        "calls": calls,
        "npz_conversion_bit_equal": True,
        "delta_F32_reconstruction_changed_words": reconstruction,
        "delta_reconstructs_existing_candidate_exactly": sum(reconstruction.values()) == 0,
        "consumer_policy": "both explicitly requested budgets must pass; diagnostic ok alone is not admission",
        "consumer_admission": bool(check["ok"] and check["within_l0_budget"] is True and check["within_rank_budget"] is True),
        "existing_quality_decision": "rejected by four BP4 root regressions; unchanged",
        "new_candidates": 0,
        "new_solver_calls": 0,
        "new_forward_calls": 0,
        "new_backward_calls": 0,
        "new_DP_calls": 0,
        "versions": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__},
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "wall_seconds": time.monotonic() - start,
        "cpu_seconds": time.process_time(),
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scope": "actual pinned upstream inspect and check-patch CLI; no paper agent-score replication, model edit, or quality evaluation",
    }
    (out / "RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
