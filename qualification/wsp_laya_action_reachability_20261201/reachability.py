"""Actual-checkpoint ACT reachability certificate and expanded-domain control.

All private inputs are supplied explicitly. This script does not access a broker,
modify a deployed checkpoint, or create new independent observations.
"""
import argparse
import hashlib
import json
import math
import struct
import time
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.special import ndtr


def digest(data):
    return hashlib.sha256(data).hexdigest()


def down(x):
    if not math.isfinite(x):
        raise ArithmeticError("nonfinite interval arithmetic")
    return math.nextafter(x, -math.inf)


def up(x):
    if not math.isfinite(x):
        raise ArithmeticError("nonfinite interval arithmetic")
    return math.nextafter(x, math.inf)


def dot_interval(a, b, bias=0.0):
    lo = hi = float(bias)
    for x, y in zip(a, b, strict=True):
        p = float(x) * float(y)
        lo, hi = down(lo + down(p)), up(hi + up(p))
    return lo, hi


def sqrt_up(x):
    if x < 0 or not math.isfinite(x):
        raise ValueError("invalid norm bound")
    y = math.sqrt(x)
    while Fraction(y) ** 2 < Fraction(x):
        y = up(y)
    return y


def norm_up(values):
    total = 0.0
    for x in values:
        total = up(total + up(float(x) * float(x)))
    return sqrt_up(total)


def hidden_intervals(w0, b0, pooled):
    result = []
    for row, bias in zip(w0, b0, strict=True):
        lo, hi = dot_interval(row[:768], pooled, bias)
        for w in row[768:]:
            lo = down(lo + down(min(0.0, 2.0 * float(w))))
            hi = up(hi + up(max(0.0, 2.0 * float(w))))
        result.append((down(max(lo, 0.0) - 0.4), up(max(hi, 0.0))))
    return np.array(result)


def action_bound(hidden, w2, b2, columns):
    # Parent weights/biases are F16, so their difference is exact in binary64.
    lo = float(b2[0]) - float(b2[1])
    for w, (hlo, hhi) in zip(w2[0] - w2[1], hidden, strict=True):
        lo = down(lo + down(float(w) * float(hlo if w >= 0 else hhi)))
    h_upper = norm_up(max(abs(x), abs(y)) for x, y in hidden[:columns])
    parent_norm = norm_up(w2.ravel())
    # Stored 0.005 is slightly larger than the exact decimal 1/200.
    radius = up(0.005 * parent_norm)
    change = up(up(sqrt_up(2.0) * radius) * h_upper)
    ratio = down(lo / change)
    return {"parent_margin_lower": lo, "perturbation_upper": change,
            "final_margin_lower": down(lo - change),
            "required_budget_multiplier_lower": ratio,
            "required_relative_radius_lower": down(ratio / 200.0),
            "hidden_norm_upper": h_upper, "weight_radius_upper": radius}


def read_safetensors(path):
    raw = Path(path).read_bytes()
    size = struct.unpack("<Q", raw[:8])[0]
    def pairs(items):
        d = {}
        for k, v in items:
            if k in d:
                raise ValueError("duplicate safetensors key")
            d[k] = v
        return d
    head = json.loads(raw[8:8 + size], object_pairs_hook=pairs)
    body = memoryview(raw)[8 + size:]
    types = {"F32": "<f4", "F16": "<f2", "BOOL": "?"}
    result, spans = {}, []
    for name, spec in head.items():
        if name == "__metadata__":
            continue
        dtype = np.dtype(types[spec["dtype"]])
        shape = spec["shape"]
        if any(type(x) is not int or x < 0 for x in shape):
            raise ValueError("invalid tensor shape")
        a, b = spec["data_offsets"]
        if not 0 <= a <= b <= len(body) or b - a != math.prod(shape) * dtype.itemsize:
            raise ValueError("invalid tensor extent")
        arr = np.frombuffer(body[a:b], dtype=dtype).reshape(shape).copy()
        if not np.isfinite(arr).all():
            raise ValueError("nonfinite tensor")
        result[name] = arr
        spans.append((a, b))
    end = 0
    for a, b in sorted(spans):
        if a != end:
            raise ValueError("noncontiguous or overlapping tensor data")
        end = b
    if end != len(body):
        raise ValueError("trailing tensor bytes")
    return result


