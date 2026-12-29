"""Post-hoc, two-ReLU readouts. Never counted as historical Rust selections."""
import argparse
from collections import defaultdict
import json
import math
import struct
import numpy as np
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.with_name("causal_history_20261229")))
import history as h

PIN = "f685a3c95c2681cb0cda5ea905e13be7fe636e77f50f49d9d99482ac780f5bfc"
MODES = {"half": 1, "five_sixths": 5}


def assign(cost):
    h.need(cost in (1, 5), "threshold")
    t = cost/(1+cost)
    m = (t+.9)/2
    return struct.pack("<7f", 1., -t, 1., -m, 1., .25, -.5)


def readout(blob, p):
    h.need(p.dtype == np.float32 and np.all((p >= 0) & (p <= 1)), "finite F32 success")
    a, b, c, d, u, v, w = np.frombuffer(blob, "<f4")
    return (u*p + v*np.maximum(a*p+b, np.float32(0))) + w*np.maximum(c*p+d, np.float32(0))


def bound_readout(cost, blob, values):
    """Cost is a frozen caller input. No parameter-selected threshold."""
    h.need(type(cost) is int and cost in (1, 5), "unsupported policy")
    h.need(blob == assign(cost), "profile mismatch")
    h.need(values.ndim == 1 and len(values) > 0 and not np.signbit(values).any(), "invalid inputs")
    return readout(blob, values)


def verify_f32(blob, cost):
    h.need(blob == assign(cost), "weight identity")
    t = np.float32(cost/(1+cost))
    lo, hi = [int(np.float32(x).view("u4")) for x in (t, 1.)]
    # For 0 <= p <= t both activations are exactly zero, so the score is preserved.
    sample = np.array([0., np.nextafter(np.float32(0), np.float32(1)),
                       np.nextafter(t, np.float32(0)), t], dtype="f")
    h.need(np.array_equal(readout(blob, sample), sample), "identity region")
    maximum_error = 0.
    for i in range(lo, hi+1, 1 << 18):
        x = np.arange(i, min(i + (1 << 18), hi+1), dtype="u4").view("f")
        y = readout(blob, x)
        h.need(y.dtype == np.float32 and np.all((y >= 0) & (y <= 1)), "range")
        a, b = x.astype(float), y.astype(float)
        ref = a+.25*np.maximum(a-cost/(cost+1), 0)-.5*np.maximum(a-(cost/(cost+1)+.9)/2, 0)
        maximum_error = max(maximum_error, float(abs(b-ref).max()))
        for rule in ((1,) if cost == 1 else (1, 5)):
            h.need(np.array_equal(h.alerts(a, rule), h.alerts(b, rule)), "alarm boundary")
    return dict(enumerated_f32=hi-lo+1, lower_bound_float32=float(t), maximum_error=maximum_error,
                fixed_profiles=[1] if cost == 1 else [1, 5], violations=0)


def decode(data):
    h.need(h.sha(data) == PIN, "history identity")
    h.need(data[:8] == b"HCSNHST1" and data[8:40].hex() == h.RELEASE, "history header")
    cursor = 40
    for name in ("transfer", "risk"):
        kind, g, n, k, size = struct.unpack_from(">BBBBH", data, cursor)
        cursor += 38
        spans = [struct.unpack_from(">BH", data, cursor+i*3) for i in range(n)]
        cursor += 3*n
        bits = (size+7)//8
        y = np.unpackbits(np.frombuffer(data, dtype="u1", count=bits, offset=cursor),
                          bitorder="little")[:size]
        cursor += bits
        h.need(sum(length for _, length in spans) == size, "spans")
        h.need(set(range(g)) == {a for a, _ in spans}, "groups")
        for _ in range(k):
            width, = struct.unpack_from(">H", data, cursor)
            cursor += 2+32*7
            table = np.frombuffer(data, dtype=">f4", count=2*size, offset=cursor)
            cursor += 8*size
            size_name = next(s for s, w in h.WIDTH.items() if w == width)
            yield name, size_name, {1: 1, 2: 5}[kind], spans, y, table[::2].astype("f")
    h.need(cursor == len(data), "trailing data")


def statistics(spans, y, x, q):
    h.need(len(x) == len(y) == len(q), "paired coverage")
    def brier(prediction):
        err = (prediction.astype(float)-y)**2
        rows = defaultdict(list)
        start = 0
        for group, length in spans:
            rows[group].append(math.fsum(err[start:start+length])/length)
            start += length
        return math.fsum(math.fsum(scores)/len(scores) for scores in rows.values())/len(rows)
    details = {}
    for cost in (1, 5):
        base, child = [h.alerts(p.astype(float), cost) for p in (x, q)]
        details[str(cost)] = dict(flips=int((base != child).sum()), newly_missed=int(
            (base & ~child & (y == 0)).sum()), missed=int((~child & (y == 0)).sum()),
            false_alarms=int((child & (y == 1)).sum()))
    return dict(parent=brier(x), guarded=brier(q), changed=int((x != q).sum()), alerts=details)


def evaluate(create=False):
    fixture = ROOT/"readouts.json"
    weights = dict(layout="f32le [a,b,c,d,u,v,w] -> (u*p+v*relu(a*p+b))+w*relu(c*p+d)",
                   blobs={name:assign(cost).hex() for name, cost in MODES.items()})
    if create:
        with fixture.open("x") as f:
            print(json.dumps(weights, indent=2), file=f)
    doc = json.loads(fixture.read_bytes())
    h.need(doc == weights, "sidecar changed")
    kernels = {name:bytes.fromhex(raw) for name, raw in doc["blobs"].items()}
    exhaustive = {name:verify_f32(kernels[name], cost) for name, cost in MODES.items()}
    saved = json.loads((h.HERE/"LOCAL.json").read_bytes())
    data = bytes.fromhex((h.HERE/"history.hex").read_text())
    scores = {}
    for panel, size, primary, spans, y, old in decode(data):
        report = {}
        for name, blob in kernels.items():
            q = bound_readout(MODES[name], blob, old)
            r = statistics(spans, y, old, q)
            h.need(abs(r["parent"]-saved[panel]["models"][size]["primary"]["brier"][0])
                   < 1e-14, "reference")
            h.need(r["alerts"][str(MODES[name])]["flips"] == 0, "guard")
            r["unchanged_at_primary"] = r["alerts"][str(primary)]["flips"] == 0
            r["improved_brier"] = r["guarded"] < r["parent"]
            report[name] = r
        scores.setdefault(panel, {})[size] = report
    return dict(scope="post-hoc FP32 readouts on recorded parent probabilities only",
                protected_data=PIN, head_file_sha256=h.sha(fixture.read_bytes()), exhaustive=exhaustive,
                scores=scores, submitted_candidates=0, production_adoptions=0, authority="DENY_ALL")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--create", action="store_true")
    args = p.parse_args()
    doc = evaluate(args.create)
    path = ROOT/"GUARD.json"
    if args.create:
        with path.open("x") as f:
            print(json.dumps(doc, indent=2, allow_nan=False), file=f)
    h.need(json.loads(path.read_bytes()) == doc, "readout archive")
    print(json.dumps(doc["exhaustive"], indent=2))
