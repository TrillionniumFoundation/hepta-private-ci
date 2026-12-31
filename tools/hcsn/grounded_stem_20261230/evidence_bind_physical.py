"""Optional read-only adapter for the frozen Python Stem and verified native affine build."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np


SOURCES = {
    "tools/hcsn/direct_stem_20261227/upstream/config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    "tools/hcsn/leased_stem_20261230/affine_step.hepta": "f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f",
    "tools/hcsn/leased_stem_20261230/hia_kernel.py": "1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad",
    "tools/hcsn/leased_stem_20261230/model.py": "9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b",
    "tools/hcsn/theta_memory_20261229/memory.py": "e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b"
}
WEIGHT_SHA256 = "91a341b8a1c6adf15e5af41aee5e854193aee3f86a2cf475ccdd1587bbf794c7"
LIMIT = 2 ** -24


def make(root, build=None):
    root = Path(root).resolve()
    for path, expected in SOURCES.items():
        if hashlib.sha256((root / path).read_bytes()).hexdigest() != expected:
            raise ValueError("source differs from the fixed snapshot " + path)
    sys.path.insert(0, str(root))
    from tools.hcsn.leased_stem_20261230 import model
    if Path(model.__file__).resolve() != root / "tools/hcsn/leased_stem_20261230/model.py":
        raise RuntimeError("different Stem source on sys.path")
    from tools.hcsn.direct_stem_20261227.upstream.config import HCSNConfig
    raw = Path(__file__).with_name("evidence_bind_weights.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != WEIGHT_SHA256:
        raise ValueError("weights changed")
    data = json.loads(raw)
    native = None
    if build is not None:
        from tools.hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep
        native = NativeAffineStep(Path(build))
    cell = model.Stem(HCSNConfig(**data["config"]), data["core"], data["readout"],
                      data["rates"], data["memory_weights"], exact_receipt=False,
                      contract=data["contract"], backend="hia-f64" if native else "numpy")
    restored = model.Stem.loads(cell.dumps())
    if restored.identity != cell.identity:
        raise RuntimeError("NPZ identity failed")
    return restored, native


def monitor(events):
    # Independent role order and timer checks. No sign contributes to admission.
    phase, gap, wait = 0, 0, 0
    for u, v in events:
        if u and v:
            return "simultaneous"
        if (u or v) and abs(u or v) < .5:
            return "small"
        role = 1 if u else 2 if v else 0
        if role == 0:
            if phase == 3:
                wait += 1
                if wait > 63:
                    return "late_query"
            elif phase:
                gap = min(513, gap + 1)
        elif phase == 3:
            return "interleaved"
        elif phase in (0, role):
            phase, gap = role, 0
        elif gap > 512:
            return "long_gap"
        else:
            phase = 3
    return "valid"


def run(cell, native, row):
    if (not isinstance(row, dict) or set(row) != {"group", "events"}
            or not isinstance(row["group"], str) or not row["group"]
            or not isinstance(row["events"], list)):
        raise ValueError("bad row")
    events = row["events"]
    state = cell.initial()
    for index in range(len(events) + 1):
        pair = events[index] if index < len(events) else [0, 0]
        if (not isinstance(pair, list) or len(pair) != 2 or
                any(type(x) not in (int, float) or not math.isfinite(x) or abs(x) > 1 for x in pair)):
            raise ValueError("bad pulse")
        u, v = pair
        x = np.zeros(32, dtype="<f8")
        x[:3] = [u, v, float(u != 0 or v != 0)]
        y, state, features = cell.step(x, state, native=native)
        if (y[8] != -y[9] or y[10] != LIMIT or y[9] != features[3] or
                np.count_nonzero(y[:8]) or np.count_nonzero(y[11:]) or
                state.cursor != index+1 or state.physical_time != index+1 or state.receipt):
            raise RuntimeError("projection or clock mismatch")
    reason = monitor(events)
    z = float(y[9])
    raw = 0 if abs(z) <= LIMIT else 1 if z > 0 else -1
    return dict(group=row["group"], events=state.cursor, score=z, reason=reason,
                raw=raw, wrapped=raw if reason == "valid" else 0)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("rows", type=Path)
    p.add_argument("--trace", action="store_true")
    p.add_argument("--reference", type=Path, help="JSON from evidence_bind.cjs --file ... --trace")
    p.add_argument("--hia-build", type=Path, help="pinned, previously verified HIA build")
    args = p.parse_args()
    cell, native = make(args.root, args.hia_build)
    input_sha256 = hashlib.sha256(args.rows.read_bytes()).hexdigest()
    records = []
    with args.rows.open(encoding="utf-8") as rows:
        for line in rows:
            if line.strip():
                records.append(run(cell, native, json.loads(line)))
    if not records:
        raise ValueError("empty panel")
    result = dict(input_sha256=input_sha256, backend=cell.backend, model_id=cell.identity, core_id=cell.core_id,
                  runtime_id=cell.runtime, weight_sha256=WEIGHT_SHA256, episodes=len(records),
                  actual_forward_calls=sum(v["events"] for v in records),
                  actual_native_exports=None if native is None else native.calls)
    if args.reference:
        ref = json.loads(args.reference.read_text(encoding="utf-8"))
        if (len(ref["records"]) != len(records) or ref["weight_sha256"] != WEIGHT_SHA256
                or ref["input_sha256"] != input_sha256):
            raise ValueError("reference length or identity")
        errors, mismatches = [], []
        for i, (want, got) in enumerate(zip(ref["records"], records)):
            errors.append(abs(want["score"]["stem"] - got["score"]))
            if (any(got[k] != want[k] for k in ("reason", "group", "events")) or
                    any(got[k] != want[k]["stem"] for k in ("raw", "wrapped"))):
                mismatches.append(i)
        result.update(max_abs_margin_error=max(errors), discrete_mismatch_indices=mismatches)
    if args.trace:
        result["records"] = records
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    if args.reference and (mismatches or max(errors) > 1e-11):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