def write_component(path, tensors):
    header, payload = {}, bytearray()
    for name, value in sorted(tensors.items()):
        arr = np.asarray(value, dtype="<f4")
        start = len(payload)
        payload.extend(arr.tobytes())
        header[name] = {"dtype": "F32", "shape": list(arr.shape),
                        "data_offsets": [start, len(payload)]}
    h = json.dumps(header, separators=(",", ":")).encode()
    h += b" " * ((-len(h)) % 8)
    Path(path).write_bytes(struct.pack("<Q", len(h)) + h + payload)


def compiled_rule(w0, b0, w2, b2):
    a, b, c, d = [x.astype(np.float32).copy() for x in (w0, b0, w2, b2)]
    a[:2] = 0
    a[0, 768], a[1, 768] = 3, -3
    b[0], b[1] = -2.5, 2.5
    c[:] = 0
    c[0, :2], c[1, :2] = [0.5, -0.5], [-0.5, 0.5]
    d[:] = 0
    return {"act_head.0.weight": a, "act_head.0.bias": b,
            "act_head.2.weight": c, "act_head.2.bias": d}


def forward(tensors, inputs):
    z = inputs @ tensors["act_head.0.weight"].T + tensors["act_head.0.bias"]
    return (z * ndtr(z)) @ tensors["act_head.2.weight"].T + tensors["act_head.2.bias"]


def row_id(row):
    value = [row["sample_id"], row["horizon_sec"], row["outcome_receipt_digest"]]
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def load_base(raw):
    def f16(a, b, shape):
        return np.frombuffer(raw[a:b], dtype="<f2").reshape(shape).astype(np.float64)
    return (f16(524, 395788, (256, 772)), f16(12, 524, (256,)),
            f16(395792, 396816, (2, 256)), f16(395788, 395792, (2,)))


def run(args):
    wall, cpu = time.monotonic(), time.process_time()
    source = Path(__file__).parent
    protocol_bytes = (source / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    raw = args.act_block.read_bytes()
    assert digest(raw) == protocol["act_block_sha256"]
    assert digest(args.adapter.read_bytes()) == protocol["adapter_sha256"]
    w0, b0, parent_w2, b2 = load_base(raw)
    adapter = read_safetensors(args.adapter)
    current_w2 = parent_w2.copy()
    current_w2[:, :64] += (adapter["model.act_head.2.B"].astype(float)
                           @ adapter["model.act_head.2.A"].astype(float))
    rows = json.loads((args.original_audit / "data_actual/science/PRIVATE_ROWS.json").read_text())
    split = json.loads((args.retained_study / "SPLIT.private.json").read_text())
    labels = {}
    for key, splitkey in [("training_rows", "training_ids"), ("purged_historical_rows", "purged_historical_ids")]:
        ids = [row_id(r) for r in rows[key]]
        assert ids == split[splitkey]
        for r, ident in zip(rows[key], ids, strict=True):
            assert ident not in labels
            labels[ident] = (key, int(r["target_class"]))
    captures = []
    for line in (args.retained_study / "JOURNAL.jsonl").read_text().splitlines():
        item = json.loads(line)
        if (item["event"] == "FULL_CAPTURE_RETURN_OR_FAILURE" and
            item["profile"] == "LEGACY_RAW_CAUSAL_QUOTES_V1" and
            item["grad_enabled"] is False and len(item["row_ids"]) == 1):
            captures.append(item)
    assert len(captures) == len(labels) == 42
    assert {x["row_ids"][0] for x in captures} == set(labels)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "PROTOCOL.json").write_bytes(protocol_bytes)
    compiled = compiled_rule(w0, b0, parent_w2, b2)
    component_path = args.output / "COMPILED_ACT_COMPONENT.private.safetensors"
    write_component(component_path, compiled)
    reloaded = read_safetensors(component_path)
    assert all(np.array_equal(compiled[k], reloaded[k]) for k in compiled)
    current = {"act_head.0.weight": w0, "act_head.0.bias": b0,
               "act_head.2.weight": current_w2, "act_head.2.bias": b2}
    observations = []
    for cap in captures:
        artifact = cap["raw_tensor_artifact"]
        feature_path = args.retained_study / artifact["name"]
        assert digest(feature_path.read_bytes()) == artifact["sha256"]
        data = read_safetensors(feature_path)
        x = data["act_input"][0].astype(float)
        assert x.shape == (772,) and np.all((x[768:] >= 0) & (x[768:] <= 2))
        hidden = hidden_intervals(w0, b0, x[:768])
        actual = data["original_act"][0].astype(float)
        reconstructed = forward(current, x)
        a = forward(compiled, x)
        assert np.array_equal(a, forward(reloaded, x))
        u = 3 * x[768] - 2.5
        group, label = labels[cap["row_ids"][0]]
        correct = int(np.argmax(data["original_price"][0])) == label
        decisions = {"KEEP": int(np.argmax(actual)), "ALWAYS_ESCALATE": 1,
                     "EXTERNAL_COST_RULE": 0 if u > 0 else 1,
                     "COMPILED_GELU_RULE": 0 if a[0] > a[1] else 1}
        observations.append({"row_id": cap["row_ids"][0], "group": group,
            "feature_sha256": artifact["sha256"], "price_correct": bool(correct),
            "pmax": float(x[768]), "raw_act_margin": float(actual[0] - actual[1]),
            "f64_original_f32_max_abs_discrepancy": float(np.max(abs(reconstructed - actual))),
            "compiled_identity_abs_error": float(abs((a[0] - a[1]) - u)),
            "mask64": action_bound(hidden, parent_w2, b2, 64),
            "mask256": action_bound(hidden, parent_w2, b2, 256),
            "decisions": decisions,
            "costs": {k: 0.5 if v else (0.0 if correct else 3.0) for k, v in decisions.items()}})
    summaries = {}
    for group in ("training_rows", "purged_historical_rows"):
        pop = [x for x in observations if x["group"] == group]
        summaries[group] = {"n": len(pop), "price_correct": sum(x["price_correct"] for x in pop),
            "arms": {arm: {"mean_cost": float(np.mean([x["costs"][arm] for x in pop])),
                            "act_count": sum(x["decisions"][arm] == 0 for x in pop)}
                     for arm in protocol["compiled_rule"]["comparators"]}}
    bounds = {mask: {"certified_positive_rows": sum(x[mask]["final_margin_lower"] > 0 for x in observations),
                    "minimum_final_margin_lower": min(x[mask]["final_margin_lower"] for x in observations),
                    "minimum_required_budget_multiplier_lower": min(x[mask]["required_budget_multiplier_lower"] for x in observations),
                    "minimum_required_relative_radius_lower": min(x[mask]["required_relative_radius_lower"] for x in observations)}
              for mask in ("mask64", "mask256")}
    base_tensors = dict(zip(compiled, (w0, b0, parent_w2, b2), strict=True))
    changed = {k: int(np.count_nonzero(compiled[k] != base_tensors[k])) for k in compiled}
    result = {"schema": protocol["schema"], "protocol_sha256": digest(protocol_bytes),
              "actual_adapter_sha256": protocol["adapter_sha256"], "rows": len(observations),
              "bounds": bounds, "quality": summaries,
              "f64_vs_original_f32_max_abs_error": max(x["f64_original_f32_max_abs_discrepancy"] for x in observations),
              "compiled_identity_max_abs_error": max(x["compiled_identity_abs_error"] for x in observations),
              "component_save_reload_exact": True,
              "compiled_changed_coordinates": changed,
              "compiled_component_sha256": digest(component_path.read_bytes()),
              "new_encoder_forwards": 0, "gradient_steps": 0,
              "compiled_beats_always_escalate": False,
              "production_adoption": False, "independent_confirmation": False,
              "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - wall}
    (args.output / "ROWS.private.json").write_text(json.dumps(observations, indent=2, allow_nan=False) + "\n")
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("act-block", "adapter", "original-audit", "retained-study", "output"):
        parser.add_argument("--" + arg, type=Path, required=True)
    run(parser.parse_args())
